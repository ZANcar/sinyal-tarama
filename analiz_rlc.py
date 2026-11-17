import numpy as np, pandas as pd, sinyal_tarama as st, analiz_filtre as af
host = st.pick_host()
w = st.klines(host, 'RLCUSDT', '1w', 400); d = st.klines(host, 'RLCUSDT', '1d', 1000)
print('=====OZET=====')
hi, lo, up, dn = st.lrc(w.high.values, w.low.values, 100)
T = lambda df, i: pd.to_datetime(df.time.values[i], unit='ms').date()
print('H LRC100 son turuncu:', [(str(T(w, i)), w.close.values[i]) for i in up[-3:]], '| son yesil:', [(str(T(w, i)), w.close.values[i]) for i in dn[-3:]])
print('H bantlar simdi:', round(hi[-1], 4), round(lo[-1], 4), '| son haftalar kapanis:', [(str(T(w, i)), w.close.values[i]) for i in range(-6, 0)])
f = af.filtreler(d); wu, wok = af.tsi_up(w.close.values)
c = d.close.values
print('G son kapanis', c[-1], '| G TSI yesil', bool(f['tsi'][-1]), '| H TSI yesil (son kapanan hafta)', bool(wu[-1]), '| G SAR ort', round(f['ort'][-1], 4))
i = int(up[-1]); g = w.close.values[i]
s = int(np.searchsorted(d.close_time.values, w.close_time.values[i], side='right'))
print(f'kesisme fiyati {g}, sonrasi en dusuk gunluk {d.low.values[s:].min():.4f} ({(d.low.values[s:].min()/g-1)*100:+.0f}%), simdi {(c[-1]/g-1)*100:+.0f}%')
print('=====SON=====')
