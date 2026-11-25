# Binance spot USDT ciftleri: son 60 gunluk gunluk mumlar -> gunluk_son.csv.gz (acik=bugunun kapanmamis mumu)
import requests, time, pandas as pd
from concurrent.futures import ThreadPoolExecutor
H='https://data-api.binance.vision'
info=requests.get(H+'/api/v3/exchangeInfo',timeout=60).json()['symbols']
syms=[s['symbol'] for s in info if s['quoteAsset']=='USDT' and s['status']=='TRADING']
def al(s):
    for d in range(3):
        try:
            r=requests.get(H+'/api/v3/klines',params={'symbol':s,'interval':'1d','limit':60},timeout=30).json()
            return [(s,k[0],float(k[2]),float(k[3]),float(k[4]),float(k[7]),k[6]) for k in r]
        except Exception: time.sleep(2)
    return []
with ThreadPoolExecutor(8) as ex: R=[x for L in ex.map(al,syms) for x in L]
d=pd.DataFrame(R,columns=['sym','t','high','low','close','qvol','kapanis_ms'])
d['tarih']=pd.to_datetime(d.t,unit='ms'); d['acik']=d.kapanis_ms>time.time()*1000
d[['sym','tarih','high','low','close','qvol','acik']].to_csv('gunluk_son.csv.gz',index=False)
print(len(syms),'sembol',len(d),'satir, son tarih',d.tarih.max())
