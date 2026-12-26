# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ). kullanici onayi 22.11.2026.
# SORU 3: S1'deki filtre (HEPSI UYUMLU + BTC uyumlu) gerekli mi? Ayni rastgele giris testi, filtresiz LONG sinyalleriyle:
#   S1      = 4S LONG + kapanis SAR ort ustu + 4S TSI yesil + G TSI yesil + BTC uyumlu   (mevcut)
#   S1_tsi  = 4S LONG + kapanis SAR ort ustu + 4S TSI yesil + G TSI yesil              (BTC yok)
#   S1_ham  = 4S LONG + kapanis SAR ort ustu                                             (filtre yok; SAR ort stop oldugu icin ustunde olmali)
#   Hepsi ayni cikis (stop 4S SAR ort, hedef +%20, 4 gun), RASTGELE (filtresiz) ve RASTGELE+F (S1 filtresi) havuzlariyla, ayni aydan.
# SORU 4: "Sabit 10$ en iyisi" 2018'den itibaren tutuyor mu? S1, S3b ve S1+S3b portfoyleri: sabit 5/10/15/20$ teminat ve risk modu (%2, %3).
import os
os.environ.setdefault('BAS', '2018-01-01')
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_piyasa as ap
import analiz_portfoy2 as p2
import analiz_rastgele as ar


def s1v(sym, d, btc4, tsi=True, btc=True):
    D, G = d['4h'], d['1d']
    if D is None or G is None or len(D) < af.LN + 60 or len(G) < 40:
        return []
    o, h, l, c, ct = (D[x].values for x in ('open', 'high', 'low', 'close', 'close_time'))
    n = len(c)
    f = af.filtreler(D)
    gu, gok = af.tsi_up(G.close.values)
    gct = G.close_time.values
    hi, lo, up, dn = st.lrc(h, l, af.LN)
    allc = np.sort(np.concatenate([up, dn]))
    out = []
    for idx, i in enumerate(allc):
        i = int(i)
        if i < af.LN + st.SLOPE_K:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = next((kk for kk in range(i, min(nxt, i + af.TAKIP['4h'] + 1)) if st.sinif(hi, lo, c, kk) == 'LONG'), None)
        if k is None or k >= n - 2:
            continue
        if not (f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k]):
            continue
        if tsi:
            p = np.searchsorted(gct, ct[k], side='right') - 1
            if not (f['tsi_ok'][k] and f['tsi'][k] and p >= 0 and gok[p] and gu[p]):
                continue
        if btc and not btc4.get(int(ct[k]), False):
            continue
        x = ar.cikis_s1(o, h, l, c, ct, k, f['ort'][k])
        if x:
            x.update(sis='S1', sym=sym)
            out.append(x)
    return out


def portfoy(ad, T, S):
    S.append(f'\n===== POZISYON BUYUKLUGU: {ad} | {len(T)} sinyal | 2018 sonrasi, 5x cross =====')
    for N in (6, 8):
        for mod, deg in [('sabit', 5.0), ('sabit', 10.0), ('sabit', 15.0), ('sabit', 20.0), ('risk', 2.0), ('risk', 3.0)]:
            eski = p2.TEM
            if mod == 'sabit':
                p2.TEM = deg
                r = p2.simule(T, N, ar.BAS)
            else:
                r = p2.simule(T, N, ar.BAS, mod='risk', risk=deg)
            p2.TEM = eski
            if r is None:
                continue
            lq = f"TASFIYE {r['liq'][0]:%d.%m.%Y}" if r['liq'] else 'tasfiye yok'
            et = f'sabit {deg:.0f}$' if mod == 'sabit' else f'risk %{deg:.0f}'
            S.append(f"  N={N} {et:<9}: 100$ -> {r['son']:7.1f}$ | islem {r['n']:3d} | en buyuk dusus %{r['maxdd']:3.0f} | {lq}")


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    def load(s):
        return s, {'4h': st.klines(host, s, '4h', af.BARS['4h']), '1d': st.klines(host, s, '1d', ar.BARS1D), '1w': st.klines(host, s, '1w', ar.BARS1W)}
    _, bd = load('BTCUSDT')
    b = ap.btc_baglam(bd['4h'], '4h')
    btc4 = dict(zip((bd['4h'].close_time.values).astype(np.int64), b.btc_uyum.values))
    V = {'S1': [], 'S1_tsi': [], 'S1_ham': []}
    T3b = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for i, (s, d) in enumerate(ex.map(load, syms), 1):
            if s == 'BTCUSDT' or not a1.gecerli(s, d.get('1d')):
                continue
            try:
                V['S1'] += s1v(s, d, btc4, True, True)
                V['S1_tsi'] += s1v(s, d, btc4, True, False)
                V['S1_ham'] += s1v(s, d, btc4, False, False)
                T3b += [x for x in p2.s3(s, d) if x['sis'] == 'S3b']
                ar.adaylar(s, d, btc4)
            except Exception as er:
                print('hata', s, er, flush=True)
            if i % 50 == 0:
                print(f'{i}/{len(syms)} coin', flush=True)
    S = ['S1 FILTRE TESTI + POZISYON BUYUKLUGU | ' + pd.Timestamp(ar.BAS, unit='ms').strftime('%d.%m.%Y') + f' sonrasi | rastgele tekrar {ar.SEED}',
         'S1 = 4S LONG + SAR ort ustu + 4S/G TSI yesil + BTC uyumlu | S1_tsi = BTC sarti yok | S1_ham = sadece 4S LONG + SAR ort ustu',
         'cikis hepsinde ayni: stop 4S SAR ort, hedef +%20, 4 gun | RASTGELE = filtresiz rastgele, RASTGELE+F = S1 filtresiyle rastgele (ayni ay)']
    for ad, T in V.items():
        ar.sistem(ad, T, [('RASTGELE+F', ar.H['S1_F']), ('RASTGELE', ar.H['S1_R'])], S)
    T1 = [x for x in V['S1'] if x['giris_t'] >= ar.BAS]
    T3 = [x for x in T3b if x['giris_t'] >= ar.BAS]
    portfoy('S1', T1, S)
    portfoy('S1_ham', [x for x in V['S1_ham'] if x['giris_t'] >= ar.BAS], S)
    portfoy('S3b', T3, S)
    portfoy('S1 + S3b', sorted(T1 + T3, key=lambda x: x['giris_t']), S)
    txt = '\n'.join(S)
    open('s1filtre_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
