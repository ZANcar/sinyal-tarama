# TEK SEFERLIK: 1A ve 3A grafikte LRC 10/20/50/100 turuncu kesismeleri | 100x+ coinler (kapanis) | 36 ay ileri | rastgele ay tabani | son aylarin coin listesi
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
from analiz_dev import uc_ay, dev

LENS = (10, 20, 50, 100)
ILERI = {'1A': 36, '3A': 12}


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(st.THREADS) as ex:
        data = dict(ex.map(lambda s: (s, st.klines(host, s, '1M', 120)), syms))
    T = lambda g, i: pd.to_datetime(g.time.values[i], unit='ms').strftime('%m.%Y')
    ev, tb, dv, hes = [], [], [], {}
    for s, df in data.items():
        if df is None or len(df) < 14:
            continue
        for tf, g in (('1A', df.reset_index(drop=True)), ('3A', uc_ay(df))):
            c, h, l = g.close.values, g.high.values, g.low.values
            n, F = len(c), ILERI[tf]
            if n < 8:
                continue
            kat, bi, bj = dev(c, c)
            for i in range(n - F):
                tb.append(dict(tf=tf, mx=c[i + 1:i + F + 1].max() / c[i]))
            for ln in LENS:
                if n < ln + 2:
                    if kat >= 100:
                        dv.append(dict(sym=s, tf=tf, ln=ln, kat=kat, dip=T(g, bi), tepe=T(g, bj), durum='hesaplanamaz (az veri)'))
                    continue
                hes[(tf, ln)] = hes.get((tf, ln), 0) + 1
                hi, lo, up, dn = st.lrc(h, l, ln)
                ups = sorted(int(i) for i in up if int(i) >= ln)
                for i in ups:
                    ileri = c[i + 1:i + F + 1]
                    ev.append(dict(sym=s, tf=tf, ln=ln, ay=pd.to_datetime(g.time.values[i], unit='ms').to_period('M'),
                                   tam=len(ileri) == F, mx=ileri.max() / c[i] if len(ileri) else np.nan, fiyat=c[i]))
                if kat >= 100:
                    if bi < ln:
                        durum = f'dipte hesaplanamaz (dip {bi + 1}. mumda, LRC{ln} icin {ln} mum gerek)'
                    else:
                        ks = [i for i in ups if bi - (6 if tf == '1A' else 2) <= i <= bj]
                        durum = ('KESISME VAR: ' + ', '.join(f"{T(g, i)} ({'dipten once' if i < bi else ('dip mumu' if i == bi else f'dipten {i - bi} mum sonra')}, tepeye {c[bj] / c[i]:.0f}x)" for i in ks)) if ks else 'kesisme YOK'
                    dv.append(dict(sym=s, tf=tf, ln=ln, kat=kat, dip=T(g, bi), tepe=T(g, bj), durum=durum))
    E_, B, V = pd.DataFrame(ev), pd.DataFrame(tb), pd.DataFrame(dv)
    S = ['AYLIK (1A) VE 3 AYLIK (3A) LRC 10/20/50/100 | kapanis fiyatlari | Binance 2017+ | ileri sure: 1A 36 ay, 3A 12 ceyrek (3 yil)', '']
    S.append('Hesaplanabilen coin sayisi: ' + ', '.join(f'{tf} LRC{ln}: {hes.get((tf, ln), 0)}' for tf in ('1A', '3A') for ln in LENS))
    S.append('')
    S.append('== 100x+ (kapanis) yapan coinler, her uzunlukta durum ==')
    for (sym, kat, dip, tepe), x in V.sort_values('kat', ascending=False).groupby(['sym', 'kat', 'dip', 'tepe'], sort=False):
        pass
    for sym in V.sort_values('kat', ascending=False).sym.unique():
        x = V[V.sym == sym]
        r = x.iloc[0]
        S.append(f"{sym[:-4]} {r.kat:.0f}x (dip {x[x.tf == '1A'].dip.iloc[0] if (x.tf == '1A').any() else r.dip} -> tepe {x[x.tf == '1A'].tepe.iloc[0] if (x.tf == '1A').any() else r.tepe})")
        for _, q in x.iterrows():
            S.append(f'     {q.tf} LRC{q.ln}: {q.durum}')
    S.append('')
    S.append('== TERS YON: turuncu kesismeden sonra 3 yil icinde en yuksek kapanis kac kat? (3 yili dolmus kesismeler) vs RASTGELE ay ==')
    for tf in ('1A', '3A'):
        b = B[B.tf == tf]
        S.append(f'  {tf} RASTGELE: n={len(b)} | 2x+ %{(b.mx >= 2).mean()*100:.0f}, 5x+ %{(b.mx >= 5).mean()*100:.0f}, 10x+ %{(b.mx >= 10).mean()*100:.0f}, 100x+ %{(b.mx >= 100).mean()*100:.1f} | medyan {b.mx.median():.2f}x')
        for ln in LENS:
            x = E_[(E_.tf == tf) & (E_.ln == ln) & E_.tam]
            if len(x) < 5:
                S.append(f'  {tf} LRC{ln}: 3 yili dolmus kesisme {len(x)} (cok az)'); continue
            S.append(f'  {tf} LRC{ln}: n={len(x)} | 2x+ %{(x.mx >= 2).mean()*100:.0f}, 5x+ %{(x.mx >= 5).mean()*100:.0f}, 10x+ %{(x.mx >= 10).mean()*100:.0f}, 100x+ %{(x.mx >= 100).mean()*100:.1f} | medyan {x.mx.median():.2f}x | yillar {", ".join(sorted(set(str(a.year) for a in x.ay)))}')
    S.append('')
    S.append('== SON AYLARDA 1A TURUNCU KESISME OLAN COINLER (fiyat = kesisme ayi kapanisi) ==')
    for ln in LENS:
        x = E_[(E_.tf == '1A') & (E_.ln == ln) & (E_.ay >= pd.Period('2026-05', 'M'))]
        for a, y in x.groupby('ay'):
            S.append(f'  LRC{ln} {a} ({len(y)}): ' + ', '.join(f"{r.sym[:-4]}" for r in y.sort_values('sym').itertuples()))
    x = E_[(E_.tf == '3A') & (E_.ay >= pd.Period('2025-07', 'M'))]
    for (ln, a), y in x.groupby(['ln', 'ay']):
        S.append(f'  3A LRC{ln} {a} ceyregi ({len(y)}): ' + ', '.join(r.sym[:-4] for r in y.sort_values('sym').itertuples()))
    print('\n=====OZET=====\n' + '\n'.join(S) + '\n=====SON=====')


if __name__ == '__main__':
    main()
