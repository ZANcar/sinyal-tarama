# Tum Binance spot USDT ciftleri: tam gunluk gecmis + hacim/iz alanlari -> gunluk_hacim.csv.gz
import requests, time, pandas as pd
from concurrent.futures import ThreadPoolExecutor
H='https://data-api.binance.vision'
info=requests.get(H+'/api/v3/exchangeInfo',timeout=60).json()['symbols']
syms=[s['symbol'] for s in info if s['quoteAsset']=='USDT']
def al(s):
    out=[]; bas=0
    for _ in range(10):
        for d in range(4):
            try:
                r=requests.get(H+'/api/v3/klines',params={'symbol':s,'interval':'1d','limit':1000,'startTime':bas},timeout=30)
                if r.status_code==200: break
            except Exception: pass
            time.sleep(2)
        else: return out
        k=r.json()
        if not isinstance(k,list) or not k: break
        out+=[(s,x[0],float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[5]),float(x[7]),int(x[8]),float(x[9]),float(x[10])) for x in k]
        bas=k[-1][0]+1
        if len(k)<1000: break
    return out
with ThreadPoolExecutor(8) as ex: R=[x for L in ex.map(al,syms) for x in L]
d=pd.DataFrame(R,columns=['sym','t','open','high','low','close','vol','qvol','trades','taker_base','taker_quote'])
d['tarih']=pd.to_datetime(d.t,unit='ms'); d=d.drop(columns='t')
d.to_csv('gunluk_hacim.csv.gz',index=False); print(len(syms),'sembol',len(d),'satir')
