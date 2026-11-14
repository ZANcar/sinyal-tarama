# -*- coding: utf-8 -*-
# TEK SEFERLIK GECMIS ANALIZ 2 (taramayi ETKILEMEZ, Telegram'a mesaj GONDERMEZ)
# LRC300 kesismesi + LONG/SHORT kosulu saglanan her olayda ZNCR'deki filtrelerin durumu kaydedilir,
# sonra her filtrenin ve "hepsi uyumlu" durumunun %10 hareket olasiligini degistirip degistirmedigine bakilir.
# Ayarlar ZNCR/AK SAR'daki ile AYNI: PSAR 0.02/0.02/0.2, Linear 0.02/0.01/0.1, Lucid 0.02/0.02/0.2,
# Slow 0.01/0.01/0.2, Moderate 0.01/0.02/0.2, Fast 0.01/0.03/0.2, TSI 9/3 + LinReg 10, tek/yana 2 mum.
import os, time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

LN = 300
ESIK = float(os.environ.get('ESIK', '0.10'))
BARS = {'4h': 4000, '1d': 1000, '1w': 400}
UST = {'4h': '1d', '1d': '1w'}
UFUK = {'4h': [24], '1d': [4, 10]}          # mum: 4S -> 4 gun, G -> 4 ve 10 gun
UFUK_AD = {'4h': ['4 gun'], '1d': ['4 gun', '10 gun']}
TAKIP = {'4h': st.TAKIP_BARS['4h'], '1d': st.TAKIP_BARS['1d']}
GERI = 2   # TEK SAR / YANA ATAN bar sayisi (ZNCR varsayilani)


def lucid_sar(h, l, ini=0.02, inc=0.02, mx=0.2):
    n = len(h)
    sar = np.full(n, np.nan)
    up_p = ep_p = sar_p = af_p = nt_p = None
    for i in range(n):
        up, nt, ep, s, af = True, False, h[i], l[i], ini
        if up_p is not None:
            ep = max(h[i], ep_p) if up_p else min(l[i], ep_p)
            if nt_p:
                af = ini
            else:
                af = min(mx, af_p + inc) if ep != ep_p else af_p
            s = sar_p + af * (ep - sar_p)
            if up_p:
                s = min(s, l[i - 1])
                if i >= 2:
                    s = min(s, l[i - 2])
                if s > l[i]:
                    up, nt, s, ep = False, True, max(h[i], ep_p), min(l[i], l[i - 1])
                else:
                    up, nt = True, False
            else:
                s = max(s, h[i - 1])
                if i >= 2:
                    s = max(s, h[i - 2])
                if s < h[i]:
                    up, nt, s, ep = True, True, min(l[i], ep_p), max(h[i], h[i - 1])
                else:
                    up, nt = False, False
        sar[i] = s
        up_p, ep_p, sar_p, af_p, nt_p = up, ep, s, af, nt
    return sar


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def tsi_up(c):
    pc = np.diff(c, prepend=np.nan)
    pc[0] = 0.0
    num = ema(ema(pc, 9), 3)
    den = ema(ema(np.abs(pc), 9), 3)
    with np.errstate(invalid='ignore', divide='ignore'):
        tsi = np.where(den > 0, num / den, 0.0)
    lr = st.linreg_end(tsi, 10)
    up = np.zeros(len(c), bool)
    up[1:] = lr[1:] > lr[:-1]
    ok = np.zeros(len(c), bool)
    ok[1:] = ~np.isnan(lr[1:]) & ~np.isnan(lr[:-1])
    return up, ok


def son_k(x, k=GERI):
    """x son k mumda (bu mum dahil) en az bir kez True mu (ta.barssince(x) < k)"""
    s = pd.Series(x.astype(float)).rolling(k, min_periods=1).max().values
    return s > 0


def filtreler(df):
    h, l, c = df['high'].values, df['low'].values, df['close'].values
    out = st.pine_sar(h, l, c, 0.02, 0.02, 0.2)
    lin = st.pine_sar(h, l, c, 0.02, 0.01, 0.1)
    luc = lucid_sar(h, l)
    slw = st.pine_sar(h, l, c, 0.01, 0.01, 0.2)
    mod = st.pine_sar(h, l, c, 0.01, 0.02, 0.2)
    fst = st.pine_sar(h, l, c, 0.01, 0.03, 0.2)
    ort = (lin + out + luc) / 3
    tol = 1e-12 * np.abs(c)
    with np.errstate(invalid='ignore'):
        bir = np.nan_to_num((np.isclose(out, mod, rtol=0, atol=tol) & np.isclose(out, fst, rtol=0, atol=tol)).astype(float)).astype(bool)
    def kay(a, k=1):
        r = np.full(len(a), np.nan); r[k:] = a[:-k]; return r
    tek = np.zeros(len(c), bool)
    yana = np.zeros(len(c), bool)
    tek_dn = np.zeros(len(c), bool)
    yana_dn = np.zeros(len(c), bool)
    with np.errstate(invalid='ignore'):
        for x in (luc, lin, out, slw, fst, mod):
            tek |= np.nan_to_num((kay(x) > kay(c)) & (h > kay(x)) & (x < c) & (kay(x, 2) < kay(c, 2))).astype(bool)
            yana |= np.nan_to_num((c > x) & np.isclose(x, kay(x), rtol=0, atol=tol)).astype(bool)
            # TERS YON (sadece test icin, indikatorde YOK): tek SAR ve yana atma, fiyatin USTUNDE
            tek_dn |= np.nan_to_num((kay(x) < kay(c)) & (l < kay(x)) & (x > c) & (kay(x, 2) > kay(c, 2))).astype(bool)
            yana_dn |= np.nan_to_num((c < x) & np.isclose(x, kay(x), rtol=0, atol=tol)).astype(bool)
    tu, tok = tsi_up(c)
    return dict(ort=ort, bir=son_k(bir), tek=son_k(tek), yana=son_k(yana), tek_dn=son_k(tek_dn), yana_dn=son_k(yana_dn), tsi=tu, tsi_ok=tok)


def hit(h, l, ref, bas, yon, uf, ters=False):
    """uf mum icinde %10; ters=True ise (hit, %10 gelmeden onceki en buyuk ters hareket %) dondurur"""
    t = 0.0
    for j in range(bas + 1, bas + uf + 1):
        if yon == 'LONG':
            t = min(t, l[j] / ref - 1)
            if h[j] >= ref * (1 + ESIK):
                return (True, -t * 100) if ters else True
        else:
            t = max(t, h[j] / ref - 1)
            if l[j] <= ref * (1 - ESIK):
                return (True, t * 100) if ters else True
    return (False, abs(t) * 100) if ters else False


def analiz(sym, d):
    ev, taban = [], []
    for tf in ('4h', '1d'):
        df, ust = d.get(tf), d.get(UST[tf])
        if df is None or len(df) < LN + 60:
            continue
        h, l, c, ct = df['high'].values, df['low'].values, df['close'].values, df['close_time'].values
        n = len(c)
        f = filtreler(df)
        uf_ = None
        if ust is not None and len(ust) > 30:
            uf_ = (ust['close_time'].values, *tsi_up(ust['close'].values))
        hi, lo, up, dn = st.lrc(h, l, LN)
        allc = np.sort(np.concatenate([up, dn]))
        for idx, i in enumerate(allc):
            i = int(i)
            if i < LN + st.SLOPE_K:
                continue
            nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
            k_ev, yon = None, None
            for k in range(i, nxt):
                s = st.sinif(hi, lo, c, k)
                if s:
                    k_ev, yon = k, s
                    break
            if k_ev is None or k_ev - i > TAKIP[tf]:
                continue
            k = k_ev
            L = yon == 'LONG'
            r = dict(sym=sym, tf=tf, yon=yon, zaman=pd.to_datetime(df['time'].values[i], unit='ms'))
            r['tsi'] = bool(f['tsi'][k] == L) if f['tsi_ok'][k] else None
            r['tsi_ust'] = None
            if uf_ is not None:
                p = np.searchsorted(uf_[0], ct[k], side='right') - 1   # son KAPANMIS ust mum
                if p >= 0 and uf_[2][p]:
                    r['tsi_ust'] = bool(uf_[1][p] == L)
            r['sar_ort'] = bool((c[k] > f['ort'][k]) == L) if not np.isnan(f['ort'][k]) else None
            r['birlesme'] = bool(f['bir'][k])
            r['tek'] = bool(f['tek'][k] if L else f['tek_dn'][k])
            r['yana'] = bool(f['yana'][k] if L else f['yana_dn'][k])
            for uf, ad in zip(UFUK[tf], UFUK_AD[tf]):
                if k + uf <= n - 1:
                    r['hit_' + ad], r['ters_' + ad] = hit(h, l, c[k], k, yon, uf, ters=True)
                else:
                    r['hit_' + ad], r['ters_' + ad] = None, None
            ev.append(r)
        for uf, ad in zip(UFUK[tf], UFUK_AD[tf]):
            for b in range(LN, n - uf - 1, 6 if tf == '4h' else 1):
                taban.append((tf, ad, hit(h, l, c[b], b, 'LONG', uf), hit(h, l, c[b], b, 'SHORT', uf)))
    return ev, taban


def yz(x):
    return f'%{x * 100:.0f}' if x == x else '-'


def grup(ad, x, col, tcol, orta):
    y = x[x[col].notna()]
    if len(y) == 0:
        return f'{ad}: -'
    hb = y[col].astype(bool)
    a, b = y[y.zaman < orta], y[y.zaman >= orta]
    ya = lambda z: yz(z[col].astype(bool).mean()) if len(z) else '-'
    return (f'{ad}: {yz(hb.mean())} (n={len(y)}, {y.zaman.dt.date.nunique()} farkli gun) | '
            f'1.yari {ya(a)} (n={len(a)}), 2.yari {ya(b)} (n={len(b)}) | '
            f'ters medyan %{y[tcol].median():.1f}, ters>%10: {yz((y[tcol] > 10).mean())}')


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['tf', 'ufuk', 'up', 'dn'])
    sat = [f'FILTRE ANALIZI 2 (esik %{ESIK*100:.0f}, olcum SINYAL anindan; her zaman diliminde donem ortadan ikiye bolundu)',
           f'ters = %{ESIK*100:.0f} gelmeden (gelmezse sure sonuna kadar) aleyhe en buyuk hareket']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        orta = df[df.tf == tf]['zaman'].quantile(0.5)
        sat.append(f'{tfad[tf]}: bolme tarihi {orta:%d.%m.%Y}')
        for ad in UFUK_AD[tf]:
            col, tcol = 'hit_' + ad, 'ters_' + ad
            for yon in ('LONG', 'SHORT'):
                x = df[(df.tf == tf) & (df.yon == yon) & df[col].notna()]
                if not len(x):
                    continue
                t = tb[(tb.tf == tf) & (tb.ufuk == ad)]
                sat.append('')
                sat.append(f'===== {tfad[tf]} {yon}, {ad} icinde %{ESIK*100:.0f} | TABAN {yz(t["up" if yon == "LONG" else "dn"].mean())} =====')
                sat.append(grup('Tum kesismeler', x, col, tcol, orta))
                hep = x[(x.tsi == True) & (x.tsi_ust == True) & (x.sar_ort == True)]
                sat.append(grup('HEPSI UYUMLU', hep, col, tcol, orta))
                sat.append(grup('HEPSI UYUMLU + birlesme/tek/yana', hep[hep.birlesme | hep.tek | hep.yana], col, tcol, orta))
                sat.append(grup('Uyumsuz (en az biri HAYIR)', x[(x.tsi == False) | (x.tsi_ust == False) | (x.sar_ort == False)], col, tcol, orta))
                if yon == 'SHORT':
                    sat.append(grup('Ters yon tek/yana var (SADECE TEST)', x[x.tek | x.yana], col, tcol, orta))
    sat.append('')
    sat.append(f'Donem: {df["zaman"].min():%d.%m.%Y} - {df["zaman"].max():%d.%m.%Y}, olay: {len(df)}, coin: {df["sym"].nunique()}')
    return '\n'.join(sat)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, BARS[tf]) for tf in ('4h', '1d', '1w')}
    ev, tb, t0 = [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            try:
                e, t = analiz(s, d)
            except Exception as er:
                print('hata', s, er)
                continue
            ev += e
            tb += t
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('filtre_analiz.csv', index=False)
    txt = ozet(df, tb)
    open('filtre_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
