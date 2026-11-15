import requests, sinyal_tarama as st
host = st.pick_host(); print('host', host)
info = st.get_json(host, '/api/v3/exchangeInfo')
s = [x for x in info['symbols'] if x['quoteAsset'] == 'USDT']
from collections import Counter
print('USDT durumlari:', Counter(x['status'] for x in s))
br = [x['symbol'] for x in s if x['status'] != 'TRADING']
print('ornek kapali:', br[:40])
for sym in br[:3] + ['OCEANUSDT', 'AGIXUSDT', 'FTMUSDT', 'MATICUSDT']:
    r = requests.get(host + '/api/v3/klines', params=dict(symbol=sym, interval='4h', limit=5), timeout=20)
    print('klines', sym, r.status_code, r.text[:120])
    for ym in ('2024-06', '2025-01'):
        u = f'https://data.binance.vision/data/spot/monthly/klines/{sym}/4h/{sym}-4h-{ym}.zip'
        rr = requests.head(u, timeout=20)
        print('  vision', ym, rr.status_code)
