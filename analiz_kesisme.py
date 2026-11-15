# -*- coding: utf-8 -*-
# TEK SEFERLIK GECMIS ANALIZ (taramayi ETKILEMEZ, Telegram'a mesaj GONDERMEZ, hesaba baglanmaz)
# Soru: 4S LRC300 kesismesinden sonra, kosul (LONG/SHORT) saglanan kesismelerde
#       en fazla 4 gun (24 mum) icinde kural yonunde %10 hareket geliyor mu?
# Kesisme, kosul ve LRC hesabi sinyal_tarama.py'deki fonksiyonlarin AYNISI (import edilir).
import os, time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

TF = '4h'
LN = 300
BARS = 4000          # yaklasik 667 gun 4S veri (coin yeniyse ne varsa)
UFUK = 24            # 4 gun = 24 mum
ESIK = 0.10          # %10
TAKIP = st.TAKIP_BARS[TF]   # kosul kesismeden sonra en gec kac mumda saglanmali (taramadaki ile ayni: 30)


def coin_listesi(host):
    info = st.get_json(host, '/api/v3/exchangeInfo')
    spot = set()
    for x in info['symbols']:
        if x['status'] != 'TRADING' or x['quoteAsset'] != 'USDT' or not x.get('isSpotTradingAllowed'):
            continue
        b = x['baseAsset']
        if b in st.STABLE or b.endswith(('UP', 'DOWN', 'BULL', 'BEAR')):
            continue
        spot.add(x['symbol'])
    syms = sorted(spot)
    old_bases = {u[:-4] for u in st.UNIVERSE}
    def noncrypto(sym):
        b = sym[:-4]
        return b not in st.KEEP and (b in st.EXTRA_EXCL or (b.endswith('B') and len(b) >= 3 and b not in old_bases))
    syms = [s for s in syms if not noncrypto(s) and s.isascii()]
    if os.environ.get('DELIST'):
        ek = []
        for x in info['symbols']:
            if x['status'] != 'BREAK' or x['quoteAsset'] != 'USDT':
                continue
            b = x['baseAsset']
            if b in st.STABLE or b.endswith(('UP', 'DOWN', 'BULL', 'BEAR')) or not x['symbol'].isascii() or noncrypto(x['symbol']):
                continue
            ek.append(x['symbol'])
        KALDIRILAN.update(ek)
        syms = sorted(set(syms) | set(ek))
        print('kaldirilmis coin adayi:', len(ek))
    return syms


KALDIRILAN = set()
SINIR = 1733011200000   # 01.12.2024: bundan once son mumu olan kaldirilmis coinler alinmaz


def gecerli(sym, df):
    """kaldirilmis coin, test doneminden once kapanmissa alma"""
    if sym in KALDIRILAN and (df is None or len(df) == 0 or int(df['close_time'].iloc[-1]) < SINIR):
        return False
    return True


def ilk_hit(h, l, ref, bas, yon):
    """bas+1 .. bas+UFUK arasinda ref'e gore %10 hareketin ilk geldigi mum (bas'tan kac mum sonra), yoksa None.
    Ayrica hit'e kadar (yoksa ufuk sonuna kadar) ters yondeki en buyuk hareket (%)."""
    ters = 0.0
    for j in range(bas + 1, bas + UFUK + 1):
        if yon == 'LONG':
            ters = min(ters, l[j] / ref - 1)
            if h[j] >= ref * (1 + ESIK):
                return j - bas, ters * 100
        else:
            ters = max(ters, h[j] / ref - 1)
            if l[j] <= ref * (1 - ESIK):
                return j - bas, ters * 100
    return None, ters * 100


def analiz(sym, df):
    ev, taban = [], []
    if df is None or len(df) < LN + 60:
        return ev, taban
    h, l, c, t = df['high'].values, df['low'].values, df['close'].values, df['time'].values
    n = len(c)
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
        if k_ev is None or k_ev - i > TAKIP:
            ev.append(dict(sym=sym, zaman=pd.to_datetime(t[i], unit='ms'), yon='KOSULSUZ'))
            continue
        if i + UFUK > n - 1:
            continue  # henuz 4 gun gecmedi
        hit_k, ters_k = ilk_hit(h, l, c[i], i, yon)
        r = dict(sym=sym, zaman=pd.to_datetime(t[i], unit='ms'), yon=yon,
                 kosul_mum=k_ev - i,
                 kosulda_hareket=(c[k_ev] / c[i] - 1) * 100 * (1 if yon == 'LONG' else -1),
                 hit_kesisme=hit_k, ters_kesisme=ters_k)
        if k_ev + UFUK <= n - 1:
            hit_s, ters_s = ilk_hit(h, l, c[k_ev], k_ev, yon)
            r.update(hit_sinyal=hit_s, ters_sinyal=ters_s)
        else:
            r.update(hit_sinyal=np.nan, ters_sinyal=np.nan)
        ev.append(r)
    # taban: rastgele mumdan sonra 24 mum icinde %10 yukari / asagi hareket olasiligi (karsilastirma icin)
    for b in range(LN, n - UFUK - 1, 6):
        hu, _ = ilk_hit(h, l, c[b], b, 'LONG')
        hd, _ = ilk_hit(h, l, c[b], b, 'SHORT')
        taban.append((hu is not None, hd is not None))
    return ev, taban


def yuzde(x):
    return f'%{x * 100:.0f}'


def ozet(df, taban):
    sat = []
    kosulsuz = (df['yon'] == 'KOSULSUZ').sum()
    d = df[df['yon'] != 'KOSULSUZ'].copy()
    tb = np.array(taban)
    sat.append(f'KESISME ANALIZI (4S, LRC300, esik %{ESIK*100:.0f}, ufuk {UFUK} mum = 4 gun)')
    sat.append(f'Toplam kesisme: {len(df)} | kosul saglanan (sonucu belli): {len(d)} | kosul hic saglanmayan: {kosulsuz}')
    sat.append(f'TABAN (rastgele bir mumdan sonra 4 gun icinde %10): yukari {yuzde(tb[:,0].mean())}, asagi {yuzde(tb[:,1].mean())}')
    for yon in ('LONG', 'SHORT'):
        x = d[d['yon'] == yon]
        if not len(x):
            continue
        sat.append('')
        sat.append(f'===== {yon} ({len(x)} kesisme) =====')
        hk = x['hit_kesisme'].notna()
        sat.append(f'KESISMEDEN itibaren 4 gun icinde %10: {hk.sum()} / {len(x)} = {yuzde(hk.mean())}  (taban {yuzde(tb[:,0 if yon=="LONG" else 1].mean())})')
        if hk.any():
            hm = x.loc[hk, 'hit_kesisme']
            sat.append(f'  kacinci mumda: medyan {hm.median():.0f} mum | 1-6 mum (1. gun): {yuzde((hm<=6).mean())} | 7-12: {yuzde(((hm>6)&(hm<=12)).mean())} | 13-18: {yuzde(((hm>12)&(hm<=18)).mean())} | 19-24: {yuzde((hm>18).mean())}')
            once = (x.loc[hk, 'hit_kesisme'] <= x.loc[hk, 'kosul_mum']).mean()
            sat.append(f'  %10 hareket kosul (sinyal) gelmeden ONCE tamamlanmis: {yuzde(once)}')
        sat.append(f'  kosul kesismeden kac mum sonra: medyan {x["kosul_mum"].median():.0f} | kosul aninda kural yonunde hareket: medyan %{x["kosulda_hareket"].median():.1f}')
        sat.append(f'  ters hareket (kesismeden, %10 gelmeden once): medyan %{x["ters_kesisme"].abs().median():.1f} | %5 ustu: {yuzde((x["ters_kesisme"].abs()>5).mean())} | %10 ustu: {yuzde((x["ters_kesisme"].abs()>10).mean())}')
        y = x[x['hit_sinyal'].notna() | x['ters_sinyal'].notna()]
        hs = y['hit_sinyal'].notna()
        sat.append(f'SINYAL ANINDAN (kosul saglandiktan) 4 gun icinde %10: {hs.sum()} / {len(y)} = {yuzde(hs.mean())}')
        if hs.any():
            sat.append(f'  kacinci mumda: medyan {y.loc[hs,"hit_sinyal"].median():.0f} mum')
        sat.append(f'  ters hareket (sinyalden, %10 gelmeden once): medyan %{y["ters_sinyal"].abs().median():.1f} | %5 ustu: {yuzde((y["ters_sinyal"].abs()>5).mean())} | %10 ustu: {yuzde((y["ters_sinyal"].abs()>10).mean())}')
    sat.append('')
    sat.append(f'Donem: {d["zaman"].min():%d.%m.%Y} - {d["zaman"].max():%d.%m.%Y}, coin sayisi: {d["sym"].nunique()}')
    return '\n'.join(sat)


def main():
    host = st.pick_host()
    print('Adres:', host)
    syms = coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, st.klines(host, s, TF, BARS)
    ev, taban, t0 = [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, df) in enumerate(ex.map(load, syms), 1):
            e, tb = analiz(s, df)
            ev += e
            taban += tb
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('kesisme_analiz.csv', index=False)
    txt = ozet(df, taban)
    open('kesisme_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
