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


def portfoy(tr, N, kasa=1.0, sabit=None):
    tr = sorted(tr, key=lambda x: x['giris'])
    zaman = np.unique(np.concatenate([t['zamanlar'] for t in tr] + [np.array([t['giris'] for t in tr])]))
    E = kasa
    kayit = []
    acik, ti, atla, maxacik, dolu = [], 0, 0, 0, 0
    egri, en_kotu, min_oran = [], kasa, float("inf")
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
            kayit.append(dict(sym=p['sym'], giris=p['giris'], cikis=p['zamanlar'][-1], ret=p['ret'],
                              dip=float(np.min(p['yl'])) * 100, kz=p['buyukluk'] * p['son']))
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
            acik.append(dict(sym=s['sym'], giris=s['giris'], zamanlar=s['zamanlar'], yc=s['yc'], yl=s['yl'], ret=s['ret'],
                             buyukluk=(sabit * KALDIRAC) if sabit else esas * TEMINAT * KALDIRAC))
            maxacik = max(maxacik, len(acik))
        if len(acik) == N:
            dolu += 1
    egri = np.array(egri)
    dd = (1 - egri / np.maximum.accumulate(egri)).max()
    return dict(N=N, son=egri[-1], dd=dd, en_kotu=en_kotu, islem=len(yapilan), atla=atla, maxacik=maxacik, dolu=dolu,
                kazanan=np.mean(np.array(yapilan) > 0) if yapilan else 0, min_oran=min_oran, kayit=kayit,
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
         'Kasa 100$ SABIT teminat 10$ x5 = 50$ pozisyon (kazanc kasaya eklenir ama pozisyon buyutulmez), cross, en fazla 8 pozisyon.',
         'Komisyon dahil; funding/kayma dahil degil. Stop, mum icinde stop fiyatindan (bosluk varsa acilistan) dolmus sayilir.',
         f'Toplam sinyal: {len(tr)}']
    r = portfoy(tr, 8, kasa=100.0, sabit=10.0)
    k = pd.DataFrame(r['kayit'])
    S.append(f'Donem: {r["bas"]:%d.%m.%Y} - {r["bit"]:%d.%m.%Y}')
    S.append(f'Kasa: 100$ -> {r["son"]:.1f}$ ({r["son"]-100:+.1f}$) | islem {r["islem"]}, atlanan {r["atla"]}, kazanan %{r["kazanan"]*100:.0f}')
    S.append(f'En buyuk dusus (zirveden): %{r["dd"]*100:.1f} | en kotu an kasa: {r["en_kotu"]:.1f}$ | ayni anda en fazla acik: {r["maxacik"]}')
    S.append(f'Tasfiye mesafesi (en kotu an kasa / bakim marji): {r["min_oran"]:.0f}x')
    S.append(f'Islem basi: ort {k.kz.mean():+.2f}$, en iyi {k.kz.max():+.2f}$, en kotu {k.kz.min():+.2f}$ | en derin ara dusus (tek islem) %{k.dip.min():.1f}')
    k['ay'] = pd.to_datetime(k.giris, unit='ms').dt.strftime('%Y-%m')
    S.append('Aylara gore ($): ' + ', '.join(f'{a} {v:+.1f}' for a, v in k.groupby('ay').kz.sum().items()))
    # 10-11 Ekim 2025 cokusu
    c0, c1 = pd.Timestamp('2025-10-10 12:00').value // 10**6, pd.Timestamp('2025-10-12 00:00').value // 10**6
    ac = k[(k.giris <= c1) & (k.cikis >= c0)]
    S.append('')
    S.append('10-11 EKIM 2025 COKUSU sirasinda acik pozisyon: ' + (str(len(ac)) if len(ac) else 'YOK (o tarihte kurala uyan acik islem yoktu, cokus kurali test etmedi)'))
    for _, x in ac.iterrows():
        S.append(f'  {x.sym}: giris {pd.to_datetime(x.giris, unit="ms"):%d.%m %H:%M}, cikis {pd.to_datetime(x.cikis, unit="ms"):%d.%m %H:%M}, en dip %{x.dip:.1f}, sonuc %{x.ret:+.1f} ({x.kz:+.2f}$)')
    yak = [t for t in tr if pd.Timestamp('2025-09-25').value // 10**6 <= t['giris'] <= pd.Timestamp('2025-10-20').value // 10**6]
    S.append(f'25.09-20.10.2025 arasi kurala uyan sinyal sayisi: {len(yak)}' + (' -> ' + ', '.join(f"{t['sym']} {pd.to_datetime(t['giris'], unit='ms'):%d.%m}" for t in yak) if yak else ''))
    txt = '\n'.join(S)
    open('portfoy_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
