# -*- coding: utf-8 -*-
# OLAY VERI TABANI (analiz dali, taramayi ETKILEMEZ, emir GONDERMEZ)
# Binance'teki butun coinlerin (kaldirilmislar dahil) BUTUN gecmisi. 4S / G / H / A grafiklerde, birden fazla LRC uzunlugunda
# butun TURUNCU (yukari) ve YESIL (asagi) kesismeler + karsilastirma icin RASTGELE mumlar.
# Her olayda: kesisme anindaki ozellikler (sadece o ana kadar bilinen veri) ve zaman dilimine gore olceklenmis sonuclar.
import os, time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

TFS = {          # bar sayisi, LRC uzunluklari, ufuklar (mum), rastgele ornekleme adimi, ust zaman dilimi
    '4h': dict(bars=22000, lens=(300, 100, 50), H=(6, 24, 90), adim=30, ust='1d'),
    '1d': dict(bars=4000, lens=(300, 100, 50, 20), H=(10, 30, 90), adim=10, ust='1w'),
    '1w': dict(bars=700, lens=(100, 50, 20, 10), H=(4, 13, 52), adim=3, ust='1M'),
    '1M': dict(bars=200, lens=(20, 10), H=(3, 12, 36), adim=1, ust=None),
}


def tsi_deger(c):
    pc = np.diff(c, prepend=np.nan); pc[0] = 0.0
    num, den = af.ema(af.ema(pc, 9), 3), af.ema(af.ema(np.abs(pc), 9), 3)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(den > 0, num / den, 0.0)


def temel(df):
    """bir zaman dilimi icin vektor ozellikler"""
    h, l, c, qv = (df[x].values.astype(float) for x in ('high', 'low', 'close', 'qv'))
    f = af.filtreler(df)
    par = st.pine_sar(h, l, c, .02, .02, .2)
    mod = st.pine_sar(h, l, c, .01, .02, .2)
    fast = st.pine_sar(h, l, c, .01, .03, .2)
    tol = 1e-12 * np.abs(c)
    bir = np.isclose(par, mod, rtol=0, atol=tol) & np.isclose(par, fast, rtol=0, atol=tol)
    s = pd.Series
    tv = tsi_deger(c)
    yes = f['tsi'] & f['tsi_ok']
    don = yes & ~s(yes).shift(1).fillna(False).astype(bool).values
    return dict(
        c=c, h=h, l=l, ct=df.close_time.values, tm=df.time.values,
        tsi=tv, tsi_yesil=yes, tsi_don3=s(don).rolling(3, min_periods=1).max().fillna(0).astype(bool).values,
        tsi_min5=s(tv).rolling(5, min_periods=1).min().values,
        sar_ust=c > np.nan_to_num(f['ort'], nan=np.inf), ort=f['ort'],
        psar_ust=c > par, birles_alt=s(bir & (par < c)).rolling(3, min_periods=1).max().fillna(0).astype(bool).values,
        birles_ust=s(bir & (par > c)).rolling(3, min_periods=1).max().fillna(0).astype(bool).values,
        dus60=(c / s(h).rolling(60, min_periods=10).max() - 1).values,
        yuk60=(c / s(l).rolling(60, min_periods=10).min() - 1).values,
        ret10=(c / s(c).shift(10) - 1).values,
        hacim=(s(qv).rolling(5).mean() / s(qv).shift(5).rolling(60, min_periods=20).median()).values,
        sikisma=(s(c).rolling(20).max() / s(c).rolling(20).min()).values,
    )


def sonuclar(T, i, H):
    c, h, l = T['c'], T['h'], T['l']
    g, n = c[i], len(c)
    r = {}
    for k, w in enumerate(H, 1):
        if i + w < n:
            r[f'mx{k}'] = h[i + 1:i + w + 1].max() / g
            r[f'mn{k}'] = l[i + 1:i + w + 1].min() / g
            r[f'ret{k}'] = c[i + w] / g
        else:
            r[f'mx{k}'] = r[f'mn{k}'] = r[f'ret{k}'] = np.nan
    w = H[-1]
    if i + w < n:
        seg = h[i + 1:i + w + 1]
        r['t_max'] = int(np.argmax(seg)) + 1
        r['mn_once'] = l[i + 1:i + r['t_max'] + 1].min() / g     # tepeye kadar gorulen en dusuk
    else:
        r['t_max'] = r['mn_once'] = np.nan
    return r


def ust_deger(U, ct, ad):
    if U is None:
        return None
    p = np.searchsorted(U['ct'], ct, side='right') - 1
    return np.where(p >= 0, U[ad][np.clip(p, 0, None)], False)


def coin(sym, d, btc):
    out = []
    T = {tf: (temel(d[tf]) if d.get(tf) is not None and len(d[tf]) >= 60 else None) for tf in TFS}
    for tf, cfg in TFS.items():
        A = T[tf]
        if A is None:
            continue
        n = len(A['c'])
        U = T[cfg['ust']] if cfg['ust'] else None
        ust_tsi = ust_deger(U, A['ct'], 'tsi_yesil')
        B = btc.get(tf)
        if B is not None:
            p = np.searchsorted(B['ct'], A['ct'], side='right') - 1
            ok = p >= 0
            pp = np.clip(p, 0, None)
            b_uyum = np.where(ok, B['uyum'][pp], False)
            b_ret = np.where(ok, B['ret10'][pp], np.nan)
        else:
            b_uyum, b_ret = np.zeros(n, bool), np.full(n, np.nan)
        ozl = lambda i: dict(
            tsi=A['tsi'][i], tsi_yesil=bool(A['tsi_yesil'][i]), tsi_don3=bool(A['tsi_don3'][i]), tsi_min5=A['tsi_min5'][i],
            ust_tsi=(bool(ust_tsi[i]) if ust_tsi is not None else np.nan), sar_ust=bool(A['sar_ust'][i]),
            sar_mes=(A['c'][i] / A['ort'][i] - 1) if A['ort'][i] == A['ort'][i] else np.nan,
            psar_ust=bool(A['psar_ust'][i]), birles_alt=bool(A['birles_alt'][i]), birles_ust=bool(A['birles_ust'][i]),
            dus60=A['dus60'][i], yuk60=A['yuk60'][i], ret10=A['ret10'][i], hacim=A['hacim'][i], sikisma=A['sikisma'][i],
            yas=i, btc_uyum=bool(b_uyum[i]), btc_ret10=b_ret[i])
        tarih = lambda i: pd.Timestamp(int(A['tm'][i]), unit='ms')
        for ln in cfg['lens']:
            if n < ln + 10:
                continue
            hi, lo, up, dn = st.lrc(A['h'], A['l'], ln)
            mid = (hi + lo) / 2
            olaylar = sorted([(int(i), 'T') for i in up] + [(int(i), 'Y') for i in dn])
            onceki = -1
            for i, yon in olaylar:
                if i < ln + st.SLOPE_K:
                    onceki = i; continue
                bant = max(hi[i], lo[i]) if yon == 'T' else min(hi[i], lo[i])
                r = dict(sym=sym, tf=tf, ln=ln, yon=yon, zaman=tarih(i), fiyat=A['c'][i],
                         mesafe=A['c'][i] / bant - 1, bant_fark=abs(hi[i] - lo[i]) / A['c'][i],
                         egim=(mid[i] - mid[i - 5]) / mid[i] if i >= 5 else np.nan, onceki_kes=(i - onceki) if onceki >= 0 else np.nan,
                         kosul=next((k - i for k in range(i, min(i + 11, n)) if st.sinif(hi, lo, A['c'], k) == ('LONG' if yon == 'T' else 'SHORT')), -1),
                         **ozl(i), **sonuclar(A, i, cfg['H']))
                out.append(r)
                onceki = i
        for i in range(max(60, min(cfg['lens'])), n, cfg['adim']):
            out.append(dict(sym=sym, tf=tf, ln=0, yon='R', zaman=tarih(i), fiyat=A['c'][i], **ozl(i), **sonuclar(A, i, cfg['H'])))
    return out


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms), flush=True)
    def load(s):
        return s, {tf: st.klines(host, s, tf, cfg['bars']) for tf, cfg in TFS.items()}
    _, bd = load('BTCUSDT')
    btc = {}
    for tf in TFS:
        if bd.get(tf) is None:
            continue
        B = temel(bd[tf])
        btc[tf] = dict(ct=B['ct'], uyum=B['tsi_yesil'] & B['sar_ust'], ret10=B['ret10'])
    rows, t0 = [], time.time()
    with ThreadPoolExecutor(8) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            try:
                rows += coin(s, d, btc)
            except Exception as er:
                print('hata', s, er, flush=True)
            if k % 50 == 0:
                print(f'{k}/{len(syms)} coin, {len(rows)} satir, {time.time()-t0:.0f} sn', flush=True)
    D = pd.DataFrame(rows)
    for col in D.columns:
        if D[col].dtype == float:
            D[col] = D[col].astype('float32')
    D.to_csv('olaylar.csv.gz', index=False, compression='gzip', float_format='%.5g')
    print('=====OZET=====')
    print(f'satir {len(D):,} | coin {D.sym.nunique()} | donem {D.zaman.min():%d.%m.%Y} - {D.zaman.max():%d.%m.%Y}')
    print(D.groupby(['tf', 'ln', 'yon']).size().to_string())
    print('dosya MB', round(os.path.getsize('olaylar.csv.gz') / 1e6, 1))
    print('=====SON=====')


if __name__ == '__main__':
    main()
