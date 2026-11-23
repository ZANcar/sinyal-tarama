# TEK SEFERLIK (analiz dali, emir YOK): ons altin gunluk/haftalik gecmisi -> altin.csv
import requests, io, pandas as pd, time
H={'User-Agent':'Mozilla/5.0'}
d=None
for url in ('https://stooq.com/q/d/l/?s=xauusd&i=d',):
    try:
        r=requests.get(url,timeout=60,headers=H); print(url,r.status_code,len(r.text),r.text[:120])
        if r.status_code==200 and len(r.text)>5000:
            d=pd.read_csv(io.StringIO(r.text)); d['kaynak']='stooq'
    except Exception as e: print('hata',e)
if d is None:
    for sym in ('GC%3DF','XAUUSD%3DX'):
        try:
            r=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&period1=946684800&period2={int(time.time())}',timeout=60,headers=H)
            print(sym,r.status_code)
            j=r.json()['chart']['result'][0]; q=j['indicators']['quote'][0]
            d=pd.DataFrame(dict(Date=pd.to_datetime(j['timestamp'],unit='s').date,Open=q['open'],High=q['high'],Low=q['low'],Close=q['close'])).dropna()
            d['kaynak']='yahoo_'+sym; break
        except Exception as e: print('hata',sym,e)
print(d.tail(3)); d.to_csv('altin.csv',index=False)
