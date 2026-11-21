# TEK SEFERLIK: TERS YON. 2019 sonu - 2020 ortasi (09.2019-06.2020) penceresinde LRC turuncu kesisme OLAN ve OLMAYAN butun coinler
# sonrasinda (2022 ortasina kadar) kac kat yaptilar? Ayni giris tarihi (30.06.2020 kapanisi) ve dipten tepeye kat.
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
from analiz_2020 import birlesik, TF

import os
W0, W1, SON = (pd.Timestamp(os.environ.get(k, v)) for k, v in (('W0', '2019-09-01'), ('W1', '2020-06-30'), ('SON', '2022-06-30')))


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(8) as ex:
        data = dict(zip(syms, ex.map(lambda s: birlesik(host, s), syms)))
    rows = []
    for s, (d, kay) in data.items():
        if d is None or d.index[0] > W0 - pd.Timedelta(days=60) or d.index[-1] < SON:
            continue
        w = d[(d.index >= W0) & (d.index <= W1)].close
        sonra = d[(d.index > W1) & (d.index <= SON)].close
        if len(w) < 200 or len(sonra) < 300:
            continue
        giris = w.iloc[-1]
        kat_giris = sonra.max() / giris
        kat_dip = sonra.max() / w.min()
        for tf, (kural, lens) in TF.items():
            r = d.resample(kural, label='left', closed='left').agg({'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
            for ln in lens:
                if len(r) < ln + 3 or r.index[ln - 1] > W0:
                    continue          # pencerenin basinda hesaplanamiyor
                hi, lo, up, dn = st.lrc(r.high.values, r.low.values, ln)
                ks = [r.index[int(i)] for i in up if int(i) >= ln and W0 <= r.index[int(i)] <= W1]
                kk = None
                if ks:
                    t = ks[0]; px = d.close.asof(t + pd.Timedelta(days={'1H': 6, '1A': 27, '3A': 89}[tf]))
                    kk = d[d.index > t].close.loc[:SON].max() / px
                rows.append(dict(sym=s[:-4], tf=tf, ln=ln, kes=bool(ks), kat_giris=kat_giris, kat_dip=kat_dip, kat_kes=kk))
    R = pd.DataFrame(rows)
    S = [f'TERS YON: {W0:%m.%Y}-{W1:%m.%Y} penceresinde turuncu kesisme OLAN vs OLMAYAN coinler | Binance + Gate | kapanis fiyatlari',
         f'kat_giris = {W1:%d.%m.%Y} kapanisindan {SON:%m.%Y} kadar en yuksek kapanis / giris | kat_dip = ayni tepe / pencere icindeki en dusuk kapanis',
         'kat_kes = kesisme mumu kapanisindan sonraki en yuksek (sadece kesisme olanlarda)', '']
    def f(x, k):
        return f'10x+ %{(x[k] >= 10).mean()*100:3.0f}, 20x+ %{(x[k] >= 20).mean()*100:3.0f}, 50x+ %{(x[k] >= 50).mean()*100:3.0f}, 100x+ %{(x[k] >= 100).mean()*100:3.0f}, medyan {x[k].median():.0f}x'
    for (tf, ln), x in R.groupby(['tf', 'ln']):
        a, b = x[x.kes], x[~x.kes]
        S.append(f'== {tf} LRC{ln}: hesaplanabilen {len(x)} coin, pencerede kesisme olan {len(a)} (%{len(a)/max(len(x),1)*100:.0f}) ==')
        if len(a):
            S.append(f'   KESISME VAR  ({len(a):>3}) | giristen: {f(a, "kat_giris")} | dipten: {f(a, "kat_dip")} | kesismeden: {f(a.dropna(subset=["kat_kes"]), "kat_kes")}')
        if len(b):
            S.append(f'   KESISME YOK  ({len(b):>3}) | giristen: {f(b, "kat_giris")} | dipten: {f(b, "kat_dip")}')
        if len(a) <= 40:
            S.append('   kesisme olanlar: ' + ', '.join(f'{r.sym} {r.kat_dip:.0f}x' for r in a.sort_values('kat_dip', ascending=False).itertuples()))
    print('\n=====OZET=====\n' + '\n'.join(S) + '\n=====SON=====')


if __name__ == '__main__':
    main()
