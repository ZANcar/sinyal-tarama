# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# kullanicinin sistemi: TESPIT (haftalik turuncu kesisme, fiyat g) -> TAKIP (1 yil) -> GIRIS -> CIKIS. Kaldiracsiz.
# Girisler (gunluk veride, kesisme haftasi kapandiktan sonra):
#   G1: fiyat g*0.70'e iner (limit alim; bosluk varsa acilistan)
#   G2: once g*0.70'e iner, SONRA gunluk HEPSI UYUMLU (G TSI yesil + H TSI yesil + kapanis G SAR ort ustu) -> kapanistan al
#   G3: kesismeden sonraki ilk gunluk HEPSI UYUMLU -> kapanistan al
# Cikislar (girisden en fazla 365 gun):
#   C1: kesisme fiyati g'ye ulasinca | C2: g*1.25'e ulasinca | C3: gunluk kapanis SAR ort altina inince
#   C2s: C2 + stop girisin %30 alti
# Karsilastirma: ayni kurallar RASTGELE haftalarda (ayni coinler, ayni donem).
import os, time, zlib
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

TESPIT = os.environ.get('TESPIT', '1w')          # '1w' haftalik kesisme, '1d' gunluk kesisme
LENS = (100, 150) if TESPIT == '1w' else (300,)
PEN = 365 if TESPIT == '1w' else 180
KOM = 0.1
DUS = float(os.environ.get('DUSUS', '0.30'))   # giris icin kesisme fiyatina gore dusus esigi
ES = 1 - DUS


def cikis(o, h, l, c, ort, j, p, g, tip):
    son = min(j + PEN, len(c) - 1)
    hedef = {'C1': g, 'C2': g * 1.25, 'C2s': g * 1.25}.get(tip)
    stop = p * 0.70 if tip == 'C2s' else None
    mn = p
    for m in range(j + 1, son + 1):
        if stop is not None and l[m] <= stop:
            mn = min(mn, stop)
            return (min(stop, o[m]) / p - 1) * 100 - KOM, m - j, (mn / p - 1) * 100, 'stop'
        mn = min(mn, l[m])
        if hedef is not None and h[m] >= hedef:
            return (max(hedef, o[m]) / p - 1) * 100 - KOM, m - j, (mn / p - 1) * 100, 'hedef'
        if tip == 'C3' and ort[m] == ort[m] and c[m] < ort[m]:
            return (c[m] / p - 1) * 100 - KOM, m - j, (mn / p - 1) * 100, 'sar'
    acik = son < j + PEN   # veri bitti, islem hala acik
    return (c[son] / p - 1) * 100 - KOM, son - j, (mn / p - 1) * 100, 'acik' if acik else 'sure'


def olay(dd, ct_w, i_close_ms, g, sym, ln, zaman, rastgele):
    o, h, l, c, ort, uy, dct = dd
    s = int(np.searchsorted(dct, i_close_ms, side='right'))
    if s >= len(c) - 5:
        return []
    e = min(s + PEN, len(c))
    out = []
    # girisler
    gir = {}
    d30 = None
    for j in range(s, e):
        if d30 is None and l[j] <= g * ES:
            d30 = j
            gir['G1'] = (j, min(g * ES, o[j]))
        if 'G3' not in gir and uy[j]:
            gir['G3'] = (j, c[j])
        if d30 is not None and j > d30 and 'G2' not in gir and uy[j]:
            gir['G2'] = (j, c[j])
        if len(gir) == 3:
            break
    base = dict(sym=sym, ln=ln, zaman=zaman, rastgele=rastgele)
    for gk in ('G1', 'G2', 'G3'):
        if gk not in gir:
            out.append(dict(base, giris=gk, girdi=0))
            continue
        j, p = gir[gk]
        r = dict(base, giris=gk, girdi=1, bekleme=j - s, giris_fiyat_oran=(p / g - 1) * 100)
        for ck in ('C1', 'C2', 'C3', 'C2s'):
            ret, gun, dd_, sebep = cikis(o, h, l, c, ort, j, p, g, ck)
            r[f'{ck}_ret'], r[f'{ck}_gun'], r[f'{ck}_dd'], r[f'{ck}_seb'] = ret, gun, dd_, sebep
        out.append(r)
    return out


def analiz(sym, d):
    w, dly = d.get('1w'), d.get('1d')
    if w is None or dly is None or len(w) < 60 or len(dly) < 360:
        return []
    f = af.filtreler(dly)
    wu, wok = af.tsi_up(w['close'].values)
    wct = w['close_time'].values
    dct = dly['close_time'].values
    p = np.searchsorted(wct, dct, side='right') - 1          # her gun icin son KAPANMIS hafta
    ust = np.where(p >= 0, wu[np.clip(p, 0, None)] & wok[np.clip(p, 0, None)], False)
    c_d = dly['close'].values
    uy = f['tsi'] & f['tsi_ok'] & ust & (f['ort'] == f['ort']) & (c_d > np.nan_to_num(f['ort'], nan=np.inf))
    dd = (dly['open'].values, dly['high'].values, dly['low'].values, c_d, f['ort'], uy, dct)
    T = w if TESPIT == '1w' else dly
    h, l, c, tm = T['high'].values, T['low'].values, T['close'].values, T['time'].values
    tct = T['close_time'].values
    out = []
    for ln in LENS:
        if len(c) < ln + 30:
            continue
        hi, lo, up, dn = st.lrc(h, l, ln)
        for i in up:
            i = int(i)
            if i < ln + st.SLOPE_K:
                continue
            out += olay(dd, tct, tct[i], c[i], sym, ln, pd.to_datetime(tm[i], unit='ms'), False)
    rng = np.random.default_rng(zlib.crc32(sym.encode()))
    bas = 110 if TESPIT == '1w' else 330
    if len(c) > bas + 2:
      for i in rng.choice(np.arange(bas, len(c) - 1), size=min(12, len(c) - bas - 1), replace=False):
        out += olay(dd, tct, tct[i], c[i], sym, 0, pd.to_datetime(tm[i], unit='ms'), True)
    return out


def pf(g):
    g = g.dropna().values
    k = -g[g < 0].sum()
    return g[g > 0].sum() / k if k > 0 else float('inf')


def ozet(df):
    S = [f'TESPIT -> TAKIP -> GIRIS -> CIKIS (tespit {TESPIT} turuncu kesisme, kaldiracsiz, takip ve islem en fazla {PEN} gun)',
         f'DUSUS ESIGI %{DUS*100:.0f} | G1 = kesisme fiyatinin %{DUS*100:.0f} alti | G2 = %{DUS*100:.0f} dususten SONRA gunluk HEPSI UYUMLU | G3 = ilk gunluk HEPSI UYUMLU',
         'C1 = kesisme fiyati | C2 = kesisme +%25 | C3 = gunluk kapanis SAR ort alti | C2s = C2 + stop -%30',
         'girdi = takip suresinde giris kosulu olustu mu | kazanc = karli islem orani | dd = islem sirasindaki en derin dusus (medyan)',
         '"acik" = veri bitti, islem hala acik (bugunku fiyatla sayildi).']
    gruplar = [('RASTGELE HAFTA', df[df.rastgele]), ('LRC100 kesisme' if TESPIT == '1w' else 'G LRC300 kesisme', df[~df.rastgele & (df.ln == (100 if TESPIT == '1w' else 300))]),
               ('LRC150 kesisme', df[~df.rastgele & (df.ln == 150)]),
               ('kesisme, 2024 sonrasi', df[~df.rastgele & (df.ln == (100 if TESPIT == '1w' else 300)) & (df.zaman >= '2024-01-01')]),
               ('RASTGELE, 2024 sonrasi', df[df.rastgele & (df.zaman >= '2024-01-01')])]
    for gk in ('G1', 'G2', 'G3'):
        S.append('')
        S.append(f'===== GIRIS {gk} =====')
        for ad, x0 in gruplar:
            x = x0[x0.giris == gk]
            if not len(x):
                continue
            y = x[x.girdi == 1]
            S.append(f'  {ad}: olay {len(x)} ({x.sym.nunique()} coin), girdi %{x.girdi.mean()*100:.0f}'
                     + (f', bekleme medyan {y.bekleme.median():.0f} gun, giris fiyati kesismeye gore medyan %{y.giris_fiyat_oran.median():+.0f}' if len(y) else ''))
            if len(y) < 5:
                continue
            for ck in ('C1', 'C2', 'C3', 'C2s'):
                r = y[f'{ck}_ret']
                sb = y[f'{ck}_seb'].value_counts(normalize=True) * 100
                S.append(f'     {ck}: kazanc %{(r > 0).mean()*100:.0f} | ort %{r.mean():+.1f} med %{r.median():+.1f} | PF {pf(r):.2f} | '
                         f'sure med {y[f"{ck}_gun"].median():.0f} gun | dd med %{y[f"{ck}_dd"].median():.0f}, en kotu %{y[f"{ck}_dd"].min():.0f} | '
                         + ', '.join(f'{k} %{v:.0f}' for k, v in sb.items()))
    S.append('')
    import analiz_kesisme as a1
    k = df[~df.rastgele]
    S.append(f'Kesisme donemi: {k.zaman.min():%d.%m.%Y} - {k.zaman.max():%d.%m.%Y}, coin: {k.sym.nunique()} (kaldirilmis: {k[k.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    for _, r in df[(df.sym == 'DASHUSDT') & ~df.rastgele & (df.zaman >= '2026-01-01')].iterrows():
        S.append(f"DASH {r.zaman:%d.%m.%Y} {r.giris}: " + (f"giris {r.bekleme:.0f} gun sonra, kesismeye gore %{r.giris_fiyat_oran:+.0f}, C1 %{r.C1_ret:+.1f} ({r.C1_seb}), C2 %{r.C2_ret:+.1f} ({r.C2_seb})" if r.girdi else 'giris olmadi'))
    return '\n'.join(S)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {'1w': st.klines(host, s, '1w', 400), '1d': st.klines(host, s, '1d', 1600)}
    ev, t0 = [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            if not a1.gecerli(s, d.get('1w')):
                continue
            try:
                ev += analiz(s, d)
            except Exception as er:
                print('hata', s, er)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv(f'takip_analiz_{TESPIT}_{int(DUS*100)}.csv', index=False)
    txt = ozet(df)
    open(f'takip_ozet_{TESPIT}_{int(DUS*100)}.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
