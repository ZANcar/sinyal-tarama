import requests, pandas as pd, time
for gun in (200,):
    r=requests.get('https://api.coingecko.com/api/v3/coins/evaa-protocol/market_chart',params=dict(vs_currency='usd',days=gun),timeout=30)
    print('durum',r.status_code)
    j=r.json(); p=pd.DataFrame(j.get('prices',[]),columns=['t','fiyat']); p['t']=pd.to_datetime(p.t,unit='ms')
    print('=====EVAA=====')
    d=p.set_index('t').fiyat.resample('D').agg(['min','max','last'])
    print(d.tail(45).round(4).to_string())
    print('dip', p.loc[p.fiyat.idxmin()].to_dict(), 'zirve', p.loc[p.fiyat.idxmax()].to_dict())
    print('=====SON=====')
for s in ('EVAAUSDT',):
    r=requests.get('https://fapi.binance.com/fapi/v1/klines',params=dict(symbol=s,interval='1d',limit=40),timeout=30)
    print('fapi',r.status_code)
    if r.status_code==200:
        for k in r.json()[-25:]: print('VADELI',pd.Timestamp(k[0],unit='ms').date(),k[2],k[3],k[4])
