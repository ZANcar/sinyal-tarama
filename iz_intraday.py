# TEK SEFERLIK ANALIZ: hareket oncesi 72 saatte 5 dakikalik izler (olay vs kontrol)
import requests, time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
G=pd.read_csv('gunluk_hacim.csv.gz',parse_dates=['tarih'])
stab={'USDC','FDUSD','TUSD','BUSD','USDP','DAI','EUR','AEUR','PAX','USDS','BFUSD','WBTC','WBETH','BNSOL','PAXG','XAUT','USD1','EURI','RLUSD','USDE'}
G=G[~G.sym.str[:-4].isin(stab)]
rng=np.random.default_rng(7); OL=[]
for s,g in G.groupby('sym'):
    g=g.sort_values('tarih').reset_index(drop=True); h,l,c=g.high.values,g.low.values,g.close.values; n=len(c)
    if n<120: continue
    r1=np.r_[0,c[1:]/c[:-1]-1]; dip30=pd.Series(l).rolling(30).min().values
    hh30=pd.Series(h[::-1]).rolling(30,min_periods=30).max().values[::-1]; hh7=pd.Series(h[::-1]).rolling(7,min_periods=7).max().values[::-1]
    son=-99
    for d in range(60,n-31):
        if g.tarih[d]<pd.Timestamp('2022-01-01'): continue
        if not (c[d]<=1.15*dip30[d] and abs(r1[d])<0.10 and g.qvol[d]>20000): continue
        if d-son<15: continue
        y30=hh30[d+1]>=1.5*c[d]; y7=hh7[d+1]>=1.5*c[d]
        if y30 or rng.random()<0.08:
            OL.append((s,g.tarih[d]+pd.Timedelta(days=1),int(y30),int(y7))); son=d
O=pd.DataFrame(OL,columns=['sym','T','y30','y7'])
print('olay',O.y30.sum(),'kontrol',(O.y30==0).sum(),'hizli',O.y7.sum())
def cek(row):
    s,T=row.sym,row.T; bas=int((T-pd.Timedelta(hours=72)).timestamp()*1000)
    for d in range(4):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=s,interval='5m',startTime=bas,limit=864),timeout=30)
            if r.status_code==200: k=r.json(); break
        except Exception: pass
        time.sleep(2)
    else: return None
    if len(k)<800: return None
    a=np.array([[float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),float(x[8]),float(x[10])] for x in k])
    o,h,l,c,q,tr,tb=a.T
    f={}
    q=np.maximum(q,1e-9); med=np.median(q)
    for son_saat in (1,6,24):
        b=son_saat*12; f[f'hacim_son{son_saat}s']=q[-b:].mean()/q.mean(); f[f'alici_son{son_saat}s']=tb[-b:].sum()/q[-b:].sum()-tb.sum()/q.sum()
        f[f'islem_son{son_saat}s']=tr[-b:].mean()/max(tr.mean(),1e-9); f[f'getiri_son{son_saat}s']=c[-1]/c[-b-1]-1
    f['islem_buyukluk_24s']=(q[-288:].sum()/max(tr[-288:].sum(),1))/(q.sum()/max(tr.sum(),1))
    f['hacim_sicrama_say']=(q>5*med).sum(); f['hacim_sicrama_say_24s']=(q[-288:]>5*med).sum(); f['max_hacim_z']=q.max()/med
    lr=np.diff(np.log(c)); f['oyn_24_72']=lr[-288:].std()/max(lr.std(),1e-12); f['oyn_6_72']=lr[-72:].std()/max(lr.std(),1e-12)
    f['sessiz_birikim']=(q[-288:].mean()/q.mean())/(1+abs(c[-1]/c[-289]-1)*10)
    for tf,b in (('15d',3),('30d',6),('45d',9),('1s',12),('4s',48)):
        m=len(c)//b*b; L=l[-m:].reshape(-1,b).min(1); C=c[-m:].reshape(-1,b)[:,-1]; Q=q[-m:].reshape(-1,b).sum(1); TB=tb[-m:].reshape(-1,b).sum(1)
        f[f'yuk_dip_{tf}']=np.mean(np.diff(L[-12:])>0); f[f'yesil_{tf}']=np.mean(np.diff(C[-12:])>0)
        f[f'hacim_trend_{tf}']=np.corrcoef(np.arange(min(12,len(Q))),Q[-12:])[0,1] if len(Q)>=12 else np.nan
        f[f'alici_trend_{tf}']=np.corrcoef(np.arange(12),(TB/Q)[-12:])[0,1] if len(Q)>=12 else np.nan
    f['alt_igne_5d']=np.mean((np.minimum(o,c)-l)/np.maximum(h-l,1e-12)); f['kapanis_konum_72']=(c[-1]-l.min())/max(h.max()-l.min(),1e-12)
    f.update(sym=s,T=T,y30=row.y30,y7=row.y7); return f
with ThreadPoolExecutor(8) as ex: R=[x for x in ex.map(cek,O.itertuples()) if x]
R=pd.DataFrame(R); R.to_csv('iz_intraday.csv.gz',index=False); print(len(R),'pencere')
