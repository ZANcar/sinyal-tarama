# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru: RADAR (30 gunluk tepeden -%50'den fazla dusmus + son 1 gun hacim normalin 1.5 kati) listesindeki coinlerde
#       islem acmak PARA kazandiriyor mu? (pompa ihtimalini 6 kat artiriyordu; ani dususler de olabilir)
# Girisler (4S mum kapanisi):
#   R0: radar yeni basladi (onceki 6 mumda radar yoktu) -> hemen al
#   R1: radar aktif (son 6 mumda) + TSI kirmizidan yesile dondu
#   R2: radar aktif + TSI yesile dondu + kapanis 4S SAR ort ustu
#   R3: radar aktif + kapanis son 12 mumun en yuksegini kirdi (kirilim)
# Karsilastirma: AYNI tetikler radar OLMADAN (ayni coinler, ayni donem).
# Cikislar: A = stop -%10 / hedef +%20 / 24 mum | B = stop -%15 / hedef +%40 / 24 mum | C = tepeden -%15 iz suren, en fazla 42 mum
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

KOM = 0.1


def cik(o, h, l, c, i, tip):
    g, n = c[i], len(c)
    if tip == 'C':
        tepe, son = g, min(i + 42, n - 1)
        for j in range(i + 1, son + 1):
            if l[j] <= tepe * 0.85:
                return (min(tepe * 0.85, o[j]) / g - 1) * 100 - KOM
            tepe = max(tepe, h[j])
        return (c[son] / g - 1) * 100 - KOM
    s, t = (0.90, 1.20) if tip == 'A' else (0.85, 1.40)
    son = min(i + 24, n - 1)
    for j in range(i + 1, son + 1):
        if l[j] <= g * s:
            return (min(g * s, o[j]) / g - 1) * 100 - KOM
        if h[j] >= g * t:
            return (t - 1) * 100 - KOM
    return (c[son] / g - 1) * 100 - KOM


def analiz(sym, df):
    if df is None or len(df) < 400:
        return []
    o, h, l, c, qv, tm = (df[x].values.astype(float) for x in ('open', 'high', 'low', 'close', 'qv', 'time'))
    n = len(c)
    s = pd.Series
    dd = (s(c) / s(h).rolling(180).max() - 1).values
    vol6 = (s(qv).rolling(6).mean() / s(qv).shift(6).rolling(60).median()).values
    radar = (dd < -0.5) & (vol6 > 1.5)
    rad_akt = s(radar).rolling(6, min_periods=1).max().fillna(0).astype(bool).values
    rad_bas = radar & ~s(radar).shift(1).rolling(6, min_periods=1).max().fillna(0).astype(bool).values
    f = af.filtreler(df)
    yes = f['tsi'] & f['tsi_ok']
    don = np.zeros(n, bool); don[1:] = yes[1:] & ~yes[:-1]
    sar = c > np.nan_to_num(f['ort'], nan=np.inf)
    kir = np.zeros(n, bool); kir[12:] = c[12:] > s(h).rolling(12).max().shift(1).values[12:]
    tet = {'R0': rad_bas, 'R1': don, 'R2': don & sar, 'R3': kir}
    out = []
    for i in range(200, n - 25):
        for k, t in tet.items():
            if not t[i]:
                continue
            if k == 'R0':
                grup = 'radar'
            else:
                grup = 'radar' if rad_akt[i] else 'radarsiz'
                if grup == 'radarsiz' and (i % 5):          # radarsiz tetikler cok fazla: her 5 mumdan birini al
                    continue
            out.append(dict(sym=sym, giris=k, grup=grup, zaman=pd.to_datetime(tm[i], unit='ms'),
                            A=cik(o, h, l, c, i, 'A'), B=cik(o, h, l, c, i, 'B'), C=cik(o, h, l, c, i, 'C'),
                            max24=(h[i + 1:i + 25].max() / c[i] - 1) * 100, min24=(l[i + 1:i + 25].min() / c[i] - 1) * 100))
    return out


def pf(g):
    g = g.dropna().values
    k = -g[g < 0].sum()
    return g[g > 0].sum() / k if k > 0 else float('inf')


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    ev = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s_, df in ex.map(lambda s_: (s_, st.klines(host, s_, '4h', af.BARS['4h'])), syms):
            if df is None or not a1.gecerli(s_, df):
                continue
            try:
                ev += analiz(s_, df)
            except Exception as er:
                print('hata', s_, er)
    D = pd.DataFrame(ev)
    orta = D[D.grup == 'radar'].zaman.quantile(0.5)
    S = ['RADAR ISLEM TESTI | 4S | radar = 30g tepeden -%50+ ve son 1 gun hacim > 1.5x | kaldirilmis coinler dahil, komisyon %0.1',
         'A = stop -10 / hedef +20 / 4 gun | B = stop -15 / hedef +40 / 4 gun | C = tepeden -%15 iz suren, en fazla 7 gun',
         'R0 = radar basladi, hemen al | R1 = + TSI yesile dondu | R2 = + TSI yesil donus + SAR ort ustu | R3 = + 2 gunluk tepe kirildi', '']
    for k in ('R0', 'R1', 'R2', 'R3'):
        S.append(f'===== {k} =====')
        for g in ('radar', 'radarsiz'):
            x = D[(D.giris == k) & (D.grup == g)]
            if len(x) < 10:
                continue
            a, b = x[x.zaman < orta], x[x.zaman >= orta]
            S.append(f'  {g:<9} n={len(x):>6} ({x.sym.nunique()} coin) | 4 gunde +%20 goren %{(x.max24 >= 20).mean()*100:.0f}, -%20 goren %{(x.min24 <= -20).mean()*100:.0f}')
            for c in ('A', 'B', 'C'):
                y = x[c]
                S.append(f'     {c}: kazanc %{(y > 0).mean()*100:3.0f} | ort %{y.mean():+6.2f} med %{y.median():+6.2f} | PF {pf(y):5.2f} | '
                         f'donem1/2 ort %{a[c].mean():+.2f} / %{b[c].mean():+.2f}')
    txt = '\n'.join(S)
    open('radar_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
