# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ, Telegram'a mesaj GONDERMEZ)
# Soru (kullanici, YFI ornegi): HAFTALIK (1H) LRC150 / LRC100 sinyalleri (taramadaki ile ayni tanim) guvenilir mi?
# Olay: kesisme + 4 hafta icinde LONG/SHORT kosulu (st.sinif), giris kosul haftasinin kapanisi.
# Filtreler (LONG etiketinin haftalik karsiligi): H TSI yesil, AY TSI yesil, kapanis haftalik SAR ort ustunde.
# Ek: bant mesafesi, kesismeden onceki 26 haftalik dusus.
# Sonuc: 4 ve 8 hafta icinde %20 yukselis/dusus, sadece sure getirisi, kural (stop haftalik SAR ort / hedef +%30, en fazla 8 hafta).
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

LENS = (150, 100)
TAKIP = st.TAKIP_BARS['1w']
UF = (4, 8)
KOM = 0.1


def kural(o, h, l, c, ort, k, uf, yon):
    g = c[k]
    sg = 1 if yon == 'LONG' else -1
    stop = ort[k] if ort[k] == ort[k] and (ort[k] - g) * sg < 0 else None
    hedef = g * (1 + 0.30 * sg)
    for j in range(k + 1, k + uf + 1):
        if stop is not None and ((l[j] <= stop) if sg > 0 else (h[j] >= stop)):
            px = min(stop, o[j]) if sg > 0 else max(stop, o[j])
            return (px / g - 1) * 100 * sg - KOM
        if (h[j] >= hedef) if sg > 0 else (l[j] <= hedef):
            return 30 - KOM
    return (c[k + uf] / g - 1) * 100 * sg - KOM


def analiz(sym, d):
    ev, taban = [], []
    df, ay = d.get('1w'), d.get('1M')
    if df is None or len(df) < min(LENS) + 30:
        return ev, taban
    o, h, l, c = (df[x].values for x in ('open', 'high', 'low', 'close'))
    ct, tm = df['close_time'].values, df['time'].values
    n = len(c)
    f = af.filtreler(df)
    uy = (ay['close_time'].values, *af.tsi_up(ay['close'].values)) if ay is not None and len(ay) > 20 else None
    for ln in LENS:
        if n < ln + 30:
            continue
        hi, lo, up, dn = st.lrc(h, l, ln)
        allc = np.sort(np.concatenate([up, dn]))
        for idx, i in enumerate(allc):
            i = int(i)
            if i < ln + st.SLOPE_K:
                continue
            nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
            k_ev, yon = None, None
            for k in range(i, nxt):
                s = st.sinif(hi, lo, c, k)
                if s:
                    k_ev, yon = k, s
                    break
            if k_ev is None or k_ev - i > TAKIP:
                continue
            k = k_ev
            sg = 1 if yon == 'LONG' else -1
            a = bool(f['tsi_ok'][k] and (f['tsi'][k] if sg > 0 else not f['tsi'][k]))
            b = False
            if uy is not None:
                p = np.searchsorted(uy[0], ct[k], side='right') - 1
                b = bool(p >= 0 and uy[2][p] and (uy[1][p] if sg > 0 else not uy[1][p]))
            sar = bool(f['ort'][k] == f['ort'][k] and (c[k] - f['ort'][k]) * sg > 0)
            bant = max(hi[k], lo[k]) if sg > 0 else min(hi[k], lo[k])
            r = dict(sym=sym, ln=ln, yon=yon, zaman=pd.to_datetime(tm[k], unit='ms'), gecikme=k - i,
                     eksik=3 - int(a) - int(b) - int(sar), mesafe=(c[k] / bant - 1) * 100 * sg,
                     fark=abs(hi[i] - lo[i]) / c[i] * 100,
                     dus26=(c[i] / h[max(i - 26, 0):i].max() - 1) * 100)
            for uf in UF:
                if k + uf > n - 1:
                    r[f'ret{uf}'] = r[f'y20_{uf}'] = r[f'd20_{uf}'] = r[f'k{uf}'] = np.nan
                    continue
                g = c[k]
                r[f'ret{uf}'] = (c[k + uf] / g - 1) * 100 * sg - KOM
                r[f'y20_{uf}'] = float((h[k + 1:k + uf + 1].max() >= g * 1.2) if sg > 0 else (l[k + 1:k + uf + 1].min() <= g * 0.8))
                r[f'd20_{uf}'] = float((l[k + 1:k + uf + 1].min() <= g * 0.8) if sg > 0 else (h[k + 1:k + uf + 1].max() >= g * 1.2))
                r[f'k{uf}'] = kural(o, h, l, c, f['ort'], k, uf, yon)
            ev.append(r)
    for bb in range(min(LENS) + 10, n - max(UF) - 1):
        taban.append(((c[bb + 4] / c[bb] - 1) * 100, (c[bb + 8] / c[bb] - 1) * 100,
                      float(h[bb + 1:bb + 5].max() >= c[bb] * 1.2), float(l[bb + 1:bb + 5].min() <= c[bb] * 0.8)))
    return ev, taban


def pf(g):
    g = g.dropna().values
    k = -g[g < 0].sum()
    return g[g > 0].sum() / k if k > 0 else float('inf')


def satir(ad, x, orta):
    x = x.dropna(subset=['ret4'])
    if len(x) < 5:
        return f'  {ad:<36} n={len(x)} (cok az)'
    a, b = x[x.zaman < orta], x[x.zaman >= orta]
    x8 = x.dropna(subset=['ret8'])
    return (f'  {ad:<36} n={len(x):>4} ({x.sym.nunique()} coin, {x.zaman.dt.to_period("W").nunique()} hafta) | '
            f'4h: %20 lehte {x.y20_4.mean()*100:.0f}%, %20 aleyhte {x.d20_4.mean()*100:.0f}%, sure ort %{x.ret4.mean():+.1f} med %{x.ret4.median():+.1f} | '
            f'8h: sure ort %{x8.ret8.mean():+.1f} med %{x8.ret8.median():+.1f}, kural ort %{x8.k8.mean():+.1f} PF {pf(x8.k8):.2f} | '
            f'donem1/2 4h sure %{a.ret4.mean():+.1f} / %{b.ret4.mean():+.1f}')


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['r4', 'r8', 'u', 'd'])
    S = ['HAFTALIK (1H) LRC150 / LRC100 SINYALLERI (taramadaki tanim) | kaldirilmis coinler dahil',
         'Sonuclar sinyal YONUNDE fiyat %, komisyon %0.1 dahil. "4h/8h" = 4 / 8 hafta. "%20 lehte" = sinyal yonunde %20 hareket gordu mu.',
         'kural = stop giristeki haftalik SAR ort, hedef %30, en fazla 8 hafta. Filtreler: H TSI, AY TSI, haftalik SAR ort (LONG etiketinin aynasi).',
         'UYARI: haftalik olaylar ayni haftalarda kumelenir (piyasa geneli), "hafta" sayisi bagimsiz gozlem sayisina daha yakindir.',
         f'RASTGELE HAFTA (LONG): 4h sure ort %{tb.r4.mean():+.1f} med %{tb.r4.median():+.1f}, 8h ort %{tb.r8.mean():+.1f} med %{tb.r8.median():+.1f}, '
         f'4h icinde %20 yukselis {tb.u.mean()*100:.0f}%, %20 dusus {tb.d.mean()*100:.0f}%']
    for yon in ('LONG', 'SHORT'):
        x0 = df[df.yon == yon]
        if not len(x0):
            continue
        orta = x0.zaman.quantile(0.5)
        S.append('')
        S.append(f'===== {yon} | bolme {orta:%d.%m.%Y} =====')
        S.append(satir('TUM (150 + 100)', x0, orta))
        S.append(satir('LRC150', x0[x0.ln == 150], orta))
        S.append(satir('LRC100', x0[x0.ln == 100], orta))
        S.append(' -- uyum (haftalik ayna filtreler) --')
        for ad, m in (('HEPSI UYUMLU', x0.eksik == 0), ('1 eksik', x0.eksik == 1), ('2 eksik', x0.eksik == 2), ('3 eksik', x0.eksik == 3)):
            S.append(satir(ad, x0[m], orta))
        S.append(' -- bant mesafesi --')
        for a_, b_ in ((0, 10), (10, 25), (25, 1e9)):
            S.append(satir(f'mesafe %{a_}-{b_ if b_ < 1e9 else "+"}', x0[(x0.mesafe >= a_) & (x0.mesafe < b_)], orta))
        S.append(' -- kesismeden onceki 26 haftalik dusus (Uludag kural 4) --')
        for a_, b_, ad in ((-1e9, -50, '%50+'), (-50, -25, '%25-50'), (-25, 1e9, '%25ten az')):
            S.append(satir(f'dusus {ad}', x0[(x0.dus26 >= a_) & (x0.dus26 < b_)], orta))
        S.append(' -- YFI benzeri: LRC100, uyumsuz, mesafe >= %25 --')
        S.append(satir('YFI benzeri', x0[(x0.ln == 100) & (x0.eksik > 0) & (x0.mesafe >= 25)], orta))
        S.append(satir('HEPSI UYUMLU + mesafe < %25', x0[(x0.eksik == 0) & (x0.mesafe < 25)], orta))
    S.append('')
    import analiz_kesisme as a1
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()} (kaldirilmis: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    return '\n'.join(S)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {'1w': st.klines(host, s, '1w', 400), '1M': st.klines(host, s, '1M', 120)}
    ev, tb, t0 = [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            if not a1.gecerli(s, d.get('1w')):
                continue
            try:
                e, t = analiz(s, d)
                ev += e; tb += t
            except Exception as er:
                print('hata', s, er)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('haftalik_analiz.csv', index=False)
    txt = ozet(df, tb)
    open('haftalik_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
