# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ: 4S TSI -0.8 altinda yesile donus (kesismesiz ve kesismeli) + ek filtreler
#   btc_uyum (BTC 4S TSI yesil + SAR ort ustu), btc_donus (BTC PSAR son 1 gunde yukari dondu),
#   ust_tsi (G TSI yesil), sar_ust (kapanis 4S SAR ort ustunde)
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st, analiz_filtre as af, analiz_dip as ad, analiz_piyasa as ap


def analiz(sym, d):
    ev = [e for e in ad.analiz(sym, {'4h': d['4h']}) if e['tf'] == '4h']
    if not ev:
        return []
    df, g = d['4h'], d.get('1d')
    f = af.filtreler(df)
    t = pd.to_datetime(df.time.values, unit='ms')
    pos = {z: i for i, z in enumerate(t)}
    gu = None
    if g is not None and len(g) > 30:
        gu = (g.close_time.values, *af.tsi_up(g.close.values))
    for e in ev:
        i = pos[e['zaman']]
        e['sar_ust'] = bool(f['ort'][i] == f['ort'][i] and df.close.values[i] > f['ort'][i])
        e['ust_tsi'] = False
        if gu is not None:
            p = np.searchsorted(gu[0], df.close_time.values[i], side='right') - 1
            e['ust_tsi'] = bool(p >= 0 and gu[2][p] and gu[1][p])
    return ev


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d')}
    _, bd = load('BTCUSDT')
    btc = ap.btc_baglam(bd['4h'], '4h')
    ev = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, d in ex.map(load, syms):
            if s == 'BTCUSDT' or not a1.gecerli(s, d.get('4h')) or d.get('4h') is None:
                continue
            try:
                ev += analiz(s, d)
            except Exception as er:
                print('hata', s, er)
    df = pd.DataFrame(ev).merge(btc, on='zaman', how='left')
    for c in ('btc_uyum', 'btc_donus', 'btc_birles'):
        df[c] = df[c].fillna(False).astype(bool)
    x = df[(df.tip == 'kesismesiz') & (df.tsimin < -0.8)]
    k = df[(df.tip == 'kesisme')]
    orta = x.zaman.quantile(0.5)
    u = ad.UF['4h']
    S = ['4S TSI -0.8 ALTINDA YESILE DONUS + FILTRELER | kaldirilmis coinler dahil | kural = stop -%10 / hedef +%20, 4 gun',
         'btc_uyum = BTC 4S TSI yesil + SAR ort ustu | btc_donus = BTC PSAR son 1 gunde yukari dondu | ust_tsi = G TSI yesil | sar_ust = kapanis 4S SAR ort ustu', '',
         ' -- kesismesiz, TSI < -0.8 yesile donus --']
    for ad_, m in [('hepsi', x.zaman == x.zaman), ('BTC uyumlu', x.btc_uyum), ('BTC uyumsuz', ~x.btc_uyum), ('BTC SAR donusu', x.btc_donus),
                   ('G TSI yesil', x.ust_tsi), ('G TSI kirmizi', ~x.ust_tsi), ('4S SAR ort ustu', x.sar_ust),
                   ('BTC uyumlu + G TSI yesil', x.btc_uyum & x.ust_tsi), ('BTC uyumlu + G TSI yesil + SAR ort ustu', x.btc_uyum & x.ust_tsi & x.sar_ust),
                   ('BTC SAR donusu + G TSI yesil', x.btc_donus & x.ust_tsi)]:
        S.append(ad.satir(ad_, x[m], orta, u))
    S.append(' -- kesismeli, TSI < -0.8 (renk farketmez) --')
    kk = k[k.tsimin < -0.8]
    for ad_, m in [('hepsi', kk.zaman == kk.zaman), ('BTC uyumlu', kk.btc_uyum), ('G TSI yesil', kk.ust_tsi)]:
        S.append(ad.satir(ad_, kk[m], orta, u))
    txt = '\n'.join(S)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
