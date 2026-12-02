# TEK SEFERLIK ANALIZ (02.12.2026): hareketin ILK SAATINI yakalama. 1 saatlik mumlar, 2022+.
# Olay: uyuyan coinde (onceki kapanis <= 1.4 x 180g dip) 1s mum >= +%5 ve hacim >= 5 x son 7 gunun saatlik medyani.
# Giris: o 1s mumun kapanisi. Cikis: E kurali (1s yol). Taban: ayni 'uyuyan' durumdaki rastgele saatler (%0.3 ornek).
import requests, time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
g=pd.read_csv('gunluk.csv.gz',usecols=['sym']); BAD={'USDC','FDUSD','TUSD','BUSD','USDP','DAI','EUR','AEUR','PAX','USDS','BFUSD','WBTC','WBETH','BNSOL','PAXG','XAUT','USD1','EURI','RLUSD','USDE'}
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
BAS=int(pd.Timestamp('2022-01-01').timestamp()*1000)
def cek(sym):
    out,bas=[],BAS
    for _ in range(60):
        for d in range(4):
            try:
                r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='1h',limit=1000,startTime=bas),timeout=30)
                if r.status_code==200: break
            except Exception: pass
            time.sleep(2)
        else: return None
        k=r.json()
        if not k: break
        out+=k; bas=k[-1][0]+1
        if len(k)<1000: break
    if len(out)<24*200: return None
    return np.array([[float(x[0]),float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),float(x[8]),float(x[10])] for x in out])
def E(h,l,c,k):
    fy=c[k]; st=fy*0.5; kor=False
    for i in range(k+1,len(c)):
        if kor: st=max(st,fy)
        if l[i]<=st: return st/fy-1,(i-k)/24
        if h[i]>=fy*1.5: return 0.5,(i-k)/24
        if h[i]>=fy*1.2: kor=True
    return np.nan,np.nan
def isle(sym):
    rng=np.random.default_rng(abs(hash(sym))%2**32)
    a=cek(sym)
    if a is None: return []
    t,o,h,l,c,q,tr,tb=a.T; n=len(c)
    dip=pd.Series(l).rolling(24*180,min_periods=24*60).min().shift(1).values
    vmed=pd.Series(q).rolling(168,min_periods=100).median().shift(1).values
    r1=np.r_[0,c[1:]/c[:-1]-1]
    rng7=(pd.Series(h).rolling(168).max()/pd.Series(l).rolling(168).min()).shift(1).values
    uyu=(np.r_[np.nan,c[:-1]]<=1.4*dip)
    R=[]; son=-10**9
    for k in range(200,n-1):
        if not uyu[k]: continue
        olay = r1[k]>=0.05 and vmed[k]>0 and q[k]>=5*vmed[k] and k-son>=240
        taban = rng.random()<0.003
        if not (olay or taban): continue
        pnl,gun=E(h,l,c,k)
        R.append(dict(sym=sym,t=pd.Timestamp(t[k],unit='ms'),tip='olay' if olay else 'taban',r1=r1[k],hacim_kat=q[k]/vmed[k] if vmed[k]>0 else np.nan,
                      alici=tb[k]/q[k] if q[k]>0 else np.nan,dipten=c[k-1]/dip[k],sikisma7=rng7[k],usd_hacim=q[k],
                      gun_max=h[k+1:k+25].max()/c[k]-1 if k+25<n else np.nan, pnl=pnl,sure=gun))
        if olay: son=k
    return R
with ThreadPoolExecutor(8) as ex: R=[x for L in ex.map(isle,syms) for x in L]
R=pd.DataFrame(R); R.to_csv('ilk_saat.csv.gz',index=False)
def sat(x,ad):
    p=x.pnl; return f"{ad:40s} n={len(x):6d} | poz {(p>0).sum():5d} neg {(p<0).sum():5d} basabas {(p==0).sum():5d} belirsiz {p.isna().sum():4d} | TOPLAM {p.sum():+8.1f} | islem basi %{p.mean()*100:+5.1f}"
out=[sat(R[R.tip=='taban'],'TABAN (uyuyan rastgele saat)'),sat(R[R.tip=='olay'],'OLAY 1s>=+%5 & hacim>=5x')]
O=R[R.tip=='olay']
for x_ in (0.08,0.12,0.20):
    for k_ in (10,20):
        out.append(sat(O[(O.r1>=x_)&(O.hacim_kat>=k_)],f'  1s>=+%{int(x_*100)} & hacim>={k_}x'))
open('ilk_saat_sonuc.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out))
