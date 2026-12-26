# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru (kullanici, RARE ornegi): LRC300 TURUNCU kesisme mumunda TSI dipteyken (< -0.8 / -0.5) kirmizidan YESILE donuyorsa
# kisa surede guclu yukselis geliyor mu?
# Olay: turuncu kesisme mumu i (mavi kirmiziyi yukari keser). TSI degeri ve renk (LinReg(TSI) yukseliyor = yesil)
#   'donus' = bu mumda yesil, onceki mumda kirmizi; 'yesil' = bu mumda yesil.
# Giris: kesisme mumu kapanisi. Sonuc: 2 / 6 / 24 mum (4S: 8 saat / 1 gun / 4 gun) icindeki en yuksek,
#   %10 / %20 yukselis, %10 dusus, 24 mum sonra getiri, kural: stop -%10 / hedef +%20 (24 mum).
# Karsilastirma: KESISME OLMADAN TSI ayni kosulda (dipte yesile donus) olan mumlar (ayni coinler).
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_mesafe as am

KOM = 0.1
UF = {'4h': (2, 6, 24), '1d': (1, 3, 10)}


def sonuc(o, h, l, c, i, ufs):
    g, n = c[i], len(c)
    son = ufs[-1]
    if i + son > n - 1:
        return None
    r = {}
    for u in ufs:
        r[f'max{u}'] = (h[i + 1:i + u + 1].max() / g - 1) * 100
    r['y10'] = float(r[f'max{son}'] >= 10)
    r['y20'] = float(r[f'max{son}'] >= 20)
    r['d10'] = float(l[i + 1:i + son + 1].min() <= g * 0.9)
    r['ret'] = (c[i + son] / g - 1) * 100 - KOM
    k = None
    for j in range(i + 1, i + son + 1):
        if l[j] <= g * 0.9:
            k = (min(g * 0.9, o[j]) / g - 1) * 100; break
        if h[j] >= g * 1.2:
            k = 20.0; break
    r['kural'] = (k if k is not None else r['ret'] + KOM) - KOM
    return r


def analiz(sym, d):
    out = []
    for tf in ('4h', '1d'):
        df = d.get(tf)
        if df is None or len(df) < 360:
            continue
        o, h, l, c = (df[x].values for x in ('open', 'high', 'low', 'close'))
        tm = df['time'].values
        tv = am.tsi_deger(c)
        f = af.filtreler(df)
        yes = f['tsi'] & f['tsi_ok']
        don = np.zeros(len(c), bool)
        don[1:] = yes[1:] & ~yes[:-1]
        hi, lo, up, dn = st.lrc(h, l, 300)
        kes = np.zeros(len(c), bool)
        kes[up.astype(int)] = True
        yakin = pd.Series(kes).rolling(7, center=True, min_periods=1).max().values.astype(bool)   # +-3 mum icinde kesisme
        ufs = UF[tf]
        for i in range(310, len(c) - ufs[-1] - 1):
            if kes[i]:
                tip = 'kesisme'
            elif don[i] and tv[i] < -0.5 and not yakin[i]:
                tip = 'kesismesiz'
            else:
                continue
            r = sonuc(o, h, l, c, i, ufs)
            if r is None:
                continue
            out.append(dict(sym=sym, tf=tf, tip=tip, zaman=pd.to_datetime(tm[i], unit='ms'), tsi=tv[i],
                            tsimin=tv[max(i - 3, 0):i + 1].min(), yesil=bool(yes[i]), donus=bool(don[i] or (yes[i] and i > 0 and not yes[i - 1]) or (yes[i] and i > 1 and not yes[i - 2])), **r))
    return out


def satir(ad, x, orta, ufs):
    if len(x) < 5:
        return f'  {ad:<46} n={len(x)} (cok az)'
    a, b = x[x.zaman < orta], x[x.zaman >= orta]
    def pf(g):
        g = g.dropna().values
        k = -g[g < 0].sum()
        return g[g > 0].sum() / k if k > 0 else float('inf')
    return (f'  {ad:<46} n={len(x):>5} | en yuksek medyan: {ufs[0]}m +%{x[f"max{ufs[0]}"].median():.1f}, {ufs[1]}m +%{x[f"max{ufs[1]}"].median():.1f}, '
            f'{ufs[2]}m +%{x[f"max{ufs[2]}"].median():.1f} | %10 yuk %{x.y10.mean()*100:.0f}, %20 yuk %{x.y20.mean()*100:.0f}, %10 dus %{x.d10.mean()*100:.0f} | '
            f'getiri ort %{x.ret.mean():+.2f} | kural(-10/+20) ort %{x.kural.mean():+.2f} PF {pf(x.kural):.2f} | donem1/2 kural %{a.kural.mean():+.2f} / %{b.kural.mean():+.2f}')


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d')}
    ev = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, d in ex.map(load, syms):
            if not a1.gecerli(s, d.get('4h')):
                continue
            try:
                ev += analiz(s, d)
            except Exception as er:
                print('hata', s, er)
    df = pd.DataFrame(ev)
    S = ['TURUNCU KESISME + TSI DIPTE YESILE DONUS (kullanici, RARE ornegi) | LRC300 | kaldirilmis coinler dahil',
         'Giris kesisme mumu kapanisi. "donus" = TSI (LinReg) kesisme mumunda ya da 2 mum oncesine kadar kirmizidan yesile dondu.',
         'Karsilastirma "kesismesiz" = kesisme yokken (+-3 mum) TSI -0.5 altinda yesile donen mumlar. kural = stop -%10 / hedef +%20.']
    for tf, ad in (('4h', '4S (2m = 8 saat, 6m = 1 gun, 24m = 4 gun)'), ('1d', 'G (1m, 3m, 10m = gun)')):
        x0 = df[df.tf == tf]
        if not len(x0):
            continue
        k = x0[x0.tip == 'kesisme']
        orta = k.zaman.quantile(0.5)
        ufs = UF[tf]
        S.append('')
        S.append(f'===== {ad} =====')
        S.append(satir('TUM turuncu kesismeler', k, orta, ufs))
        S.append(satir('kesisme, TSI yesil', k[k.yesil], orta, ufs))
        S.append(satir('kesisme, TSI kirmizi', k[~k.yesil], orta, ufs))
        S.append(satir('kesisme + TSI < -0.5 + yesile donus', k[(k.tsimin < -0.5) & k.donus], orta, ufs))
        S.append(satir('kesisme + TSI < -0.8 + yesile donus (RARE gibi)', k[(k.tsimin < -0.8) & k.donus], orta, ufs))
        S.append(satir('kesisme + TSI < -0.8 (renk farketmez)', k[k.tsimin < -0.8], orta, ufs))
        z = x0[x0.tip == 'kesismesiz']
        S.append(' -- karsilastirma: kesisme YOK --')
        S.append(satir('TSI < -0.5 yesile donus, kesismesiz', z, orta, ufs))
        S.append(satir('TSI < -0.8 yesile donus, kesismesiz', z[z.tsimin < -0.8], orta, ufs))
    S.append('')
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()}')
    r = df[(df.sym == 'RAREUSDT') & (df.tip == 'kesisme') & (df.zaman >= '2026-11-01')]
    for _, q in r.iterrows():
        S.append(f'RARE {q.tf} {q.zaman}: TSI {q.tsi:.2f} (min {q.tsimin:.2f}), donus {q.donus}, 2m/1m max +%{q.get("max2", q.get("max1", np.nan)):.0f}')
    txt = '\n'.join(S)
    open('dip_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
