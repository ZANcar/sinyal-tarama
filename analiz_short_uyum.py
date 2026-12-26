# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ, Telegram'a mesaj GONDERMEZ)
# Soru (kullanici, QNT ornegi): SHORT kosulu olusan kesismelerde (bantlar fiyatin ustunde ve asagi yonlu),
# LONG etiketinin AYNASI olan filtreler sonucu degistiriyor mu?
#   SHORT uyum: 4S TSI kirmizi (LinReg(TSI) dusuyor) + ust TF TSI kirmizi + kapanis SAR ort ALTINDA
# Ek: fiyatin banda mesafesi = 1 - kapanis / min(mavi, kirmizi)  (SHORT kosulunda hep >= 0)
# Sonuc: SHORT S2 (stop +10 / hedef -20), SHORT K4 (stop giristeki SAR ort, ustundeyse / hedef -20), sadece sure,
#        %10 dusus / yukselis orani. Uyumsuz SHORT'ta LONG acmak = sadece sure SHORT sonucunun tersi.
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_short as ash

H = ash.H
KOM = ash.KOM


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
            if k_ev is None or k_ev - i > af.TAKIP[tf] or yon != 'SHORT':
                continue
            k = k_ev
            if k + uf > n - 1:
                continue
            a = bool(f['tsi_ok'][k] and not f['tsi'][k])          # kendi TSI kirmizi
            b = False
            if uf_ is not None:
                p = np.searchsorted(uf_[0], ct[k], side='right') - 1
                b = bool(p >= 0 and uf_[2][p] and not uf_[1][p])    # ust TSI kirmizi
            sar = bool(f['ort'][k] == f['ort'][k] and c[k] < f['ort'][k])
            g = c[k]
            r = dict(sym=sym, tf=tf, zaman=pd.to_datetime(tm[k], unit='ms'),
                     tsi=a, tsi_ust=b, sar=sar, eksik=3 - int(a) - int(b) - int(sar),
                     mesafe=(1 - g / min(hi[k], lo[k])) * 100)
            r.update(ash.sonuc(o, h, l, c, k, uf, None))
            stop = f['ort'][k] if (f['ort'][k] == f['ort'][k] and f['ort'][k] > g) else None
            res = None
            for j in range(k + 1, k + uf + 1):
                if stop is not None and h[j] >= stop:
                    res = (1 - max(stop, o[j]) / g) * 100 - KOM; break
                if l[j] <= g * 0.8:
                    res = 20 - KOM; break
            r['K4'] = res if res is not None else (1 - c[k + uf] / g) * 100 - KOM
            ev.append(r)
        for bb in range(af.LN + 10, n - uf - 1, 6 if tf == '4h' else 1):
            taban.append((tf, (1 - c[bb + uf] / c[bb]) * 100 - KOM))
    return ev, taban


def yz(v):
    return f'%{v*100:.0f}'


def pf(g):
    g = g.dropna().values
    k = -g[g < 0].sum()
    return g[g > 0].sum() / k if k > 0 else float('inf')


def satir(ad, x, orta):
    if len(x) < 5:
        return f'  {ad:<34} n={len(x)} (cok az)'
    a, b = x[x.zaman < orta], x[x.zaman >= orta]
    return (f'  {ad:<34} n={len(x):>4} | %10 dus {yz(x.dn10.mean())}, %10 yuk {yz(x.up10.mean())} | '
            f'SHORT sure %{x.S4.mean():+.2f} | S2 %{x.S2.mean():+.2f} PF {pf(x.S2):.2f} | K4 %{x.K4.mean():+.2f} PF {pf(x.K4):.2f} | '
            f'donem1/2 S2 %{a.S2.mean():+.2f} / %{b.S2.mean():+.2f}')


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['tf', 'rs'])
    S = ['SHORT KOSULU + LONG ETIKETININ AYNASI (4S TSI kirmizi, ust TSI kirmizi, fiyat SAR ort altinda) | kaldirilmis coinler dahil',
         'Sonuclar SHORT yonunde FIYAT %, komisyon %0.1 dahil. S2 = stop +10 / hedef -20. K4 = stop giristeki SAR ort / hedef -20.',
         '"SHORT sure" negatifse bu olaylarda LONG kazanirdi (ayni buyuklukte, komisyon haric).']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        x0 = df[df.tf == tf]
        if not len(x0):
            continue
        orta = x0.zaman.quantile(0.5)
        S.append('')
        S.append(f'===== {tfad[tf]} ({ash.HAD[tf]}) | RASTGELE SHORT sure ort %{tb[tb.tf == tf].rs.mean():+.2f} | mesafe medyan %{x0.mesafe.median():.1f} | bolme {orta:%d.%m.%Y} =====')
        for ad, m in [('TUM SHORT kosullari', x0.eksik >= 0),
                      ('HEPSI UYUMLU (3/3)', x0.eksik == 0), ('1 eksik', x0.eksik == 1),
                      ('2 eksik (QNT gibi)', x0.eksik == 2), ('3 eksik', x0.eksik == 3),
                      ('  kendi TSI yesil', ~x0.tsi), ('  ust TSI yesil', ~x0.tsi_ust), ('  fiyat SAR ort ustunde', ~x0.sar)]:
            S.append(satir(ad, x0[m], orta))
        S.append(' -- mesafe (fiyatin bandin altinda olma yuzdesi) --')
        for a_, b_ in [(0, 5), (5, 10), (10, 20), (20, 1e9)]:
            S.append(satir(f'mesafe %{a_}-{b_ if b_ < 1e9 else "+"}', x0[(x0.mesafe >= a_) & (x0.mesafe < b_)], orta))
        S.append(' -- uyum x mesafe --')
        for ad, m in (('HEPSI UYUMLU', x0.eksik == 0), ('uyumsuz (1+ eksik)', x0.eksik > 0), ('2+ eksik', x0.eksik >= 2)):
            S.append(satir(f'{ad}, mesafe < %10', x0[m & (x0.mesafe < 10)], orta))
            S.append(satir(f'{ad}, mesafe >= %10', x0[m & (x0.mesafe >= 10)], orta))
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
    df.to_csv('short_uyum_analiz.csv', index=False)
    txt = ozet(df, tb)
    open('short_uyum_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
