# -*- coding: utf-8 -*-
# TEK SEFERLIK GECMIS ANALIZ 3: YANA ATAN SAR (taramayi ETKILEMEZ, Telegram'a mesaj GONDERMEZ)
# Test 1: "Sara igne gelince %90 yana atar"  -> igne SAR'a ne kadar yaklasirsa sonraki 2 nokta igne ucunda duz kaliyor mu?
# Test 2: "Yana atan noktaya ilk gun temas ederse ani hareket olur; alttaysa dusus, ustteyse yukselis derinlesir;
#          temas etmezse yoluna devam eder."
# SAR'lar AK SAR/ZNCR ayarlariyla: PSAR 0.02/0.02/0.2, Linear 0.02/0.01/0.1, Slow 0.01/0.01/0.2,
# Moderate 0.01/0.02/0.2, Fast 0.01/0.03/0.2 (Lucid hesap yapisi farkli, bu teste dahil degil).
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

SARLAR = {'PSAR': (0.02, 0.02, 0.2), 'Linear': (0.02, 0.01, 0.1), 'Slow': (0.01, 0.01, 0.2),
          'Moderate': (0.01, 0.02, 0.2), 'Fast': (0.01, 0.03, 0.2)}
BARS = {'4h': 4000, '1d': 1000}
UFUK = {'4h': [6, 24], '1d': [4, 10]}
UFUK_AD = {'4h': ['1 gun', '4 gun'], '1d': ['4 gun', '10 gun']}
DILIM = [(0, 0.005, '<%0.5'), (0.005, 0.01, '%0.5-1'), (0.01, 0.02, '%1-2'), (0.02, 0.03, '%2-3'), (0.03, 9, '>%3')]
TOL = 1e-9


def sar_durum(high, low, close, start, inc, mx):
    """sinyal_tarama.pine_sar ile AYNI hesap; ek olarak her mum icin:
    alt[i]  = mumdan ONCE SAR fiyatin altinda miydi (yukselis)
    aday[i] = mum donmezse SAR'in alacagi deger (bir onceki mumun kapanisinda bilinir)
    don[i]  = bu mumda SAR dondu mu (noktaya temas)"""
    n = len(high)
    res = np.full(n, np.nan); aday = np.full(n, np.nan)
    alt = np.zeros(n, bool); don = np.zeros(n, bool)
    result = maxmin = acc = np.nan
    below = False
    for i in range(1, n):
        first = False
        if i == 1:
            if close[1] > close[0]:
                below, maxmin, result = True, high[1], low[0]
            else:
                below, maxmin, result = False, low[1], high[0]
            first = True
            acc = start
        onceki = below
        result = result + acc * (maxmin - result)
        if onceki:
            aday[i] = min(result, low[i - 1], low[i - 2]) if i > 1 else min(result, low[i - 1])
        else:
            aday[i] = max(result, high[i - 1], high[i - 2]) if i > 1 else max(result, high[i - 1])
        if below:
            if result > low[i]:
                first, below, result, maxmin, acc = True, False, max(high[i], maxmin), low[i], start
        else:
            if result < high[i]:
                first, below, result, maxmin, acc = True, True, min(low[i], maxmin), high[i], start
        if not first:
            if below:
                if high[i] > maxmin:
                    maxmin, acc = high[i], min(acc + inc, mx)
            else:
                if low[i] < maxmin:
                    maxmin, acc = low[i], min(acc + inc, mx)
        if below:
            result = min(result, low[i - 1])
            if i > 1:
                result = min(result, low[i - 2])
        else:
            result = max(result, high[i - 1])
            if i > 1:
                result = max(result, high[i - 2])
        res[i] = result
        alt[i] = onceki
        don[i] = (below != onceki) and i > 1
    return res, aday, alt, don


def esit(a, b):
    return abs(a - b) <= TOL * max(abs(a), abs(b), 1e-12)


def analiz(sym, d):
    t1, t2, taban = [], [], []
    for tf in ('4h', '1d'):
        df = d.get(tf)
        if df is None or len(df) < 150:
            continue
        h, l, c = df['high'].values, df['low'].values, df['close'].values
        n = len(c)
        for ad, (a, b, m) in SARLAR.items():
            res, aday, alt, don = sar_durum(h, l, c, a, b, m)
            # ---- TEST 1: igne SAR'a yaklasti, donmedi -> sonraki 2 nokta igne ucunda duz mu?
            for i in range(50, n - 2):
                if don[i]:
                    continue
                yuk = not don[i] and alt[i]          # bu mumda SAR altta kaldi
                if yuk:
                    uc = l[i]; mes = (l[i] - res[i]) / res[i]
                else:
                    uc = h[i]; mes = (res[i] - h[i]) / res[i]
                if mes < 0 or mes >= 0.03:
                    continue
                kir = don[i + 1] or don[i + 2]
                yana = (not kir) and esit(res[i + 1], uc) and esit(res[i + 2], res[i + 1])
                t1.append((tf, ad, 'alttan' if yuk else 'ustten', mes, kir, yana))
            # ---- TEST 2: yeni yana atma (bir mum once hesaplanir), o mumda temas (donus) var mi?
            for t in range(50, n - max(UFUK[tf]) - 1):
                if not esit(aday[t], res[t - 1]) or esit(res[t - 1], res[t - 2]):
                    continue
                taraf = 'alttan' if alt[t] else 'ustten'
                r = dict(tf=tf, sar=ad, taraf=taraf, temas=bool(don[t]), sym=sym)
                for uf, ua in zip(UFUK[tf], UFUK_AD[tf]):
                    g = c[t + uf] / c[t] - 1
                    r['g_' + ua] = g * 100
                t2.append(r)
        for uf, ua in zip(UFUK[tf], UFUK_AD[tf]):
            g = (c[uf::6] / c[:-uf:6][:len(c[uf::6])] - 1) * 100 if tf == '4h' else (c[uf:] / c[:-uf] - 1) * 100
            taban.append((tf, ua, np.median(np.abs(g)), np.mean(g >= 5), np.mean(g <= -5)))
    return t1, t2, taban


def yz(x):
    return f'%{x * 100:.0f}' if x == x else '-'


def ozet(t1, t2, tb):
    s = ['YANA ATAN SAR ANALIZI (5 SAR: PSAR, Linear, Slow, Moderate, Fast)']
    tfad = {'4h': '4S', '1d': 'G'}
    t1 = pd.DataFrame(t1, columns=['tf', 'sar', 'taraf', 'mes', 'kir', 'yana'])
    s.append('\n##### TEST 1: igne SAR\'a yaklasinca sonraki 2 nokta igne ucunda duz kaliyor mu? #####')
    s.append('(yana = 2 nokta igne ucunda duz | kirildi = sonraki 2 mumda SAR dondu)')
    for tf in ('4h', '1d'):
        for taraf in ('alttan', 'ustten'):
            x = t1[(t1.tf == tf) & (t1.taraf == taraf)]
            if not len(x):
                continue
            s.append(f'-- {tfad[tf]} {taraf} --')
            for lo, hi, ad in DILIM[:-1]:
                y = x[(x.mes >= lo) & (x.mes < hi)]
                if len(y):
                    s.append(f'  igne SAR\'a {ad} uzakta: yana {yz(y.yana.mean())} | kirildi {yz(y.kir.mean())} (n={len(y)})')
    t2 = pd.DataFrame(t2)
    tb = pd.DataFrame(tb, columns=['tf', 'ufuk', 'abs', 'up5', 'dn5'])
    s.append('\n##### TEST 2: yeni yana atan noktaya ILK mumda temas (SAR doner) vs temas yok #####')
    s.append('getiri isareti: + yukari, - asagi. Uludag beklentisi: alttan+temas -> dusus; alttan+temas yok -> yukselis devam;')
    s.append('                                             ustten+temas -> yukselis; ustten+temas yok -> dusus devam')
    for tf in ('4h', '1d'):
        for ua in UFUK_AD[tf]:
            b = tb[(tb.tf == tf) & (tb.ufuk == ua)]
            s.append(f'\n-- {tfad[tf]}, {ua} sonra | TABAN: medyan |hareket| %{b["abs"].median():.1f}, >=+%5 {yz(b.up5.mean())}, <=-%5 {yz(b.dn5.mean())} --')
            col = 'g_' + ua
            for taraf in ('alttan', 'ustten'):
                for tm in (True, False):
                    y = t2[(t2.tf == tf) & (t2.taraf == taraf) & (t2.temas == tm)]
                    if not len(y):
                        continue
                    g = y[col]
                    s.append(f'  {taraf:<6} temas {"VAR" if tm else "YOK"}: medyan %{g.median():+.1f} | medyan |hareket| %{g.abs().median():.1f} | '
                             f'>=+%5 {yz((g >= 5).mean())} | <=-%5 {yz((g <= -5).mean())} (n={len(y)})')
    s.append('\nNot: 5 SAR ayni anda yana atabildigi icin olaylar birbirinden bagimsiz degil; coinler de birlikte hareket eder.')
    return '\n'.join(s)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, BARS[tf]) for tf in ('4h', '1d')}
    T1, T2, TB, t0 = [], [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            try:
                a, b, c = analiz(s, d)
            except Exception as er:
                print('hata', s, er)
                continue
            T1 += a; T2 += b; TB += c
            if k % 50 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    pd.DataFrame(T2).to_csv('yana_analiz.csv', index=False)
    txt = ozet(T1, T2, TB)
    open('yana_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
