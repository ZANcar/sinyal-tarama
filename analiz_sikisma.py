# -*- coding: utf-8 -*-
# TEK SEFERLIK: EVAA / CYBER deseni. Gunluk LRC300 turuncu kesisme -> 20-90 gun dar bant (en yuksek/en dusuk kapanis <= 1.5)
# -> kapanis bandin tepesini %5 asinca GIRIS. Karsilastirma: ayni sikisma+kirilim, kesisme OLMADAN (rastgele baslangic gunu).
import numpy as np, pandas as pd, zlib
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st

ORAN, KIR, MIN_G, MAX_G = 1.5, 1.05, 20, 90


def kirilim(c, i):
    for t in range(i + MIN_G, min(i + MAX_G, len(c) - 1) + 1):
        H, L = c[i:t].max(), c[i:t].min()
        if H / L > ORAN:
            return None                     # bant bozuldu (asagi ya da yukari), desen yok
        if c[t] > H * KIR:
            return t, H, L
    return None


def sonuc(h, l, c, t, L):
    g, n = c[t], len(c)
    r = dict()
    for w in (30, 60, 90):
        e = min(t + w, n - 1)
        r[f'mx{w}'] = h[t + 1:e + 1].max() / g if e > t else np.nan
    e = min(t + 90, n - 1)
    r['tam'] = t + 90 <= n - 1
    r['ret90'] = c[e] / g - 1
    stop = None
    for j in range(t + 1, e + 1):
        if l[j] <= L:
            stop = j; break
        if h[j] >= 2 * g:
            break
    r['stop_once'] = stop is not None              # 2x gelmeden bant dibine (stop) dondu mu
    r['stop_mes'] = L / g - 1
    return r


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(st.THREADS) as ex:
        data = dict(ex.map(lambda s: (s, st.klines(host, s, '1d', 1600)), syms))
    ev = []
    for s, d in data.items():
        if d is None or len(d) < 400:
            continue
        h, l, c = (d[x].values.astype(float) for x in ('high', 'low', 'close'))
        tm = pd.to_datetime(d.time.values, unit='ms')
        hi, lo, up, dn = st.lrc(h, l, 300)
        ups = sorted(int(i) for i in up if int(i) >= 300)
        for i in ups:
            k = kirilim(c, i)
            if k:
                t, H, L = k
                ev.append(dict(sym=s, tip='kesisme', zaman=tm[t], kes=tm[i], gun=t - i, bant=H / L, **sonuc(h, l, c, t, L)))
        rng = np.random.default_rng(zlib.crc32(s.encode()))
        kes = np.zeros(len(c), bool); kes[ups] = True
        yak = pd.Series(kes).rolling(60, min_periods=1).max().values.astype(bool)
        for i in rng.choice(np.arange(310, len(c) - MIN_G - 1), size=min(40, len(c) - 331), replace=False):
            if yak[i]:
                continue
            k = kirilim(c, int(i))
            if k:
                t, H, L = k
                ev.append(dict(sym=s, tip='rastgele', zaman=tm[t], kes=tm[i], gun=t - i, bant=H / L, **sonuc(h, l, c, t, L)))
    D = pd.DataFrame(ev)

    def sat(ad, x):
        x = x[x.tam]
        if len(x) < 5:
            return f'  {ad:<38} n={len(x)} (cok az)'
        return (f'  {ad:<38} n={len(x):>4} ({x.sym.nunique()} coin) | 90 gunde: 1.5x+ %{(x.mx90 >= 1.5).mean()*100:3.0f}, 2x+ %{(x.mx90 >= 2).mean()*100:3.0f}, '
                f'3x+ %{(x.mx90 >= 3).mean()*100:3.0f}, 5x+ %{(x.mx90 >= 5).mean()*100:4.1f} | en yuksek medyan {x.mx90.median():.2f}x | 90 gun sonra medyan %{x.ret90.median()*100:+.0f} | '
                f'2x gelmeden bant dibine donen %{x.stop_once.mean()*100:.0f} (stop medyan %{x.stop_mes.median()*100:.0f})')
    S = [f'EVAA/CYBER DESENI | gunluk LRC300 turuncu kesisme -> {MIN_G}-{MAX_G} gun dar bant (<= {ORAN}x) -> bant tepesinin %{(KIR-1)*100:.0f} ustunde kapanis = GIRIS',
         'karsilastirma: ayni sikisma+kirilim kesismesiz (son 60 gunde kesisme yok, rastgele baslangic gunu) | kaldirilmis coinler dahil', '']
    for ad, m in (('TUM', D.zaman == D.zaman), ('2024 oncesi', D.zaman < '2024-01-01'), ('2024 sonrasi', D.zaman >= '2024-01-01')):
        S.append(f'== {ad} ==')
        S.append(sat('KESISME + sikisma + kirilim', D[m & (D.tip == 'kesisme')]))
        S.append(sat('  sikisma 40+ gun', D[m & (D.tip == 'kesisme') & (D.gun >= 40)]))
        S.append(sat('  bant <= 1.3x (cok dar)', D[m & (D.tip == 'kesisme') & (D.bant <= 1.3)]))
        S.append(sat('rastgele (kesismesiz) sikisma + kirilim', D[m & (D.tip == 'rastgele')]))
        S.append(sat('  sikisma 40+ gun', D[m & (D.tip == 'rastgele') & (D.gun >= 40)]))
        S.append('')
    k = D[D.tip == 'kesisme'].sort_values('zaman')
    S.append(f'kesisme olaylari (n={len(k)}), en buyuk 15 hareket (90 gun en yuksek):')
    for r in k.sort_values('mx90', ascending=False).head(15).itertuples():
        S.append(f'   {r.sym[:-4]:<10} kesisme {r.kes:%d.%m.%Y}, {r.gun} gun bant ({r.bant:.2f}x), kirilim {r.zaman:%d.%m.%Y} -> 90 gunde {r.mx90:.1f}x')
    S.append('son 120 gundeki kesisme olaylari (devam eden dahil):')
    for r in k[k.zaman >= k.zaman.max() - pd.Timedelta(days=120)].itertuples():
        S.append(f'   {r.sym[:-4]:<10} kesisme {r.kes:%d.%m.%Y}, kirilim {r.zaman:%d.%m.%Y}, simdiye kadar en yuksek {r.mx90:.1f}x')
    for s in ('EVAAUSDT', 'CYBERUSDT', 'FOLKSUSDT'):
        x = k[k.sym == s]
        S.append(f'{s}: ' + ('; '.join(f'kesisme {r.kes:%d.%m.%Y}, {r.gun} gun, kirilim {r.zaman:%d.%m.%Y}, 90g max {r.mx90:.1f}x' for r in x.itertuples()) if len(x) else 'desen bulunamadi / veri yok'))
    print('\n=====OZET=====\n' + '\n'.join(S) + '\n=====SON=====')


if __name__ == '__main__':
    main()
