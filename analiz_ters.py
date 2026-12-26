# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ, Telegram'a mesaj GONDERMEZ)
# analiz_mesafe.py kopyasi + Uludag kural 4: kesismeden ONCE ters yonde (asagi) hareket var mi?
#   dus30/dus60 = kesisme mumu kapanisi / onceki 30 (60) mumun en yuksegi - 1 (negatif = dusus)
# Soru (kullanici, 2Z / SAGA ornegi): LONG kosulu olusan kesismelerde, fiyatin LRC bandina MESAFESI sonucu degistiriyor mu?
#   mesafe = kapanis / max(mavi, kirmizi) - 1  (LONG kosulunda kapanis bandin ustunde oldugu icin hep >= 0)
# Ek: sinyal anindaki TSI degeri (ozellikle -0.8 alti, "dipten donus").
# Sonuc: LONG yonunde 4 gun (4S) / 10 gun (G) icinde %10 yukselis/dusus orani, sadece sure LONG getirisi,
#        kural 4 (stop giristeki SAR ort, hedef +20), ve S2 SHORT (stop +10 / hedef -20). Rastgele LONG tabani ile karsilastirma.
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_islem as ai
import analiz_short as ash

H = ash.H
KOM = ai.KOM


def tsi_deger(c):
    pc = np.diff(c, prepend=np.nan)
    pc[0] = 0.0
    num = af.ema(af.ema(pc, 9), 3)
    den = af.ema(af.ema(np.abs(pc), 9), 3)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(den > 0, num / den, 0.0)


def analiz(sym, d):
    ev, taban = [], []
    for tf in ('4h', '1d'):
        df, ust = d.get(tf), d.get(af.UST[tf])
        if df is None or len(df) < af.LN + 60:
            continue
        o, h, l, c = (df[x].values for x in ('open', 'high', 'low', 'close'))
        ct, tm = df['close_time'].values, df['time'].values
        n, uf = len(c), H[tf]
        f = af.filtreler(df)
        tv = tsi_deger(c)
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
            if k_ev is None or k_ev - i > af.TAKIP[tf] or yon != 'LONG':
                continue
            k = k_ev
            if k + uf > n - 1:
                continue
            a = bool(f['tsi_ok'][k] and f['tsi'][k])
            b = False
            if uf_ is not None:
                p = np.searchsorted(uf_[0], ct[k], side='right') - 1
                b = bool(p >= 0 and uf_[2][p] and uf_[1][p])
            sar = bool(f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k])
            bant = max(hi[k], lo[k])
            g = c[k]
            sh, sl = h[k + 1:k + uf + 1], l[k + 1:k + uf + 1]
            r = dict(sym=sym, tf=tf, zaman=pd.to_datetime(tm[k], unit='ms'),
                     mesafe=(g / bant - 1) * 100,
                     dus30=(c[i] / h[max(i - 30, 0):i].max() - 1) * 100, dus60=(c[i] / h[max(i - 60, 0):i].max() - 1) * 100, mum_ustte=bool(l[k] > bant), tsi=float(tv[k]),
                     eksik=3 - int(a) - int(b) - int(sar),
                     up10=bool(sh.max() >= g * 1.10), dn10=bool(sl.min() <= g * 0.90),
                     maxup=(sh.max() / g - 1) * 100, maxdn=(sl.min() / g - 1) * 100,
                     long_sure=(c[k + uf] / g - 1) * 100 - KOM)
            r['long_k4'], _ = ai.simule(o, h, l, c, f['ort'], k, uf, stop='ort0', hedef=20)
            r['short_s2'] = ash.sonuc(o, h, l, c, k, uf, None)['S2']
            ev.append(r)
        for bb in range(af.LN + 10, n - uf - 1, 6 if tf == '4h' else 1):
            taban.append((tf, (c[bb + uf] / c[bb] - 1) * 100 - KOM,
                          h[bb + 1:bb + uf + 1].max() >= c[bb] * 1.10, l[bb + 1:bb + uf + 1].min() <= c[bb] * 0.90))
    return ev, taban


def yz(v):
    return f'%{v*100:.0f}'


def satir(ad, x, orta):
    if len(x) < 5:
        return f'  {ad:<34} n={len(x)} (cok az)'
    a, b = x[x.zaman < orta], x[x.zaman >= orta]
    def pf(g):
        g = g.dropna().values
        k = -g[g < 0].sum()
        return g[g > 0].sum() / k if k > 0 else float('inf')
    return (f'  {ad:<34} n={len(x):>4} | %10 yuk {yz(x.up10.mean())}, %10 dus {yz(x.dn10.mean())} | '
            f'LONG sure ort %{x.long_sure.mean():+.2f} (med %{x.long_sure.median():+.2f}) | '
            f'LONG kural4 ort %{x.long_k4.mean():+.2f} PF {pf(x.long_k4):.2f} | SHORT S2 ort %{x.short_s2.mean():+.2f} | '
            f'donem1/2 LONG sure %{a.long_sure.mean():+.2f} / %{b.long_sure.mean():+.2f}')


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['tf', 'rl', 'u', 'd'])
    S = ['ULUDAG KURAL 4: KESISMEDEN ONCE TERS HAREKET (LONG icin onceki dusus) x HEPSI UYUMLU | kaldirilmis coinler dahil',
         'dus30/dus60 = kesisme kapanisinin onceki 30/60 mumun tepesine gore uzakligi. Sonuclar LONG yonunde FIYAT %, komisyon dahil.',
         'kural4 = stop giristeki SAR ort, hedef +20 (bizim LONG kurali). "donem1/2" = saglamlik.']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        x0 = df[df.tf == tf]
        if not len(x0):
            continue
        t = tb[tb.tf == tf]
        orta = x0.zaman.quantile(0.5)
        S.append('')
        S.append(f'===== {tfad[tf]} ({ash.HAD[tf]}) | RASTGELE LONG: sure ort %{t.rl.mean():+.2f}, %10 yuk {yz(t.u.mean())}, %10 dus {yz(t.d.mean())} | '
                 f'dus30 medyan %{x0.dus30.median():.1f}, dus60 medyan %{x0.dus60.median():.1f} =====')
        S.append(satir('TUM LONG kosullari', x0, orta))
        for kol in ('dus30', 'dus60'):
            S.append(f' -- {kol}: kesismeden once ne kadar dusmus --')
            for a_, b_, ad in ((-1e9, -30, '%30+ dusus'), (-30, -15, '%15-30 dusus'), (-15, -5, '%5-15 dusus'), (-5, 1e9, '%5ten az / yok')):
                m = (x0[kol] >= a_) & (x0[kol] < b_)
                S.append(satir(f'{ad}', x0[m], orta))
                S.append(satir(f'  + HEPSI UYUMLU', x0[m & (x0.eksik == 0)], orta))
                S.append(satir(f'  + uyumsuz', x0[m & (x0.eksik > 0)], orta))
        S.append(' -- hangisi agir basiyor (dus60 esik %15) --')
        d = x0.dus60 < -15
        for ad, m in (('dusus VAR + HEPSI UYUMLU', d & (x0.eksik == 0)), ('dusus YOK + HEPSI UYUMLU', ~d & (x0.eksik == 0)),
                      ('dusus VAR + uyumsuz', d & (x0.eksik > 0)), ('dusus YOK + uyumsuz', ~d & (x0.eksik > 0)),
                      ('dusus VAR + 1 eksik', d & (x0.eksik == 1)), ('dusus VAR + 2 eksik', d & (x0.eksik == 2))):
            S.append(satir(ad, x0[m], orta))
        S.append(' -- dusus VAR + HEPSI UYUMLU + bant mesafesi --')
        S.append(satir('mesafe < %15', x0[d & (x0.eksik == 0) & (x0.mesafe < 15)], orta))
        S.append(satir('mesafe >= %15', x0[d & (x0.eksik == 0) & (x0.mesafe >= 15)], orta))
    S.append('')
    import analiz_kesisme as a1
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()} (kaldirilmis: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    return '\n'.join(S)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d', '1w')}
    ev, tb, t0 = [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            if not a1.gecerli(s, d.get('4h')):
                continue
            try:
                e, t = analiz(s, d)
                ev += e; tb += t
            except Exception as er:
                print('hata', s, er)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('ters_analiz.csv', index=False)
    txt = ozet(df, tb)
    open('ters_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
