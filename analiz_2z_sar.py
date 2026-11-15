import requests, pandas as pd, sinyal_tarama as st
host = st.pick_host()
for iv in ('4h', '5m'):
    r = requests.get(host + '/api/v3/klines', params=dict(symbol='2ZUSDT', interval=iv, limit=3 if iv == '4h' else 14), timeout=20).json()
    d = pd.DataFrame([x[:5] for x in r], columns=['t', 'o', 'h', 'l', 'c'])
    d['t'] = pd.to_datetime(d.t, unit='ms') + pd.Timedelta(hours=3)
    print('=====OZET=====' if iv == '4h' else '', iv, '(TR saati)\n' + d.to_string(index=False))
print('=====SON=====')
