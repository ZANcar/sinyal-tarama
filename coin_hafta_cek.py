# VERI CEKME (bilgi, emir YOK): coins.txt listesi icin gunluk ve haftalik Binance mumlari -> coin_hafta_veri.csv
import requests, pandas as pd, time
COINLER = [x.strip() for x in open('coins.txt', encoding='utf-8') if x.strip()]
satirlar = []
for sym in COINLER:
    for aralik, limit in [('1w', 500), ('1d', 1000)]:
        if sym == 'XXX': continue
        r = None
        for host in ['https://data-api.binance.vision', 'https://api.binance.com', 'https://api1.binance.com', 'https://api2.binance.com']:
            r = requests.get(host + '/api/v3/klines', params={'symbol': sym, 'interval': aralik, 'limit': limit}, timeout=60)
            print(sym, aralik, host, r.status_code, len(r.text))
            if r.status_code == 200:
                break
        if r.status_code != 200:
            continue
        for k in r.json():
            satirlar.append({'sym': sym, 'aralik': aralik, 'acilis_zaman': k[0], 'open': float(k[1]), 'high': float(k[2]), 'low': float(k[3]), 'close': float(k[4]), 'hacim': float(k[5]), 'qvol': float(k[7])})
        time.sleep(0.3)
df = pd.DataFrame(satirlar)
df['tarih'] = pd.to_datetime(df.acilis_zaman, unit='ms')
df.to_csv('coin_hafta_veri.csv', index=False)
print('satir', len(df))
print(df.groupby(['sym', 'aralik']).tarih.agg(['min', 'max', 'count']).to_string())
