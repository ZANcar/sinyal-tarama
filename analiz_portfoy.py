# -*- coding: utf-8 -*-
# TEK SEFERLIK PORTFOY SIMULASYONU (taramayi ETKILEMEZ, emir GONDERMEZ)
# Kural: 4S LONG HEPSI UYUMLU, stop = giristeki SAR ortalamasi, hedef +%20, en fazla 4 gun (24 mum).
# Her pozisyon: kasanin %10'u teminat x 5 = kasanin %50'si buyukluk, cross marjin. En fazla N pozisyon ayni anda;
# doluyken gelen sinyal ATLANIR, ayni coinde acik pozisyon varken yeni sinyal ATLANIR.
# Kasa her 4S mumunda acik pozisyonlarin kapanis fiyatiyla degerlenir; "en kotu an" icin tum acik pozisyonlar
# ayni anda mumun en dusuk fiyatinda varsayilir (gercekte ayni anda olmaz, temkinli).
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_islem as ai

TEMINAT, KALDIRAC, BAKIM = 0.10, 5, 0.01   # bakim marji yaklasik %1 (Binance kademeye gore degisir)
UF = 24


def islemler(sym, d):
    out = []
    df, ust = d.get('4h'), d.get('1d')
    if df is None or len(df) < af.LN + 60:
        return out
    o, h, l, c, ct = df['open'].values, df['high'].values, df['low'].values, df['close'].values, df['close_time'].values
    n = len(c)
    f = af.filtreler(df)
    uf_ = (ust['close_time'].values, *af.tsi_up(ust['close'].values)) if ust is not None and len(ust) > 30 else None
    hi, lo, up, dn = st.lrc(h, l, af.LN)
    allc = np.sort(np.concatenate([up, dn]))
    for idx, i in enumerate(allc):
        i = int(i)
        if i < af.LN + st.SLOPE_K:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k_ev, yon = None, None
        for k in range(i, nxt):
            s = st.sinif(hi, lo, c, k)
            if s:
                k_ev, yon = k, s
                break
        if k_ev is None or k_ev - i > af.TAKIP['4h'] or yon != 'LONG':
            continue
        k = k_ev
        if k + UF > n - 1:
            continue
        tsi = f['tsi_ok'][k] and f['tsi'][k]
        tsu = False
        if uf_ is not None:
            p = np.searchsorted(uf_[0], ct[k], side='right') - 1
            tsu = bool(p >= 0 and uf_[2][p] and uf_[1][p])
        if not (tsi and tsu and f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k]):
            continue
        ret, bars = ai.simule(o, h, l, c, f['ort'], k, UF, stop='ort0', hedef=20)
        j = k + bars
        yol_c = c[k + 1:j + 1] / c[k] - 1
        yol_l = l[k + 1:j + 1] / c[k] - 1
        yol_c[-1] = ret / 100          # cikis mumunda gerceklesen getiri (komisyon dahil)
        out.append(dict(sym=sym, giris=int(ct[k]), zamanlar=ct[k + 1:j + 1].astype(np.int64), yc=yol_c, yl=np.minimum(yol_l, yol_c), ret=ret))
    return out


def portfoy(tr, N):
    tr = sorted(tr, key=lambda x: x['giris'])
    zaman = np.unique(np.concatenate([t['zamanlar'] for t in tr] + [np.array([t['giris'] for t in tr])]))
    E = 1.0
    acik, ti, atla, maxacik, dolu = [], 0, 0, 0, 0
    egri, en_kotu, min_oran = [], 1.0, float("inf")
    yapilan = []
    for t in zaman:
        # 1) bu mumda pozisyonlari degerle / kapat
        mtm, mtm_low, kapanan = 0.0, 0.0, []
        for p in acik:
            m = np.searchsorted(p['zamanlar'], t)
            if m < len(p['zamanlar']) and p['zamanlar'][m] == t:
                p['son'] = p['yc'][m]
                mtm_low += p['buyukluk'] * p['yl'][m]
                if m == len(p['zamanlar']) - 1:
                    kapanan.append(p)
            else:
                mtm_low += p['buyukluk'] * p.get('son', 0.0)
            mtm += p['buyukluk'] * p.get('son', 0.0)
        top_buy = sum(p['buyukluk'] for p in acik)
        if acik:
            en_kotu = min(en_kotu, E + mtm_low)
            if top_buy > 0:
                min_oran = min(min_oran, (E + mtm_low) / (BAKIM * top_buy))
        for p in kapanan:
            E += p['buyukluk'] * p['son']
            yapilan.append(p['ret'])
            acik.remove(p)
        mtm = sum(p['buyukluk'] * p.get('son', 0.0) for p in acik)
        egri.append(E + mtm)
        # 2) bu mumda kapanan sinyallerle giris
        while ti < len(tr) and tr[ti]['giris'] <= t:
            s = tr[ti]; ti += 1
            if len(acik) >= N or any(p['sym'] == s['sym'] for p in acik):
                atla += 1
                continue
            esas = E + sum(p['buyukluk'] * p.get('son', 0.0) for p in acik)
            acik.append(dict(sym=s['sym'], zamanlar=s['zamanlar'], yc=s['yc'], yl=s['yl'], ret=s['ret'],
                             buyukluk=esas * TEMINAT * KALDIRAC))
            maxacik = max(maxacik, len(acik))
        if len(acik) == N:
            dolu += 1
    egri = np.array(egri)
    dd = (1 - egri / np.maximum.accumulate(egri)).max()
    return dict(N=N, son=egri[-1], dd=dd, en_kotu=en_kotu, islem=len(yapilan), atla=atla, maxacik=maxacik, dolu=dolu,
                kazanan=np.mean(np.array(yapilan) > 0) if yapilan else 0, min_oran=min_oran,
                bas=pd.to_datetime(zaman[0], unit='ms'), bit=pd.to_datetime(zaman[-1], unit='ms'))


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d')}
    tr = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, d in ex.map(load, syms):
            try:
                tr += islemler(s, d)
            except Exception as er:
                print('hata', s, er)
    S = ['PORTFOY SIMULASYONU: 4S LONG HEPSI UYUMLU | stop giristeki SAR ort, hedef +%20, en fazla 4 gun',
         f'Her pozisyon kasanin %{TEMINAT*100:.0f} teminat x{KALDIRAC} (kasanin %{TEMINAT*KALDIRAC*100:.0f} buyukluk), cross. Komisyon dahil; funding/kayma dahil degil.',
         f'Toplam sinyal: {len(tr)}']
    for N in (8, 5, 3):
        r = portfoy(tr, N)
        baslik = '>>> ' if N == 8 else '    '
        S.append('')
        S.append(f'{baslik}EN FAZLA {N} POZISYON ({r["bas"]:%d.%m.%Y} - {r["bit"]:%d.%m.%Y})')
        S.append(f'    kasa: 1.00 -> {r["son"]:.2f} ({(r["son"]-1)*100:+.0f}%) | yapilan islem {r["islem"]}, atlanan sinyal {r["atla"]}, kazanan %{r["kazanan"]*100:.0f}')
        S.append(f'    en buyuk dusus (kapanis fiyatlariyla): %{r["dd"]*100:.1f}')
        S.append(f'    en kotu an (tum acik pozisyonlar ayni anda mumun dibinde): kasa {r["en_kotu"]:.2f}')
        S.append(f'    ayni anda en fazla acik: {r["maxacik"]} | {N} pozisyonun hepsinin dolu oldugu mum sayisi: {r["dolu"]}')
        S.append(f'    tasfiye mesafesi: en kotu anda kasa / bakim marji = {r["min_oran"]:.1f}x (1x altina inerse tasfiye)')
    txt = '\n'.join(S)
    open('portfoy_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
