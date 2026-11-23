# TEK SEFERLIK (analiz dali, emir YOK): VIX gunluk gecmisi (Cboe, yedek FRED) -> vix.csv
import requests, io, pandas as pd
d = None
for url in ('https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv',
            'https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS'):
    try:
        r = requests.get(url, timeout=60, headers={'User-Agent': 'Mozilla/5.0'})
        print(url, r.status_code, len(r.text))
        if r.status_code == 200 and len(r.text) > 1000:
            d = pd.read_csv(io.StringIO(r.text)); print(d.tail(3)); break
    except Exception as e:
        print('hata', url, e)
d.to_csv('vix.csv', index=False)
