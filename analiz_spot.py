# -*- coding: utf-8 -*-
# TEK SEFERLIK (analiz dali, taramayi ETKILEMEZ, emir YOK): SPOT alim icin haftalik / aylik LRC turuncu kesismeler,
# COK UZUNLUK (300 250 200 150 100 75 50 30 20 10), CIKIS KURALLARI mum mum. Veri: Gate (2017+) + Binance gunluk birlesik.
import numpy as np, pandas as pd, os
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
from analiz_2020 import birlesik

LENS = (300, 250, 200, 150, 100, 75, 50, 30, 20, 10)
TFR = {'1H': 'W-MON', '1A': 'MS'}
CAP = {'1H': 156, '1A': 36}            # en fazla tutma (mum): 3 yil
R_ADIM = {'1H': 4, '1A': 1}
STRATS = ['TUT1Y', 'TUT3Y', 'TSI_SAR', 'TSI_SAR_2x', 'IZ40', 'IZ50', 'IZ40_2x', 'YARI2x_IZ40', 'YARI3x_TSI2x', 'YESIL']


def cikislar(c, h, l, i, cap, red_sar, yesil_idx, tf):
    """giris i kapanisi; donus: {strateji: (kat, mum, acik_mi)}"""
    g = c[i]; n = len(c)
    son = min(i + cap, n - 1)
    acik_veri = (i + cap) > n - 1
    r = {}
    yil = 12 if tf == '1A' else 52
    def kapat(j, kat, acik=False):
        return (kat, j - i, acik)
    # sabit tutma
    j1 = i + yil
    r['TUT1Y'] = kapat(min(j1, n - 1), c[min(j1, n - 1)] / g, j1 > n - 1)
    r['TUT3Y'] = kapat(son, c[son] / g, acik_veri)
    mx = g; gord2 = False
    res = {}
    yari2 = yari3 = None
    for j in range(i + 1, son + 1):
        mx = max(mx, c[j])
        if c[j] >= 2 * g: gord2 = True
        if 'TSI_SAR' not in res and red_sar[j]:
            res['TSI_SAR'] = kapat(j, c[j] / g)
        if 'TSI_SAR_2x' not in res and gord2 and red_sar[j]:
            res['TSI_SAR_2x'] = kapat(j, c[j] / g)
        if 'IZ40' not in res and c[j] <= 0.6 * mx:
            res['IZ40'] = kapat(j, c[j] / g)
        if 'IZ50' not in res and c[j] <= 0.5 * mx:
            res['IZ50'] = kapat(j, c[j] / g)
        if 'IZ40_2x' not in res and gord2 and c[j] <= 0.6 * mx:
            res['IZ40_2x'] = kapat(j, c[j] / g)
        if yari2 is None and h[j] >= 2 * g:
            yari2 = j
        if 'YARI2x_IZ40' not in res and yari2 is not None and j > yari2 and c[j] <= 0.6 * mx:
            res['YARI2x_IZ40'] = kapat(j, 0.5 * 2 + 0.5 * c[j] / g)
        if yari3 is None and h[j] >= 3 * g:
            yari3 = j
        if 'YARI3x_TSI2x' not in res and gord2 and red_sar[j] and (yari3 is None or j > yari3):
            res['YARI3x_TSI2x'] = kapat(j, (0.5 * 3 + 0.5 * c[j] / g) if yari3 is not None else c[j] / g)
        if 'YESIL' not in res and yesil_idx is not None and j in yesil_idx:
            res['YESIL'] = kapat(j, c[j] / g)
    son_kat = c[son] / g
    for s in STRATS[2:]:
        if s not in res:
            if s == 'YARI2x_IZ40' and yari2 is not None:
                res[s] = kapat(son, 0.5 * 2 + 0.5 * son_kat, acik_veri)
            elif s == 'YARI3x_TSI2x' and yari3 is not None:
                res[s] = kapat(son, 0.5 * 3 + 0.5 * son_kat, acik_veri)
            else:
                res[s] = kapat(son, son_kat, acik_veri)
    r.update(res)
    return r


def coin(sym, d):
    out = []
    if d is None or len(d) < 120:
        return out
    for tf, kural in TFR.items():
        w = d.resample(kural, label='left', closed='left').agg({'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
        n = len(w)
        if n < 25:
            continue
        h, l, c = (w[x].values.astype(float) for x in ('high', 'low', 'close'))
        f = af.filtreler(w)
        ort = f['ort']
        yes = f['tsi'] & f['tsi_ok']
        red_sar = (f['tsi_ok'] & ~f['tsi']) & (c < np.nan_to_num(ort, nan=-np.inf))
        don = yes & ~np.r_[False, yes[:-1]]
        don3 = pd.Series(don).rolling(3, min_periods=1).max().fillna(0).astype(bool).values
        sik = (pd.Series(c).rolling(20).max() / pd.Series(c).rolling(20).min()).values
        tm = w.index
        kes = {}
        for ln in LENS:
            if n < ln + 10:
                continue
            _, _, up, dn = st.lrc(h, l, ln)
            up = [int(i) for i in up if i >= ln + st.SLOPE_K]
            kes[ln] = (up, set(int(i) for i in dn))
        tum_up = np.zeros(n, int)
        for ln, (up, _) in kes.items():
            for i in up:
                tum_up[max(0, i - 2):i + 3] += 1
        ozl = lambda i: dict(sym=sym, tf=tf, zaman=tm[i], fiyat=c[i], yas=i, tsi_don3=bool(don3[i]), sik=sik[i],
                             sar_ust=bool(c[i] > (ort[i] if ort[i] == ort[i] else np.inf)), coklu=int(tum_up[i]))
        for ln, (up, dn) in kes.items():
            for i in up:
                if i >= n - 1:
                    continue
                for s, (kat, m, ac) in cikislar(c, h, l, i, CAP[tf], red_sar, dn, tf).items():
                    out.append(dict(ozl(i), ln=ln, strat=s, kat=kat, mum=m, acik=ac))
        for i in range(30, n - 1, R_ADIM[tf]):
            for s, (kat, m, ac) in cikislar(c, h, l, i, CAP[tf], red_sar, None, tf).items():
                out.append(dict(ozl(i), ln=0, strat=s, kat=kat, mum=m, acik=ac))
    return out


def ozet(D):
    def sat(x):
        k = x.kat.clip(lower=1e-4)
        return pd.Series(dict(n=len(x), ort=k.mean(), med=k.median(), geo=np.exp(np.log(k).mean()),
                              iki=(k >= 2).mean(), yari=(k <= 0.5).mean(), mum=x.mum.mean()))
    D = D.copy()
    D['donem'] = np.where(D.zaman < '2023-01-01', 'A', 'B')
    D['kural'] = D.tsi_don3 & (D.yas >= 64) & (D.sik <= 2)
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 2000)
    kapali = D   # acik islemler son fiyattan degerlenir (spot)
    print('=====OZET (acik islemler son fiyattan)=====')
    for tf in TFR:
        x = kapali[kapali.tf == tf]
        print(f'\n######## {tf} : uzunluk x strateji x donem ########')
        g = x.groupby(['ln', 'strat', 'donem']).apply(sat).round(2)
        print(g.to_string())
        print(f'\n######## {tf} : KURAL (TSI don3 + yas>=64 + sikisma<=2) ########')
        g = x[x.kural].groupby(['ln', 'strat', 'donem']).apply(sat).round(2)
        print(g.to_string())
        print(f'\n######## {tf} : COKLU uzunluk ayni anda (>=3) ########')
        g = x[(x.coklu >= 3) & (x.ln > 0)].groupby(['strat', 'donem']).apply(sat).round(2)
        print(g.to_string())
    print('=====SON=====')


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin', len(syms), flush=True)
    rows = []
    with ThreadPoolExecutor(8) as ex:
        for k, (s, (d, kay)) in enumerate(zip(syms, ex.map(lambda s: birlesik(host, s), syms)), 1):
            try:
                rows += coin(s, d)
            except Exception as e:
                print('hata', s, e, flush=True)
            if k % 100 == 0:
                print(k, len(rows), flush=True)
    D = pd.DataFrame(rows)
    D.to_csv('spot_islem.csv.gz', index=False, compression='gzip', float_format='%.5g')
    ozet(D)


if __name__ == '__main__':
    main()
