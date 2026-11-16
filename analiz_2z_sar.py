import numpy as np, pandas as pd, sinyal_tarama as st
host = st.pick_host()
df = st.klines(host, 'YFIUSDT', '1w', 400)
h, l, c = df.high.values, df.low.values, df.close.values
print('=====OZET=====')
print('hafta sayisi:', len(df), 'ilk:', pd.to_datetime(df.time.values[0], unit='ms').date(), 'son:', pd.to_datetime(df.time.values[-1], unit='ms').date())
for ln in (300, 200, 150, 100):
    if len(df) < ln + 2:
        print(ln, 'yetersiz veri'); continue
    hi, lo, up, dn = st.lrc(h, l, ln)
    t = lambda ix: [str(pd.to_datetime(df.time.values[i], unit='ms').date()) for i in ix[-4:]]
    print(f'LRC{ln}: son 3 hafta mavi(high)/kirmizi(low):', [(round(hi[i], 1), round(lo[i], 1)) for i in range(-3, 0)],
          '| son turuncu kesisme:', t(up), '| son yesil:', t(dn))
print('son 3 mum:', [(str(pd.to_datetime(df.time.values[i], unit='ms').date()), h[i], l[i], c[i]) for i in range(-3, 0)])
print('=====SON=====')
