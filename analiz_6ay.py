# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ: 6 AYLIK grafikte LRC10 / LRC20 kesismeleri (kullanici istegi). Aylik Binance verisinden 6A mum (Ocak/Temmuz baslangicli).
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st


def alti_ay(df):
    d = df.copy()
    t = pd.to_datetime(d.time, unit='ms')
    d['donem'] = t.dt.year.astype(str) + np.where(t.dt.month <= 6, 'H1', 'H2')
    g = d.groupby('donem', sort=True).agg(time=('time', 'first'), open=('open', 'first'), high=('high', 'max'), low=('low', 'min'),
                                         close=('close', 'last'), ay=('time', 'count'))
    return g[g.ay == 6].reset_index()                      # sadece tamamlanmis 6 aylik mumlar (ilk eksik donem de atilir)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    ev, tb, uz = [], [], []
    def load(s):
        return s, st.klines(host, s, '1M', 120)
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, df in ex.map(load, syms):
            if df is None or len(df) < 30:
                continue
            g = alti_ay(df)
            uz.append(len(g))
            h, l, c = g.high.values, g.low.values, g.close.values
            for i in range(len(c) - 1):
                tb.append(dict(sym=s, r1=(c[i + 1] / c[i] - 1) * 100, mx1=(h[i + 1] / c[i] - 1) * 100, mn1=(l[i + 1] / c[i] - 1) * 100))
            for ln in (20, 10):
                if len(c) < ln + 2:
                    continue
                hi, lo, up, dn = st.lrc(h, l, ln)
                for yon, idx in (('turuncu', up), ('yesil', dn)):
                    for i in idx:
                        i = int(i)
                        if i < ln or i >= len(c) - 1:
                            continue
                        r = dict(sym=s, ln=ln, yon=yon, donem=g.donem.values[i], fiyat=c[i],
                                 r1=(c[i + 1] / c[i] - 1) * 100, mx1=(h[i + 1] / c[i] - 1) * 100, mn1=(l[i + 1] / c[i] - 1) * 100)
                        if i + 2 < len(c):
                            r['r2'] = (c[i + 2] / c[i] - 1) * 100
                        ev.append(r)
    D, T = pd.DataFrame(ev), pd.DataFrame(tb)
    uz = np.array(uz)
    S = ['6 AYLIK GRAFIK, LRC10 / LRC20 KESISMELERI | Binance aylik verisinden (2017+), sadece tamamlanmis 6A mumlar',
         f'coin basina 6A mum sayisi: medyan {np.median(uz):.0f}, en fazla {uz.max()} | 20+ mumu olan coin: {(uz >= 22).sum()} | 12+ mumu olan coin: {(uz >= 12).sum()}',
         'sonuc = kesisme mumundan SONRAKI 6A mum: getiri (kapanis), en yuksek, en dusuk. r2 = 12 ay sonra getiri.',
         f'RASTGELE 6A MUM (karsilastirma) n={len(T)}: sonraki 6 ay getiri medyan %{T.r1.median():+.0f} (pozitif %{(T.r1 > 0).mean()*100:.0f}), en yuksek medyan +%{T.mx1.median():.0f}, en dusuk medyan %{T.mn1.median():+.0f}', '']
    for ln in (20, 10):
        for yon in ('turuncu', 'yesil'):
            x = D[(D.ln == ln) & (D.yon == yon)] if len(D) else D
            if len(x) == 0:
                S.append(f'LRC{ln} {yon}: olay yok'); continue
            S.append(f'LRC{ln} {yon}: n={len(x)} ({x.sym.nunique()} coin, {x.donem.nunique()} farkli 6A donem: {", ".join(sorted(x.donem.unique()))})')
            S.append(f'   sonraki 6 ay: getiri medyan %{x.r1.median():+.0f} ort %{x.r1.mean():+.0f}, pozitif %{(x.r1 > 0).mean()*100:.0f} | en yuksek medyan +%{x.mx1.median():.0f}, en dusuk medyan %{x.mn1.median():+.0f}'
                     + (f' | 12 ay sonra medyan %{x.r2.median():+.0f} (n={x.r2.notna().sum()})' if 'r2' in x else ''))
            for dn_, y in x.groupby('donem'):
                S.append(f'      {dn_}: {len(y)} olay, sonraki 6 ay getiri medyan %{y.r1.median():+.0f}')
            b = x[x.sym.isin(['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT'])]
            for _, q in b.iterrows():
                S.append(f'      {q.sym} {q.donem} @{q.fiyat:g}: sonraki 6 ay %{q.r1:+.0f}')
    txt = '\n'.join(S)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
