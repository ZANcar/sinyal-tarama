# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ: dev yukselis (dipten tepeye 100x+, ayrica 20x+) yapan coinlerde, yukselisten ONCE / dipte
# 1A (aylik) ve 3A grafikte LRC10 / LRC20 turuncu kesisme olmus mu? + ters yon: butun turuncu kesismelerin kaci dev yukselise donustu?
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st


def uc_ay(df):
    d = df.copy(); t = pd.to_datetime(d.time, unit='ms')
    d['q'] = t.dt.year.astype(str) + 'Q' + ((t.dt.month - 1) // 3 + 1).astype(str)
    g = d.groupby('q', sort=True).agg(time=('time', 'first'), open=('open', 'first'), high=('high', 'max'), low=('low', 'min'),
                                     close=('close', 'last'), n=('time', 'count'))
    return g[g.n == 3].reset_index(drop=True)


def dev(h, l):
    """dipten sonraki tepeye en buyuk kat: (kat, dip index, tepe index)"""
    best, bi, bj = 0, 0, 0
    mn, mi = np.inf, 0
    for j in range(len(h)):
        if l[j] < mn:
            mn, mi = l[j], j
        if h[j] / mn > best:
            best, bi, bj = h[j] / mn, mi, j
    return best, bi, bj


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(st.THREADS) as ex:
        data = dict(ex.map(lambda s: (s, st.klines(host, s, '1M', 120)), syms))
    T = lambda df, i: pd.to_datetime(df.time.values[i], unit='ms').strftime('%m.%Y')
    S = ['DEV YUKSELIS ONCESI KESISME | KAPANIS fiyatlariyla (igneler haric) | Binance aylik verisi (2017+) | 1A ve 3A grafik, LRC10 / LRC20 turuncu kesisme', '']
    satirlar, katlar = [], []
    tum = []      # ters yon icin butun turuncu kesismeler
    for s, df in data.items():
        if df is None or len(df) < 14:
            continue
        for tfad, g in (('1A', df.reset_index(drop=True)), ('3A', uc_ay(df))):
            h, l, c = g.high.values, g.low.values, g.close.values
            if len(c) < 12:
                continue
            kat, bi, bj = dev(c, c)            # igneler sahte kat uretir: dip ve tepe KAPANIS fiyatindan
            if tfad == '1A':
                katlar.append((s, kat, T(g, bi), T(g, bj), len(c)))
            for ln in (10, 20):
                if len(c) < ln + 3:
                    continue
                hi, lo, up, dn = st.lrc(h, l, ln)
                for i in up:
                    i = int(i)
                    if i < ln:
                        continue
                    ileri = c[i + 1:i + 1 + (24 if tfad == '1A' else 8)]
                    tum.append(dict(sym=s, tf=tfad, ln=ln, zaman=T(g, i), kat=(ileri.max() / c[i]) if len(ileri) else np.nan,
                                    tam=len(ileri) == (24 if tfad == '1A' else 8)))
                if kat >= 20:
                    ks = [int(i) for i in up if int(i) >= ln and bi - (6 if tfad == '1A' else 2) <= int(i) <= bj]
                    for i in ks:
                        satirlar.append(dict(sym=s, tf=tfad, ln=ln, kat=kat, dip=T(g, bi), tepe=T(g, bj), kes=T(g, i),
                                             dipten=(c[i] / c[bi] - 1) * 100, kalan=c[bj] / c[i],
                                             sira=('dipten once' if i < bi else ('dip mumu' if i == bi else f'dipten {i - bi} mum sonra'))))
                    if not ks:
                        satirlar.append(dict(sym=s, tf=tfad, ln=ln, kat=kat, dip=T(g, bi), tepe=T(g, bj), kes=None,
                                             veri_yetersiz=bi < ln))
    K = pd.DataFrame(katlar, columns=['sym', 'kat', 'dip', 'tepe', 'ay']).sort_values('kat', ascending=False)
    S.append(f'Aylik veride dipten tepeye kat: 100x+ {int((K.kat >= 100).sum())} coin, 50x+ {int((K.kat >= 50).sum())}, 20x+ {int((K.kat >= 20).sum())}, 10x+ {int((K.kat >= 10).sum())} (toplam {len(K)} coin)')
    S.append('En buyuk 25: ' + ' | '.join(f"{r.sym[:-4]} {r.kat:.0f}x ({r.dip}->{r.tepe})" for r in K.head(25).itertuples()))
    S.append('')
    R = pd.DataFrame(satirlar)
    for (tf, ln), x in R.groupby(['tf', 'ln']):
        for esik in (100, 20):
            y = x[x.kat >= esik]
            coins = y.sym.unique()
            if not len(coins):
                continue
            var = y[y.kes.notna()].sym.unique()
            yetersiz = y[y.kes.isna() & y.get('veri_yetersiz', False).fillna(False).astype(bool)].sym.unique() if 'veri_yetersiz' in y else []
            S.append(f'== {tf} LRC{ln} | {esik}x+ yukselis yapan {len(coins)} coin: dipten 6 ay once ile tepe arasinda turuncu kesisme olan {len(var)} '
                     f'(veri yetersiz {len(yetersiz)}) ==')
            if esik == 100 or len(coins) <= 30:
                for _, q in y[y.kes.notna()].sort_values('kat', ascending=False).head(30).iterrows():
                    S.append(f"   {q.sym[:-4]:<8} {q.kat:6.0f}x  dip {q.dip} tepe {q.tepe} | kesisme {q.kes} ({q.sira}), dipten +%{q.dipten:.0f}, kesismeden tepeye {q.kalan:.0f}x kaldi")
    A = pd.DataFrame(tum)
    S.append('')
    S.append('-- TERS YON: butun turuncu kesismelerden sonra (1A: 24 ay, 3A: 8 ceyrek icinde) en yuksek kac kat? (sadece suresi dolmus olanlar) --')
    for (tf, ln), x in A[A.tam].groupby(['tf', 'ln']):
        S.append(f'   {tf} LRC{ln}: {len(x)} kesisme | 2x+ %{(x.kat >= 2).mean()*100:.0f}, 5x+ %{(x.kat >= 5).mean()*100:.0f}, 10x+ %{(x.kat >= 10).mean()*100:.0f}, '
                 f'20x+ %{(x.kat >= 20).mean()*100:.0f} | medyan {x.kat.median():.2f}x | yillar: {", ".join(sorted(set(z[-4:] for z in x.zaman)))}')
    txt = '\n'.join(S)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
