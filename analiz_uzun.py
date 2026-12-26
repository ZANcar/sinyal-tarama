# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru (kullanici): Haftalik TURUNCU kesismeden (mavi kirmiziyi yukari keser) sonra, sure sinirindan bagimsiz, yukselis olmus mu?
# Giris: kesisme haftasinin kapanisi. Olculen: 26 / 52 hafta icinde ve bugune kadar en yuksek fiyat,
# +%20 / +%50 / +%100'e ulasma, ulasana kadar en buyuk dusus, ulasma suresi, bugunku getiri.
# Karsilastirma: ayni olculerle RASTGELE haftalar (ayni coinler, ayni donem).
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

LENS = (100, 150, 300)
ESIK = (20, 50, 100)


def olc(h, l, c, k):
    g, n = c[k], len(c)
    r = dict(kalan=n - 1 - k, simdi=(c[-1] / g - 1) * 100)
    for w in (26, 52):
        if k + w <= n - 1:
            r[f'max{w}'] = (h[k + 1:k + w + 1].max() / g - 1) * 100
            r[f'min{w}'] = (l[k + 1:k + w + 1].min() / g - 1) * 100
        else:
            r[f'max{w}'] = r[f'min{w}'] = np.nan
    if k + 52 <= n - 1:
        seg_l, seg_h = l[k + 1:k + 53], h[k + 1:k + 53]
        d = int(np.argmin(seg_l))
        r['dip52'] = (seg_l[d] / g - 1) * 100
        r['dipten52'] = (seg_h[d:].max() / seg_l[d] - 1) * 100            # dipten sonraki en yuksek (ayni 52 hafta)
        r['dipsonra_ust52'] = float(seg_h[d:].max() > g)                    # dipten sonra kesisme fiyatini gecti mi
        dus30 = np.where(seg_l <= g * 0.7)[0]
        if len(dus30):
            j = int(dus30[0])
            r['d30'] = 1.0
            r['d30_sonra_ust'] = float(seg_h[j:].max() > g)                   # %30 dustukten sonra giris fiyatini gecti mi
            r['d30_sonra_25'] = float(seg_h[j:].max() >= g * 1.25)            # ... ve +%25'e cikti mi (1200 -> 600 -> 1500)
        else:
            r['d30'] = 0.0
            r['d30_sonra_ust'] = r['d30_sonra_25'] = np.nan
    else:
        r['dip52'] = r['dipten52'] = r['dipsonra_ust52'] = r['d30'] = r['d30_sonra_ust'] = r['d30_sonra_25'] = np.nan
    r['maxhep'] = (h[k + 1:].max() / g - 1) * 100 if k < n - 1 else np.nan
    for e in ESIK:
        hit = np.where(h[k + 1:] >= g * (1 + e / 100))[0]
        if len(hit):
            j = int(hit[0]) + 1
            r[f'sure{e}'] = j
            r[f'dd{e}'] = (l[k + 1:k + j + 1].min() / g - 1) * 100   # ulasana kadar en dusuk
        else:
            r[f'sure{e}'] = np.nan
            r[f'dd{e}'] = (l[k + 1:].min() / g - 1) * 100 if k < n - 1 else np.nan
    return r


def analiz(sym, df):
    ev, tb = [], []
    if df is None or len(df) < 130:
        return ev, tb
    h, l, c, tm = df.high.values, df.low.values, df.close.values, df.time.values
    n = len(c)
    for ln in LENS:
        if n < ln + 30:
            continue
        hi, lo, up, dn = st.lrc(h, l, ln)
        for i in up:
            i = int(i)
            if i < ln + st.SLOPE_K or i >= n - 1:
                continue
            r = dict(sym=sym, ln=ln, zaman=pd.to_datetime(tm[i], unit='ms'),
                     mesafe=(c[i] / max(hi[i], lo[i]) - 1) * 100,
                     kosul=st.sinif(hi, lo, c, i) == 'LONG' or any(st.sinif(hi, lo, c, k) == 'LONG' for k in range(i, min(i + 5, n))))
            r.update(olc(h, l, c, i))
            ev.append(r)
    for b in range(110, n - 1, 2):
        r = dict(sym=sym, zaman=pd.to_datetime(tm[b], unit='ms'))
        r.update(olc(h, l, c, b))
        tb.append(r)
    return ev, tb


def blok(ad, x):
    if len(x) < 5:
        return [f'  {ad}: n={len(x)} (cok az)']
    a = x.dropna(subset=['max26'])
    b = x.dropna(subset=['max52'])
    S = [f'  {ad}: n={len(x)} ({x.sym.nunique()} coin, {x.zaman.dt.to_period("W").nunique()} farkli hafta)']
    for e in ESIK:
        if len(a) >= 5:
            p26 = (a[f'sure{e}'] <= 26).mean() * 100
        else:
            p26 = np.nan
        p52 = (b[f'sure{e}'] <= 52).mean() * 100 if len(b) >= 5 else np.nan
        ph = x[f'sure{e}'].notna().mean() * 100
        ul = x[x[f'sure{e}'].notna()]
        dd = ul[f'dd{e}'].median() if len(ul) else np.nan
        sr = ul[f'sure{e}'].median() if len(ul) else np.nan
        S.append(f'     +%{e:<3}: 6 ayda %{p26:.0f} (n={len(a)}) | 1 yilda %{p52:.0f} (n={len(b)}) | bugune kadar %{ph:.0f} | '
                 f'ulasanlarda medyan sure {sr:.0f} hafta, once medyan dusus %{dd:.0f}')
    S.append(f'     6 ayda en yuksek medyan %{a.max26.median():+.0f}, en dusuk medyan %{a.min26.median():+.0f} | '
             f'bugune kadar en yuksek medyan %{x.maxhep.median():+.0f} | bugunku getiri medyan %{x.simdi.median():+.0f}, '
             f'pozitif olan %{(x.simdi > 0).mean()*100:.0f}')
    c = x.dropna(subset=['dip52'])
    if len(c) >= 5:
        d3 = c[c.d30 == 1]
        S.append(f'     [1 yil, n={len(c)}] dip medyan %{c.dip52.median():+.0f} | dipten sonra en yuksek: medyan +%{c.dipten52.median():.0f}, '
                 f'+%100 ustu %{(c.dipten52 >= 100).mean()*100:.0f}, +%150 ustu %{(c.dipten52 >= 150).mean()*100:.0f} | '
                 f'dipten sonra kesisme fiyatini gecti %{c.dipsonra_ust52.mean()*100:.0f}')
        if len(d3) >= 5:
            S.append(f'     once %30+ dustu: %{c.d30.mean()*100:.0f} | bunlarin %{d3.d30_sonra_ust.mean()*100:.0f}\'i sonra giris fiyatini gecti, '
                     f'%{d3.d30_sonra_25.mean()*100:.0f}\'i giristen +%25e cikti (1200->600->1500 tipi)')
    return S


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    ev, tb, t0 = [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, df) in enumerate(ex.map(lambda s: (s, st.klines(host, s, '1w', 400)), syms), 1):
            if not a1.gecerli(s, df):
                continue
            try:
                e, t = analiz(s, df)
                ev += e; tb += t
            except Exception as er:
                print('hata', s, er)
    df, tb = pd.DataFrame(ev), pd.DataFrame(tb)
    df.to_csv('uzun_analiz.csv', index=False)
    S = ['HAFTALIK TURUNCU KESISMEDEN SONRA YUKSELIS OLDU MU (sure sinirsiz) | kaldirilmis coinler dahil',
         'Giris = kesisme haftasinin kapanisi. "+%20: 6 ayda %X" = olaylarin yuzde kacinda 26 hafta icinde +%20 goruldu (en az 26 hafta verisi olanlar).',
         '"once medyan dusus" = hedefe ulasan olaylarda, ulasmadan once gorulen en dusuk fiyat (beklerken katlanilan zarar).',
         'Kaldirilmis coinler bugune kadar sonuclarini dusurur: sifira giden coin de olaya dahil.', '']
    S += blok('RASTGELE HAFTA (karsilastirma)', tb)
    S.append('')
    for ln in LENS:
        S += blok(f'LRC{ln} turuncu kesisme (hepsi)', df[df.ln == ln])
    S.append('')
    y = df[(df.ln == 100) & (df.mesafe >= 25)]
    S += blok('YFI BENZERI: LRC100, fiyat banttan %25+ yukarida', y)
    S += blok('YFI BENZERI + LONG kosulu (taramada sinyal olanlar)', y[y.kosul])
    S += blok('LRC100, fiyat banda yakin (< %25)', df[(df.ln == 100) & (df.mesafe < 25)])
    S += blok('LRC100, 2024 sonrasi kesismeler', df[(df.ln == 100) & (df.zaman >= '2024-01-01')])
    S.append('')
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()} (kaldirilmis: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    k = df[(df.sym == 'YFIUSDT') & (df.ln == 100)]
    if len(k):
        S.append('YFI LRC100 gecmis turuncu kesismeler: ' + '; '.join(
            f"{r.zaman:%d.%m.%Y} 6ay max %{r.max26:+.0f} min %{r.min26:+.0f}" for _, r in k.iterrows()))
    txt = '\n'.join(S)
    open('uzun_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
