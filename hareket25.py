# TEK SEFERLIK ANALIZ (02.12.2026): +%25 ve uzeri hareketler ne kadar surede oluyor? Tum USDT coinleri, 15dk mumlar, 2022+.
# 1) Hareket tespiti: son hareketten beri gorulen en dusuk fiyattan +%25'e ulasma. Sure = dip mumundan +%25 mumuna.
# 2) Erken yakalama: fiyat son 24 saatin dibinden +X% yukari cikinca (hacim kosulu ile/siz) giris, hedef/stop, SURE SINIRI YOK.
import requests, time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
g=pd.read_csv('gunluk.csv.gz',usecols=['sym']); BAD={'USDC','FDUSD','TUSD','BUSD','USDP','DAI','EUR','AEUR','PAX','USDS','BFUSD','WBTC','WBETH','BNSOL','PAXG','XAUT','USD1','EURI','RLUSD','USDE'}
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
BAS=int(pd.Timestamp('2022-01-01').timestamp()*1000)
def cek(sym):
    out,bas=[],BAS
    for _ in range(250):
        for d in range(4):
            try:
                r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='15m',limit=1000,startTime=bas),timeout=30)
                if r.status_code==200: break
            except Exception: pass
            time.sleep(2)
        else: return None
        k=r.json()
        if not k: break
        out+=k; bas=k[-1][0]+1
        if len(k)<1000: break
    if len(out)<96*30: return None
    return np.array([[float(x[0]),float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in out])
X_=(0.05,0.10); K_=(0,3); TP=(0.15,0.20,0.25); SL=(0.05,0.10,0.15)
def cikis(h,l,c,k,tp,sl):
    fy=c[k]; ust=fy*(1+tp); alt=fy*(1-sl); bas=k+1; w=2000; n=len(c)
    while bas<n:
        son=min(n,bas+w)
        a=np.flatnonzero(l[bas:son]<=alt); b=np.flatnonzero(h[bas:son]>=ust)
        ia=a[0] if len(a) else None; ib=b[0] if len(b) else None
        if ia is not None and (ib is None or ia<=ib): return -sl, bas+ia-k
        if ib is not None: return tp, bas+ib-k
        bas=son; w*=4
    return np.nan, n-k
def isle(sym):
    a=cek(sym)
    if a is None: return [],{}
    t,h,l,c,q=a.T; n=len(c)
    # 1) +%25 hareketleri
    M=[]; lo=l[0]; lo_i=0
    for i in range(1,n):
        if h[i]>=lo*1.25:
            M.append((sym,t[lo_i],(i-lo_i)*0.25, h[min(n-1,i):min(n,i+96*7)].max()/(lo*1.25)-1 if i<n-1 else np.nan))
            lo=l[i]; lo_i=i
        elif l[i]<lo: lo=l[i]; lo_i=i
    # 2) erken yakalama tetikleri
    lo24=pd.Series(l).rolling(96).min().shift(1).values
    vmed=pd.Series(q).rolling(96*7,min_periods=96).median().shift(1).values
    rng=np.random.default_rng(abs(hash(sym))%2**32)
    T={}   # (key,tp,sl) -> [n,poz,neg,nan,toplam,[sureler]]
    son={}
    for k in range(96*7,n-1):
        yuk=c[k]/lo24[k]-1
        tetik=[]
        for x in X_:
            if yuk>=x and c[k-1]/lo24[k]-1<x:          # esigi bu mumda gecti
                for kk in K_:
                    if kk==0 or (vmed[k]>0 and q[k]>=kk*vmed[k]):
                        key=(x,kk)
                        if k-son.get(key,-10**9)>=96: tetik.append(key); son[key]=k
        if rng.random()<0.0005: tetik.append(('taban',0))
        for x,kk in tetik:
            yil=pd.Timestamp(t[k],unit='ms').year
            for tp in TP:
                for sl in SL:
                    p,b=cikis(h,l,c,k,tp,sl)
                    for anahtar in ((x,kk,tp,sl,'hep'),(x,kk,tp,sl,yil)):
                        A=T.setdefault(anahtar,[0,0,0,0,0.0,[]])
                        A[0]+=1
                        if np.isnan(p): A[3]+=1
                        else:
                            A[1]+=p>0; A[2]+=p<0; A[4]+=p
                            if anahtar[4]=='hep' and len(A[5])<400: A[5].append(b*0.25)
    return M,T
with ThreadPoolExecutor(8) as ex: S=list(ex.map(isle,syms))
M=pd.DataFrame([m for a,b in S for m in a],columns=['sym','t','saat','devam7g']); M.to_csv('hareket25_hareket.csv.gz',index=False)
T={}
for a,b in S:
    for key,A in (b.items() if isinstance(b,dict) else []):
        B=T.setdefault(key,[0,0,0,0,0.0,[]]); B[0]+=A[0];B[1]+=A[1];B[2]+=A[2];B[3]+=A[3];B[4]+=A[4];B[5]+=A[5]
out=[f'+%25 HAREKET SURESI (dip mumundan +%25 mumuna), {len(syms)} coin, 15dk, 2022+ | hareket sayisi {len(M)}']
for s_,ad in ((0.25,'15 dk icinde'),(1,'1 saat'),(4,'4 saat'),(12,'12 saat'),(24,'1 gun'),(72,'3 gun'),(168,'1 hafta'),(720,'30 gun')):
    out.append(f'   {ad:12s}: %{(M.saat<=s_).mean()*100:5.1f}')
out.append(f'   medyan {M.saat.median():.1f} saat | +%25 sonrasi 7 gunde %25 daha yukselen %{(M.devam7g>=0.25).mean()*100:.0f}')
M['yil']=pd.to_datetime(M.t,unit='ms').dt.year; out.append('   yillara gore medyan saat: '+str(M.groupby('yil').saat.median().round(1).to_dict()))
out.append('\nERKEN YAKALAMA (24s dibinden +X% gecince giris, sure siniri yok; komisyon yok)')
for key in sorted([k for k in T if k[4]=='hep'],key=str):
    x,kk,tp,sl,_=key; n,po,ne,na,top,su=T[key]
    ad='TABAN rastgele' if x=='taban' else (f'+%{int(x*100)} hacim>={kk}x' if kk else f'+%{int(x*100)} hacim kosulsuz')
    yil=' '.join(f"{y}:{T[(x,kk,tp,sl,y)][4]/max(1,T[(x,kk,tp,sl,y)][0]-T[(x,kk,tp,sl,y)][3])*100:+.1f}%" for y in range(2022,2027) if (x,kk,tp,sl,y) in T)
    out.append(f'{ad:22s} hedef+%{int(tp*100)} stop-%{int(sl*100)} n={n:7d} poz {po:7d} neg {ne:7d} belirsiz {na:5d} | TOPLAM {top:+9.1f} | islem basi %{top/max(1,n-na)*100:+5.2f} | sure med {np.median(su) if su else 0:.1f}s | yil: {yil}')
open('hareket25_sonuc.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out))
