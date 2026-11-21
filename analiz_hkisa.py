# TEK SEFERLIK: HAFTALIK LRC10 / 20 / 50 turuncu kesisme -> 26 / 52 hafta icinde en yuksek kapanis (kat), yolda en dusuk, getiri. Rastgele hafta tabani.
# Ek: "dipte" = kesisme kapanisi son 26 haftanin en dusuk kapanisinin en fazla %30 ustunde (PEPE / SHIB deseni).
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st


def olc(c, i):
    r = {}
    for w in (26, 52):
        if i + w < len(c):
            seg = c[i + 1:i + w + 1]
            r[f'mx{w}'] = seg.max() / c[i]
            r[f'mn{w}'] = seg.min() / c[i] - 1
            r[f'ret{w}'] = c[i + w] / c[i] - 1
        else:
            r[f'mx{w}'] = r[f'mn{w}'] = r[f'ret{w}'] = np.nan
    return r


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(st.THREADS) as ex:
        data = dict(ex.map(lambda s: (s, st.klines(host, s, '1w', 400)), syms))
    ev, tb = [], []
    rng = np.random.default_rng(7)
    for s, w in data.items():
        if w is None or len(w) < 40 or not a1.gecerli(s, w):
            continue
        h, l, c = w.high.values, w.low.values, w.close.values
        tm = pd.to_datetime(w.time.values, unit='ms')
        dip26 = pd.Series(c).rolling(26, min_periods=8).min().values
        for i in range(30, len(c) - 1, 3):
            tb.append(dict(sym=s, zaman=tm[i], dipte=c[i] <= dip26[i] * 1.3, **olc(c, i)))
        for ln in (10, 20, 50):
            if len(c) < ln + 3:
                continue
            hi, lo, up, dn = st.lrc(h, l, ln)
            for i in up:
                i = int(i)
                if i < max(ln, 26) or i >= len(c) - 1:
                    continue
                ev.append(dict(sym=s, ln=ln, zaman=tm[i], dipte=c[i] <= dip26[i] * 1.3, **olc(c, i)))
    E_, B = pd.DataFrame(ev), pd.DataFrame(tb)

    def sat(ad, x):
        a = x.dropna(subset=['mx26']); b = x.dropna(subset=['mx52'])
        if len(a) < 10:
            return f'  {ad:<34} n={len(a)} (cok az)'
        return (f'  {ad:<34} n26={len(a):>5} ({a.zaman.dt.to_period("W").nunique()} hafta) | 6 ay: 2x+ %{(a.mx26 >= 2).mean()*100:3.0f}, 5x+ %{(a.mx26 >= 5).mean()*100:3.0f}, '
                f'10x+ %{(a.mx26 >= 10).mean()*100:4.1f}, en yuksek medyan {a.mx26.median():.2f}x, yolda dip medyan %{a.mn26.median()*100:+.0f}, 6 ay sonra getiri medyan %{a.ret26.median()*100:+.0f} | '
                f'1 yil (n={len(b)}): 2x+ %{(b.mx52 >= 2).mean()*100:3.0f}, 5x+ %{(b.mx52 >= 5).mean()*100:3.0f}, 10x+ %{(b.mx52 >= 10).mean()*100:4.1f}')
    S = ['HAFTALIK KISA LRC (10/20/50) TURUNCU KESISME | kapanis fiyatlari | kaldirilmis coinler dahil | giris = kesisme haftasi kapanisi',
         '"dipte" = kesisme kapanisi son 26 haftanin en dusuk kapanisinin en fazla %30 ustunde (PEPE/SHIB deseni)', '']
    for donem, m1, m2 in (('TUM DONEM', E_.zaman == E_.zaman, B.zaman == B.zaman),
                          ('2023 ve oncesi', E_.zaman < '2024-01-01', B.zaman < '2024-01-01'),
                          ('2024 sonrasi', E_.zaman >= '2024-01-01', B.zaman >= '2024-01-01')):
        S.append(f'===== {donem} =====')
        S.append(sat('RASTGELE hafta', B[m2]))
        S.append(sat('RASTGELE hafta, dipte', B[m2 & B.dipte]))
        for ln in (10, 20, 50):
            x = E_[m1 & (E_.ln == ln)]
            S.append(sat(f'LRC{ln} kesisme', x))
            S.append(sat(f'LRC{ln} kesisme, dipte', x[x.dipte]))
        S.append('')
    print('\n=====OZET=====\n' + '\n'.join(S) + '\n=====SON=====')


if __name__ == '__main__':
    main()
