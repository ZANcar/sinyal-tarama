# -*- coding: utf-8 -*-
# TEK SEFERLIK ISLEM SIMULASYONU (taramayi ETKILEMEZ, emir GONDERMEZ, Telegram'a mesaj GONDERMEZ)
# LRC300 + LONG kosulu sinyallerinde (HEPSI UYUMLU ve tum kesismeler), farkli stop/hedef kurallariyla net sonuc.
# Giris: sinyal mumunun kapanisi. Ayni mumda stop ve hedef gorulurse ONCE STOP sayilir (temkinli).
# Komisyon: islem basina %0.1 (giris+cikis). Sonuclar FIYAT yuzdesi; 5x kaldiracta etki x5.
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

KOM = 0.1
SURE = {'4h': 24, '1d': 10}
SURE_AD = {'4h': '4 gun', '1d': '10 gun'}
VARYANT = [
    ('1) Stop -5 / hedef +10', dict(stop=-5, hedef=10)),
    ('2) Stop -5 / hedef +20', dict(stop=-5, hedef=20)),
    ('3) Stop -10 / hedef +20', dict(stop=-10, hedef=20)),
    ('4) Stop giristeki SAR ort / hedef +20', dict(stop='ort0', hedef=20)),
    ('5) Kapanis SAR ort altina inince cik', dict(stop='iz', hedef=None)),
    ('6) 5 + hedef +20', dict(stop='iz', hedef=20)),
    ('7) Sadece sure (stop/hedef yok)', dict(stop=None, hedef=None)),
]


def simule(o, h, l, c, ort, k, uf, stop, hedef):
    giris = c[k]
    sabit = None
    if isinstance(stop, (int, float)):
        sabit = giris * (1 + stop / 100)
    elif stop == 'ort0':
        sabit = ort[k] if ort[k] == ort[k] and ort[k] < giris else None
    for j in range(k + 1, k + uf + 1):
        if sabit is not None and l[j] <= sabit:
            return (min(sabit, o[j]) / giris - 1) * 100 - KOM, j - k   # bosluk acilirsa acilis fiyatindan
        if hedef is not None and h[j] >= giris * (1 + hedef / 100):
            return hedef - KOM, j - k
        if stop == 'iz' and ort[j] == ort[j] and c[j] < ort[j]:
            return (c[j] / giris - 1) * 100 - KOM, j - k
    return (c[k + uf] / giris - 1) * 100 - KOM, uf


def analiz(sym, d):
    out = []
    for tf in ('4h', '1d'):
        df, ust = d.get(tf), d.get(af.UST[tf])
        if df is None or len(df) < af.LN + 60:
            continue
        o, h, l, c, ct = df['open'].values, df['high'].values, df['low'].values, df['close'].values, df['close_time'].values
        n = len(c)
        f = af.filtreler(df)
        uf_ = None
        if ust is not None and len(ust) > 30:
            uf_ = (ust['close_time'].values, *af.tsi_up(ust['close'].values))
        hi, lo, up, dn = st.lrc(h, l, af.LN)
        allc = np.sort(np.concatenate([up, dn]))
        uf = SURE[tf]
        for idx, i in enumerate(allc):
            i = int(i)
            if i < af.LN + st.SLOPE_K:
                continue
            nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
            k_ev, yon = None, None
            for k in range(i, nxt):
                s = st.sinif(hi, lo, c, k)
                if s:
                    k_ev, yon = k, s
                    break
            if k_ev is None or k_ev - i > af.TAKIP[tf] or yon != 'LONG':
                continue
            k = k_ev
            if k + uf > n - 1:
                continue
            tsi = f['tsi_ok'][k] and f['tsi'][k]
            tsu = False
            if uf_ is not None:
                p = np.searchsorted(uf_[0], ct[k], side='right') - 1
                tsu = bool(p >= 0 and uf_[2][p] and uf_[1][p])
            sar = f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k]
            r = dict(sym=sym, tf=tf, zaman=pd.to_datetime(df['time'].values[k], unit='ms'), hepsi=bool(tsi and tsu and sar))
            for ad, v in VARYANT:
                r[ad], _ = simule(o, h, l, c, f['ort'], k, uf, **v)
            out.append(r)
    return out


def ozet(df):
    s = [f'ISLEM SIMULASYONU (LONG, giris sinyal kapanisi, komisyon %{KOM}, sonuc FIYAT %; 5x kaldiracta x5)',
         'kazanc = kazanan islem orani | ort/med = islem basina | toplam = tum islemlerin toplami | en kotu = tek islem',
         'PF = kazanclar toplami / kayiplar toplami (1 ustu karli) | DD = islemler sirayla yapilsaydi en buyuk dusus (%-puan)']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        orta = df[df.tf == tf]['zaman'].quantile(0.5)
        for grup, m in (('HEPSI UYUMLU', True), ('TUM KESISMELER', None)):
            x = df[df.tf == tf] if m is None else df[(df.tf == tf) & (df.hepsi == m)]
            x = x.sort_values('zaman')
            if not len(x):
                continue
            s.append('')
            s.append(f'===== {tfad[tf]} LONG {grup} (n={len(x)}, {x.zaman.dt.date.nunique()} farkli gun, en fazla {SURE_AD[tf]}) =====')
            for ad, _ in VARYANT:
                g = x[ad].values
                kaz, kay = g[g > 0].sum(), -g[g < 0].sum()
                pf = kaz / kay if kay > 0 else float('inf')
                eq = np.cumsum(g)
                dd = (np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])).max()
                a, b = x[x.zaman < orta][ad], x[x.zaman >= orta][ad]
                s.append(f'{ad:<40} kazanc %{(g > 0).mean()*100:.0f} | ort %{g.mean():+.2f} | med %{np.median(g):+.2f} | '
                         f'toplam %{g.sum():+.0f} | en kotu %{g.min():.1f} | PF {pf:.2f} | DD %{dd:.0f} | '
                         f'1.yari ort %{a.mean():+.2f}, 2.yari ort %{b.mean():+.2f}')
    s.append('')
    s.append('Not: islemler ayni gunlerde kumelenir (ayni anda bircok coin), gercekte hepsine ayni anda girilemeyebilir; '
             'DD bu yuzden iyimser olabilir. Funding ucreti ve kayma (slippage) dahil degil.')
    return '\n'.join(s)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d', '1w')}
    ev, t0 = [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            if not a1.gecerli(s, d.get('4h')):
                continue
            try:
                ev += analiz(s, d)
            except Exception as er:
                print('hata', s, er)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('islem_analiz.csv', index=False)
    txt = ozet(df) + f"\nKaldirilmis coinlerden gelen islem: {int(df.sym.isin(a1.KALDIRILAN).sum())} (coin: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()})"
    k = df[(df.tf == '4h') & (df.hepsi) & df.sym.isin(a1.KALDIRILAN)]
    if len(k):
        txt += '\n4S HEPSI UYUMLU, sadece kaldirilmis coinler, kural 4 sonuclari: ' + ', '.join(f"{r.sym} %{r['4) Stop giristeki SAR ort / hedef +20']:+.1f}" for _, r in k.iterrows())
    open('islem_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
