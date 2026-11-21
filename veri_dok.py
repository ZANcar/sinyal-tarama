# -*- coding: utf-8 -*-
# TEK SEFERLIK (analiz dali, emir YOK): butun coinlerin GUNLUK verisi, en eski kaynaktan baslayarak birlesik.
# Kaynaklar: Binance (temel) + Gate + KuCoin. Erken kisim, ilk ortak gunde fiyat orani 0.7-1.3 ise eklenir (farkli token korumasi).
import time, requests, numpy as np, pandas as pd, os
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
from analiz_2020 import binance, gate

T0 = int(pd.Timestamp('2017-01-01').timestamp())


def kucoin(base):
    out = []
    now = int(time.time())
    en = now
    for _ in range(4):
        try:
            r = requests.get('https://api.kucoin.com/api/v1/market/candles',
                             params=dict(type='1day', symbol=f'{base}-USDT', startAt=T0, endAt=en), timeout=20).json()
        except Exception:
            break
        x = r.get('data') if isinstance(r, dict) else None
        if not x:
            break
        out += x
        en = int(x[-1][0]) - 1
        if len(x) < 1500 or en <= T0:
            break
        time.sleep(0.3)
    if not out:
        return None
    d = pd.DataFrame([(int(x[0]), float(x[3]), float(x[4]), float(x[2])) for x in out], columns=['t', 'high', 'low', 'close'])
    d['tarih'] = pd.to_datetime(d.t, unit='s').dt.normalize()
    return d.drop_duplicates('tarih').set_index('tarih')[['high', 'low', 'close']].sort_index()


def ekle(b, e, ad):
    """b: mevcut seri, e: daha eski kaynak. Uyumluysa b'nin oncesine e eklenir."""
    if e is None or len(e) == 0:
        return b, None
    if b is None:
        return e.assign(kaynak=ad), ad
    if e.index[0] >= b.index[0]:
        return b, None
    ortak = e.index.intersection(b.index[:30])
    if len(ortak) == 0:
        return b, f'{ad}:ortak yok'
    o = e.close.loc[ortak[0]] / b.close.loc[ortak[0]]
    if not (0.7 <= o <= 1.3):
        return b, f'{ad}:oran {o:.2g}'
    on = e[e.index < b.index[0]].assign(kaynak=ad)
    return pd.concat([on, b]), ad


def coin(host, sym):
    base = sym[:-4]
    b = binance(host, sym)
    if b is not None:
        b = b.assign(kaynak='binance')
    notlar = []
    g, k = gate(base), kucoin(base)
    # once en eski olani dene
    ad_s = sorted([(x.index[0], ad, x) for ad, x in (('gate', g), ('kucoin', k)) if x is not None and len(x)], key=lambda z: z[0])
    for _, ad, x in ad_s:
        b, n = ekle(b, x, ad)
        if n: notlar.append(n)
    return sym, b, ' '.join(notlar), {a: (x.index[0].date() if x is not None and len(x) else None) for a, x in (('gate', g), ('kucoin', k))}


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin', len(syms), flush=True)
    parca = []
    with ThreadPoolExecutor(6) as ex:
        for sym, d, nt, bas in ex.map(lambda s: coin(host, s), syms):
            if d is None or not len(d):
                print('YOK', sym, flush=True); continue
            d = d[~d.index.duplicated()].sort_index()
            print('KAY', sym, d.index[0].date(), d.kaynak.iloc[0], 'gate', bas['gate'], 'kucoin', bas['kucoin'], nt, flush=True)
            d.index.name = 'tarih'
            parca.append(d.reset_index().assign(sym=sym))
    D = pd.concat(parca)
    D.to_csv('gunluk.csv.gz', index=False, compression='gzip', float_format='%.6g')
    print('satir', len(D), 'coin', D.sym.nunique())
    ilk = D.groupby('sym').tarih.min()
    for y in ('2018-01-01', '2019-01-01', '2019-07-01', '2020-01-01'):
        print('baslangici', y, 'oncesi olan coin', (ilk < y).sum())


if __name__ == '__main__':
    main()
