# TEK SEFERLIK: SHIB ayrintili inceleme (Binance verisi). Kapanis fiyatlariyla dip/tepe, her TF ve LRC uzunlugunda turuncu/yesil kesismeler.
import numpy as np, pandas as pd, sinyal_tarama as st
from analiz_dev import uc_ay
host = st.pick_host()
P = {tf: st.klines(host, 'SHIBUSDT', tf, n) for tf, n in (('1d', 1500), ('1w', 300), ('1M', 60))}
print('=====OZET=====')
d = P['1d']; t = pd.to_datetime(d.time, unit='ms'); c = d.close.values
print(f'Binance SHIB verisi: {t.iloc[0]:%d.%m.%Y} - {t.iloc[-1]:%d.%m.%Y}, ilk kapanis {c[0]:.10f}, son {c[-1]:.10f}')
# donemler: en dusuk kapanis, en yuksek kapanis
i_min = int(np.argmin(c[:np.argmax(c)])) ; i_max = int(np.argmax(c))
print(f'Tepe oncesi en dusuk kapanis: {t[i_min]:%d.%m.%Y} {c[i_min]:.10f} | en yuksek kapanis {t[i_max]:%d.%m.%Y} {c[i_max]:.10f} | {c[i_max]/c[i_min]:.1f}x')
# yillik ozet
for y, g in d.assign(t=t).groupby(t.dt.year):
    print(f'  {y}: en dusuk kapanis {g.close.min():.10f} ({g.t[g.close.idxmin()]:%d.%m}), en yuksek {g.close.max():.10f} ({g.t[g.close.idxmax()]:%d.%m})')
tfs = [('1G', d, (300, 100, 50)), ('1H', P['1w'], (100, 50, 20, 10)), ('1A', P['1M'], (20, 10)), ('3A', uc_ay(P['1M']), (10,))]
for ad, g, lens in tfs:
    g = g.reset_index(drop=True)
    h, l, cc = g.high.values, g.low.values, g.close.values
    tt = pd.to_datetime(g.time, unit='ms')
    print(f'--- {ad}: {len(g)} mum ---')
    for ln in lens:
        if len(g) < ln + 2:
            print(f'  LRC{ln}: hesaplanamaz ({len(g)} mum var, {ln} gerek)'); continue
        hi, lo, up, dn = st.lrc(h, l, ln)
        ev = sorted([(int(i), 'TURUNCU') for i in up if int(i) >= ln] + [(int(i), 'yesil') for i in dn if int(i) >= ln])
        sat = []
        for i, k in ev:
            sonra = cc[i:].max() / cc[i]
            mx6 = cc[i:i + {'1G': 180, '1H': 26, '1A': 6, '3A': 2}[ad] + 1].max() / cc[i]
            sat.append(f"{tt[i]:%d.%m.%Y} {k} @{cc[i]:.10f} (6 ay icinde en yuksek {mx6:.1f}x, sonrasinda en yuksek {sonra:.1f}x)")
        print(f'  LRC{ln} (ilk hesaplanan mum {tt[ln - 1]:%m.%Y}): ' + (' | '.join(sat[-8:]) if sat else 'kesisme yok'))
print('=====SON=====')
