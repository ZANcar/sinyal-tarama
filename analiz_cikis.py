# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru (kullanici, DASH ornegi): Gunluk LONG + HEPSI UYUMLU sinyallerinde buyuk hareketleri yakalamak icin hangi CIKIS?
# Giris: gunluk LRC300 LONG kosulu (kesismeden sonra, taramadaki tanim) + HEPSI UYUMLU (G TSI, H TSI, SAR ort) -> kapanistan, kaldiracsiz.
# Cikislar:
#   A: hedef +%20, stop giristeki SAR ort, en fazla 10 gun (bizim kural 4)
#   B: hedef yok; gunluk kapanis SAR ort altina inince cik (iz suren), en fazla 120 gun
#   C: yarisi +%20'de, kalani B ile
#   D: hedef yok; kapanis LRC alt bandinin altina inince cik, en fazla 120 gun
# Ayrica 120 gun icinde en yuksek fiyat (+%50 / +%80 / +%100 goruldu mu).
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

KOM = 0.1
MAXG = 120


def analiz(sym, d):
    df, ust = d.get('1d'), d.get('1w')
    if df is None or len(df) < af.LN + 60 or ust is None or len(ust) < 30:
        return []
    o, h, l, c = (df[x].values for x in ('open', 'high', 'low', 'close'))
    ct, tm = df['close_time'].values, df['time'].values
    n = len(c)
    f = af.filtreler(df)
    ort = f['ort']
    uct, uup, uok = ust['close_time'].values, *af.tsi_up(ust['close'].values)
    hi, lo, up, dn = st.lrc(h, l, af.LN)
    allc = np.sort(np.concatenate([up, dn]))
    out = []
    for idx, i in enumerate(allc):
        i = int(i)
        if i < af.LN + st.SLOPE_K:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = None
        for kk in range(i, min(nxt, i + af.TAKIP['1d'] + 1)):
            if st.sinif(hi, lo, c, kk) == 'LONG':
                k = kk
                break
        if k is None or k >= n - 2:
            continue
        p = np.searchsorted(uct, ct[k], side='right') - 1
        uyum = bool(f['tsi_ok'][k] and f['tsi'][k] and p >= 0 and uok[p] and uup[p] and ort[k] == ort[k] and c[k] > ort[k])
        if not uyum:
            continue
        g = c[k]
        son = min(k + MAXG, n - 1)
        r = dict(sym=sym, zaman=pd.to_datetime(tm[k], unit='ms'), mesafe=(g / max(hi[k], lo[k]) - 1) * 100,
                 acik=son < k + MAXG)
        mx = h[k + 1:son + 1].max() / g - 1
        r['max120'] = mx * 100
        # A
        stop0 = ort[k]
        ra = None
        for j in range(k + 1, min(k + 10, n - 1) + 1):
            if l[j] <= stop0:
                ra = (min(stop0, o[j]) / g - 1) * 100; break
            if h[j] >= g * 1.2:
                ra = 20.0; break
        r['A'] = (ra if ra is not None else (c[min(k + 10, n - 1)] / g - 1) * 100) - KOM
        # B ve C ve D
        rb = rd = None
        yarim = None
        gb = gd = MAXG
        for j in range(k + 1, son + 1):
            if yarim is None and h[j] >= g * 1.2:
                yarim = 20.0
            if rb is None and ort[j] == ort[j] and c[j] < ort[j]:
                rb, gb = (c[j] / g - 1) * 100, j - k
            if rd is None and c[j] < min(hi[j], lo[j]):
                rd, gd = (c[j] / g - 1) * 100, j - k
            if rb is not None and rd is not None:
                break
        if rb is None:
            rb = (c[son] / g - 1) * 100
        if rd is None:
            rd = (c[son] / g - 1) * 100
        r['B'], r['B_gun'] = rb - KOM, gb
        r['D'], r['D_gun'] = rd - KOM, gd
        # C: yarisi +20 (B cikisindan once geldiyse), kalani B
        if yarim is not None:
            # +20, B cikisindan once mi geldi
            jb = k + gb if gb < MAXG else son
            once = h[k + 1:jb + 1].max() >= g * 1.2
            r['C'] = (0.5 * 20 + 0.5 * rb if once else rb) - KOM
        else:
            r['C'] = rb - KOM
        out.append(r)
    return out


def pf(g):
    g = g.dropna().values
    k = -g[g < 0].sum()
    return g[g > 0].sum() / k if k > 0 else float('inf')


def satir(ad, x, orta):
    if len(x) < 5:
        return [f'  {ad}: n={len(x)} (cok az)']
    a, b = x[x.zaman < orta], x[x.zaman >= orta]
    S = [f'  {ad}: n={len(x)} ({x.sym.nunique()} coin) | 120 gunde en yuksek: medyan +%{x.max120.median():.0f}, '
         f'+%50 goren %{(x.max120 >= 50).mean()*100:.0f}, +%80 goren %{(x.max120 >= 80).mean()*100:.0f}, +%100 goren %{(x.max120 >= 100).mean()*100:.0f}']
    for k, ad2 in (('A', '+%20 hedef / SAR stop'), ('B', 'SAR ort iz suren'), ('C', 'yarisi +%20, kalani SAR'), ('D', 'LRC alt bant iz suren')):
        y = x[k]
        ek = f', sure med {x[k + "_gun"].median():.0f} gun' if k + '_gun' in x else ''
        S.append(f'     {k} {ad2:<24}: kazanc %{(y > 0).mean()*100:.0f} | ort %{y.mean():+.1f} med %{y.median():+.1f} | PF {pf(y):.2f} | '
                 f'en iyi %{y.max():+.0f}, en kotu %{y.min():+.0f}, +%50 ustu kazanc %{(y >= 50).mean()*100:.0f}{ek} | '
                 f'donem1/2 ort %{a[k].mean():+.1f} / %{b[k].mean():+.1f}')
    return S


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('1d', '1w')}
    ev = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, d in ex.map(load, syms):
            if not a1.gecerli(s, d.get('1d')):
                continue
            try:
                ev += analiz(s, d)
            except Exception as er:
                print('hata', s, er)
    df = pd.DataFrame(ev)
    df.to_csv('cikis_analiz.csv', index=False)
    orta = df.zaman.quantile(0.5)
    S = ['GUNLUK LONG + HEPSI UYUMLU: CIKIS KARSILASTIRMASI (kaldiracsiz, komisyon %0.1)',
         'A = +%20 hedef, stop giristeki SAR ort, en fazla 10 gun | B = kapanis SAR ort altina inince cik (en fazla 120 gun)',
         'C = yarisi +%20, kalani B | D = kapanis LRC alt bandin altina inince cik (en fazla 120 gun)', f'donem bolme {orta:%d.%m.%Y}', '']
    S += satir('TUM', df, orta)
    S += satir('mesafe >= %15', df[df.mesafe >= 15], orta)
    S += satir('2024 sonrasi', df[df.zaman >= '2024-01-01'], orta)
    S.append('')
    for _, r in df[df.sym == 'DASHUSDT'].tail(3).iterrows():
        S.append(f'DASH {r.zaman:%d.%m.%Y}: max120 +%{r.max120:.0f} | A %{r.A:+.1f} | B %{r.B:+.1f} ({r.B_gun:.0f} gun) | C %{r.C:+.1f} | D %{r.D:+.1f} ({r.D_gun:.0f} gun)')
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()} (kaldirilmis: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    txt = '\n'.join(S)
    open('cikis_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
