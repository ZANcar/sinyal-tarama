# -*- coding: utf-8 -*-
# TEK SEFERLIK: 2019-2022 boganda GUNLUK KAPANISLA 100x+ yapan butun coinler (Binance + Gate birlesik veri)
# ve dipten ONCE / dipte haftalik, aylik, 3 aylik LRC turuncu kesismeleri. Karsilastirma: rastgele 9 aylik pencerede kesisme olma olasiligi.
import time, requests, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

T0 = int(pd.Timestamp('2017-01-01').timestamp())
BAS, BIT = pd.Timestamp('2019-01-01'), pd.Timestamp('2022-06-30')
TF = {'1H': ('W-SUN', (10, 20, 50, 100)), '1A': ('MS', (10, 20)), '3A': ('QS', (10,))}


def gate(base):
    out, fr = [], T0
    now = int(time.time())
    for _ in range(6):
        to = min(fr + 999 * 86400, now)
        try:
            r = requests.get('https://api.gateio.ws/api/v4/spot/candlesticks',
                             params=dict(currency_pair=f'{base}_USDT', interval='1d', **{'from': fr}, to=to), timeout=20).json()
        except Exception:
            return None
        if not isinstance(r, list):
            return None
        out += r
        if to >= now:
            break
        fr = to + 86400
    if not out:
        return None
    d = pd.DataFrame([(int(x[0]), float(x[3]), float(x[4]), float(x[2])) for x in out], columns=['t', 'high', 'low', 'close'])
    d['tarih'] = pd.to_datetime(d.t, unit='s').dt.normalize()
    return d.drop_duplicates('tarih').set_index('tarih')[['high', 'low', 'close']]


def binance(host, sym):
    df = st.klines(host, sym, '1d', 3500)
    if df is None or not len(df):
        return None
    d = df[['high', 'low', 'close']].astype(float).copy()
    d.index = pd.to_datetime(df.time.values, unit='ms').normalize()
    return d


def birlesik(host, sym):
    b = binance(host, sym)
    g = gate(sym[:-4])
    if b is None and g is None:
        return None, '-'
    if b is None:
        return g, 'gate'
    if g is None or g.index[0] >= b.index[0]:
        return b, 'binance'
    # ayni sembol farkli token / token donusumu kontrolu: ilk ortak gunde iki borsanin kapanisi %30'dan fazla farkliysa Gate'i kullanma
    ortak = g.index.intersection(b.index[:30])
    if len(ortak) == 0:
        return b, 'binance (gate uyumsuz: ortak gun yok)'
    oran = g.close.loc[ortak[0]] / b.close.loc[ortak[0]]
    if not (0.7 <= oran <= 1.3):
        return b, f'binance (gate uyumsuz: fiyat orani {oran:.2g})'
    g = g[g.index < b.index[0]]
    # fiyat olcegi farkli olabilir (token donusumu): ilk ortak gunden kontrol yok, sadece once/sonra birlestir
    return pd.concat([g, b]).sort_index(), f'gate {g.index[0]:%m.%Y} + binance'


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(8) as ex:
        data = dict(zip(syms, ex.map(lambda s: birlesik(host, s), syms)))
    sonuc, sik = [], {}
    for s, (d, kay) in data.items():
        if d is None or len(d) < 200:
            continue
        w = d[(d.index >= BAS) & (d.index <= BIT)]
        if len(w) < 100:
            continue
        c = w.close.values
        tepe_i = int(np.argmax(c)); dip_i = int(np.argmin(c[:tepe_i + 1]))
        kat = c[tepe_i] / c[dip_i]
        # kesisme sikligi (taban) butun coinlerde
        for tf, (kural, lens) in TF.items():
            r = d.resample(kural, label='left', closed='left').agg({'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
            for ln in lens:
                if len(r) < ln + 5:
                    continue
                hi, lo, up, dn = st.lrc(r.high.values, r.low.values, ln)
                ups = [r.index[int(i)] for i in up if int(i) >= ln]
                yil = (r.index[-1] - r.index[ln]).days / 365
                if yil > 0.5:
                    k = sik.setdefault((tf, ln), [0, 0.0]); k[0] += len(ups); k[1] += yil
                if kat >= 100:
                    dip, tepe = w.index[dip_i], w.index[tepe_i]
                    hes = r.index[ln - 1] <= dip
                    yak = [u for u in ups if dip - pd.Timedelta(days=730) <= u <= tepe]
                    pen = [u for u in ups if dip - pd.Timedelta(days=183) <= u <= dip + pd.Timedelta(days=90)]
                    sonuc.append(dict(sym=s[:-4], kaynak=kay, kat=kat, dip=dip, tepe=tepe, tf=tf, ln=ln, hes=hes,
                                      pencere=len(pen) > 0,
                                      kes=', '.join(f"{u:%m.%Y}({'+' if u >= dip else ''}{(u - dip).days // 30}a, "
                                                    f"%{(d.close.asof(u + pd.Timedelta(days={'1H': 6, '1A': 27, '3A': 89}[tf])) / c[dip_i] - 1) * 100:+.0f} dipten)" for u in yak)))
    R = pd.DataFrame(sonuc)
    S = ['2019-2022 BOGASI: GUNLUK KAPANISLA 100x+ YAPAN COINLER | Binance + Gate birlesik | dip = tepe oncesi en dusuk gunluk kapanis',
         'kesisme listesi: dipten 2 yil once -> tepe arasi turuncu kesismeler. ay(+/-ay dibe gore, kesisme mumu kapanisinin dibe gore %si)',
         '"pencere" = dipten 6 ay once ile dipten 3 ay sonra arasinda kesisme var mi', '']
    coins = R[['sym', 'kat', 'dip', 'tepe', 'kaynak']].drop_duplicates('sym').sort_values('kat', ascending=False)
    S.append(f'100x+ coin sayisi: {len(coins)} | 500x+: {(coins.kat >= 500).sum()} | 1000x+: {(coins.kat >= 1000).sum()}')
    S.append('')
    S.append('== OZET: dip penceresinde (dipten -6 ay ... +3 ay) turuncu kesisme olan coin orani vs RASTGELE 9 aylik pencere ==')
    for (tf, ln), x in R.groupby(['tf', 'ln']):
        h = x[x.hes]
        oran = h.pencere.mean() * 100 if len(h) else np.nan
        k = sik.get((tf, ln), [0, 1])
        yillik = k[0] / k[1]                      # coin basina yilda kesisme
        p_rast = (1 - np.exp(-yillik * 0.75)) * 100   # 9 ayda en az 1 kesisme (Poisson yaklasimi)
        S.append(f'  {tf} LRC{ln:<3}: dipte hesaplanabilen {len(h):>3}/{len(x)} coin | pencerede kesisme olan %{oran:.0f} | rastgele 9 ayda kesisme olasiligi %{p_rast:.0f} (coin basina yilda {yillik:.2f} kesisme)')
    S.append('')
    S.append('== COIN COIN ==')
    for c_ in coins.itertuples():
        S.append(f'{c_.sym} {c_.kat:.0f}x | dip {c_.dip:%d.%m.%Y} -> tepe {c_.tepe:%d.%m.%Y} | veri: {c_.kaynak}')
        for _, q in R[R.sym == c_.sym].iterrows():
            if not q.hes:
                S.append(f'     {q.tf} LRC{q.ln}: dipte hesaplanamaz'); continue
            S.append(f"     {q.tf} LRC{q.ln}: {q.kes if q.kes else 'kesisme yok'}")
    open('bogalar2020.txt', 'w').write('\n'.join(S))
    print('\n=====OZET=====\n' + '\n'.join(S) + '\n=====SON=====')


if __name__ == '__main__':
    main()
