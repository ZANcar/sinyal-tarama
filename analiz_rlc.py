import requests, pandas as pd, sinyal_tarama as st
host = st.pick_host()
print('=====OZET=====')
for sym, g in (('2ZUSDT', 0.01595), ('SAGAUSDT', 0.01351)):
    r = requests.get(host + '/api/v3/klines', params=dict(symbol=sym, interval='4h', startTime=1794729600000, limit=40), timeout=20).json()
    d = pd.DataFrame([x[:5] for x in r], columns=['t', 'o', 'h', 'l', 'c']).astype({'h': float, 'l': float, 'c': float})
    d['t'] = pd.to_datetime(d.t, unit='ms') + pd.Timedelta(hours=3)
    d = d[d.t < pd.Timestamp('2026-11-19 11:31')]
    ih, il = d.h.idxmax(), d.l.idxmin()
    print(f"{sym} giris {g}: en yuksek {d.h.max()} ({(d.h.max()/g-1)*100:+.1f}%, {d.t[ih]:%d.%m %H:%M}) | en dusuk {d.l.min()} ({(d.l.min()/g-1)*100:+.1f}%, {d.t[il]:%d.%m %H:%M}) | son {d.c.iloc[-1]} ({(d.c.iloc[-1]/g-1)*100:+.1f}%, {d.t.iloc[-1]:%d.%m %H:%M} mumu)")
    print('  gunluk kapanislar:', [(f'{t:%d.%m %H}', c) for t, c in zip(d.t, d.c)][::6])
print('=====SON=====')
