# -*- coding: utf-8 -*-
# TEK SEFERLIK GECMIS ANALIZ 2 (taramayi ETKILEMEZ, Telegram'a mesaj GONDERMEZ)
# LRC300 kesismesi + LONG/SHORT kosulu saglanan her olayda ZNCR'deki filtrelerin durumu kaydedilir,
# sonra her filtrenin ve "hepsi uyumlu" durumunun %10 hareket olasiligini degistirip degistirmedigine bakilir.
# Ayarlar ZNCR/AK SAR'daki ile AYNI: PSAR 0.02/0.02/0.2, Linear 0.02/0.01/0.1, Lucid 0.02/0.02/0.2,
# Slow 0.01/0.01/0.2, Moderate 0.01/0.02/0.2, Fast 0.01/0.03/0.2, TSI 9/3 + LinReg 10, tek/yana 2 mum.
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

LN = 300
ESIK = 0.10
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
    with np.errstate(invalid='ignore'):
        for x in (luc, lin, out, slw, fst, mod):
            tek |= np.nan_to_num((kay(x) > kay(c)) & (h > kay(x)) & (x < c) & (kay(x, 2) < kay(c, 2))).astype(bool)
            yana |= np.nan_to_num((c > x) & np.isclose(x, kay(x), rtol=0, atol=tol)).astype(bool)
    tu, tok = tsi_up(c)
    return dict(ort=ort, bir=son_k(bir), tek=son_k(tek), yana=son_k(yana), tsi=tu, tsi_ok=tok)


def hit(h, l, ref, bas, yon, uf):
    for j in range(bas + 1, bas + uf + 1):
        if yon == 'LONG' and h[j] >= ref * (1 + ESIK):
            return True
        if yon == 'SHORT' and l[j] <= ref * (1 - ESIK):
            return True
    return False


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
            r['tek'] = bool(f['tek'][k])
            r['yana'] = bool(f['yana'][k])
            for uf, ad in zip(UFUK[tf], UFUK_AD[tf]):
                r['hit_' + ad] = hit(h, l, c[k], k, yon, uf) if k + uf <= n - 1 else None
            ev.append(r)
        for uf, ad in zip(UFUK[tf], UFUK_AD[tf]):
            for b in range(LN, n - uf - 1, 6 if tf == '4h' else 1):
                taban.append((tf, ad, hit(h, l, c[b], b, 'LONG', uf), hit(h, l, c[b], b, 'SHORT', uf)))
    return ev, taban


def yz(x):
    return f'%{x * 100:.0f}' if x == x else '-'


def satir(ad, x, col):
    y = x[x[col].notna()]
    if len(y) == 0:
        return f'  {ad:<34} -'
    return f'  {ad:<34} {yz(y[col].astype(bool).mean()):>4}  (n={len(y)})'


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['tf', 'ufuk', 'up', 'dn'])
    sat = [f'FILTRE ANALIZI (LRC300 + LONG/SHORT kosulu, esik %{ESIK*100:.0f}, olcum SINYAL anindan)']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        for ad in UFUK_AD[tf]:
            col = 'hit_' + ad
            for yon in ('LONG', 'SHORT'):
                x = df[(df.tf == tf) & (df.yon == yon) & df[col].notna()]
                if not len(x):
                    continue
                t = tb[(tb.tf == tf) & (tb.ufuk == ad)]
                tab = t['up' if yon == 'LONG' else 'dn'].mean()
                sat.append('')
                sat.append(f'===== {tfad[tf]} {yon}, {ad} icinde %10 =====')
                sat.append(f'  {"TABAN (rastgele mum)":<34} {yz(tab):>4}')
                sat.append(satir('Tum kesismeler', x, col))
                ust = 'G' if tf == '4h' else 'H'
                yonlu = [('tsi', f'TSI {tfad[tf]} uyumlu'), ('tsi_ust', f'TSI {ust} (ust) uyumlu'), ('sar_ort', 'Fiyat SAR ort. dogru tarafta')]
                for fc, fad in yonlu:
                    sat.append(satir(fad + ' EVET', x[x[fc] == True], col))
                    sat.append(satir(fad + ' HAYIR', x[x[fc] == False], col))
                for fc, fad in [('birlesme', 'SAR birlesme var'), ('tek', 'Tek SAR var'), ('yana', 'Yana atan SAR var')]:
                    if fc in ('tek', 'yana') and yon == 'SHORT':
                        continue
                    sat.append(satir(fad, x[x[fc] == True], col))
                hep = x[(x.tsi == True) & (x.tsi_ust == True) & (x.sar_ort == True)]
                sat.append(satir('HEPSI UYUMLU (TSI+ust TSI+SAR ort)', hep, col))
                if yon == 'LONG':
                    hep2 = hep[hep.birlesme | hep.tek | hep.yana]
                    sat.append(satir('  + birlesme/tek/yana en az biri', hep2, col))
                else:
                    hep2 = hep[hep.birlesme]
                    sat.append(satir('  + SAR birlesme', hep2, col))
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
