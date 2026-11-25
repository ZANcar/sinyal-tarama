import requests, time, pandas as pd
U='https://www.bitstamp.net/api/v2/ohlc/btcusd/'
t=1313000000; R=[]
while True:
    r=requests.get(U,params={'step':86400,'limit':1000,'start':t},timeout=30).json()['data']['ohlc']
    if not r: break
    R+=r; t2=int(r[-1]['timestamp'])+86400
    if t2<=t or len(r)<2: break
    t=t2; time.sleep(0.5)
d=pd.DataFrame(R).astype(float).drop_duplicates('timestamp').sort_values('timestamp')
d['tarih']=pd.to_datetime(d.timestamp,unit='s').dt.date
d[['tarih','open','high','low','close','volume']].to_csv('btc_bitstamp.csv',index=False)
print(len(d),d.tarih.iloc[0],d.tarih.iloc[-1])
