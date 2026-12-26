# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru (kullanici, 2Z / SAGA ornegi): LONG sinyalinin sonucunu PIYASA GENELI (BTC) degistiriyor mu?
# Olaylar: analiz_mesafe.analiz ile ayni (4S ve G LONG kosulu, uyum = 4S/G TSI, ust TSI, SAR ort).
# BTC baglami (sinyal mumuyla AYNI anda kapanan BTC mumu, ayni zaman dilimi):
#   btc_uyum   : BTC TSI yesil + BTC kapanis SAR ort ustunde
#   btc_donus  : BTC PSAR (0.02/0.02/0.2) son 6 mumda (4S) / 3 mumda (G) fiyatin ustunden altina gecti
#   btc_birles : BTC'de son 6 / 3 mumda SAR birlesme (PSAR=Moderate=Fast) ve birlesen SAR fiyatin altinda (15 Kasim durumu)
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_mesafe as am
import analiz_short as ash

GERI = {'4h': 6, '1d': 3}


def btc_baglam(df, tf):
    h, l, c = df.high.values, df.low.values, df.close.values
    f = af.filtreler(df)
    uy = f['tsi'] & f['tsi_ok'] & (f['ort'] == f['ort']) & (c > np.nan_to_num(f['ort'], nan=np.inf))
    par, mod, fast = st.pine_sar(h, l, c, .02, .02, .2), st.pine_sar(h, l, c, .01, .02, .2), st.pine_sar(h, l, c, .01, .03, .2)
    alt = par < c
    flip = np.zeros(len(c), bool)
    flip[1:] = alt[1:] & ~alt[:-1]
    tol = 1e-12 * np.abs(c)
    bir = np.isclose(par, mod, rtol=0, atol=tol) & np.isclose(par, fast, rtol=0, atol=tol) & alt
    g = GERI[tf]
    don = pd.Series(flip).rolling(g, min_periods=1).max().values.astype(bool)
    brl = pd.Series(bir).rolling(g, min_periods=1).max().values.astype(bool)
    return pd.DataFrame({'zaman': pd.to_datetime(df.time.values, unit='ms'), 'btc_uyum': uy, 'btc_donus': don, 'btc_birles': brl})


def satir(ad, x, orta):
    if len(x) < 5:
        return f'  {ad:<40} n={len(x)} (cok az)'
    a, b = x[x.zaman < orta], x[x.zaman >= orta]
    def pf(g):
        g = g.dropna().values
        k = -g[g < 0].sum()
        return g[g > 0].sum() / k if k > 0 else float('inf')
    return (f'  {ad:<40} n={len(x):>4} | %10 yuk %{x.up10.mean()*100:.0f}, %10 dus %{x.dn10.mean()*100:.0f} | '
            f'LONG sure ort %{x.long_sure.mean():+.2f} | LONG kural4 ort %{x.long_k4.mean():+.2f} PF {pf(x.long_k4):.2f} | '
            f'donem1/2 kural4 %{a.long_k4.mean():+.2f} / %{b.long_k4.mean():+.2f}')


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d', '1w')}
    ev = []
    _, bd = load('BTCUSDT')
    btc = {tf: btc_baglam(bd[tf], tf) for tf in ('4h', '1d')}
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, d in ex.map(load, syms):
            if not a1.gecerli(s, d.get('4h')):
                continue
            try:
                ev += am.analiz(s, d)[0]
            except Exception as er:
                print('hata', s, er)
    df = pd.DataFrame(ev)
    S = ['PIYASA GENELI (BTC) x LONG SINYALI | kaldirilmis coinler dahil | sonuclar LONG yonunde fiyat %, komisyon dahil',
         'btc_uyum = BTC TSI yesil + SAR ort ustu | btc_donus = BTC PSAR son 1 gunde (4S: 6 mum, G: 3 mum) asagidan yukari dondu',
         'btc_birles = son 1 gunde BTC SAR birlesmesi, fiyatin altinda (15 Kasim durumu). kural4 = stop SAR ort, hedef +20, 4S 4 gun / G 10 gun']
    for tf, tfad in (('4h', '4S'), ('1d', 'G')):
        x0 = df[(df.tf == tf) & (df.sym != 'BTCUSDT')].merge(btc[tf], on='zaman', how='left')
        x0[['btc_uyum', 'btc_donus', 'btc_birles']] = x0[['btc_uyum', 'btc_donus', 'btc_birles']].fillna(False).astype(bool)
        orta = x0.zaman.quantile(0.5)
        S.append('')
        S.append(f'===== {tfad} LONG, n={len(x0)} | BTC uyumlu %{x0.btc_uyum.mean()*100:.0f}, donus %{x0.btc_donus.mean()*100:.0f}, birlesme %{x0.btc_birles.mean()*100:.0f} =====')
        for ad, m in (('HEPSI UYUMLU', x0.eksik == 0), ('uyumsuz (1+ eksik)', x0.eksik > 0), ('2 eksik (2Z/SAGA gibi)', x0.eksik == 2)):
            S.append(f' -- {ad} --')
            S.append(satir('hepsi', x0[m], orta))
            S.append(satir('BTC uyumlu', x0[m & x0.btc_uyum], orta))
            S.append(satir('BTC uyumsuz', x0[m & ~x0.btc_uyum], orta))
            S.append(satir('BTC SAR donusu var', x0[m & x0.btc_donus], orta))
            S.append(satir('BTC SAR birlesmesi var', x0[m & x0.btc_birles], orta))
    txt = '\n'.join(S)
    open('piyasa_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
