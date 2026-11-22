# TEK SEFERLIK (analiz dali, emir YOK): coin piyasa degerleri. Kaynak 1: CoinGecko /coins/markets (ilk ~3000).
# Kaynak 2: Binance bapi urun listesi (dolasimdaki arz 'cs'). Cikti: piyasa_degeri.csv.gz
import time, requests, pandas as pd
rows = []
for p in range(1, 13):
    for den in range(4):
        try:
            r = requests.get('https://api.coingecko.com/api/v3/coins/markets',
                             params=dict(vs_currency='usd', order='market_cap_desc', per_page=250, page=p), timeout=30)
            if r.status_code == 200:
                x = r.json(); break
            print('cg', p, r.status_code, flush=True); time.sleep(30)
        except Exception as e:
            print('cg hata', e); time.sleep(30)
    else:
        x = []
    for c in x:
        rows.append(dict(kaynak='cg', sembol=c['symbol'].upper(), ad=c['name'], id=c['id'], fiyat=c['current_price'], mcap=c['market_cap'],
                         fdv=c.get('fully_diluted_valuation'), dolasim=c.get('circulating_supply'), toplam=c.get('total_supply'), rank=c.get('market_cap_rank')))
    print('sayfa', p, len(x), flush=True)
    if not x: break
    time.sleep(8)
try:
    r = requests.get('https://www.binance.com/bapi/asset/v2/public/asset-service/product/get-products', timeout=30).json()
    for d in r.get('data', []):
        if d.get('q') == 'USDT':
            rows.append(dict(kaynak='bn', sembol=d.get('b'), ad=d.get('an'), fiyat=float(d.get('c') or 0), dolasim=float(d.get('cs') or 0)))
except Exception as e:
    print('binance hata', e)
D = pd.DataFrame(rows); D.to_csv('piyasa_degeri.csv.gz', index=False, compression='gzip')
print(D.kaynak.value_counts())
