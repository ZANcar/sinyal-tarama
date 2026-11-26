# TEK SEFERLIK ANALIZ: GUNLUK yana atan SAR olayi -> sonraki 4 saatlik mumlarda tepki
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st
from lrc_4s_test import cek, BAD
U=(6,12,18,42)            # 1, 2, 3, 7 gun (4s mum)
def calis(B,sym):
    key=B.index.floor('D'); G=B.groupby(key).agg(high=('high','max'),low=('low','min'),close=('close','last'))
    son=pd.Series(np.arange(len(B)),index=B.index).groupby(key).max().values
    if (G.index[-1]+pd.Timedelta(days=1))>B.index[-1]+pd.Timedelta(hours=4): G=G.iloc[:-1]; son=son[:-1]
    if len(G)<120: return []
    gh,gl,gc=G.high.values,G.low.values,G.close.values; n=len(gc); h,l,c=B.high.values,B.low.values,B.close.values; N=len(c)
    R=[]
    def olc(i,grup):
        k=int(son[i]); fy=c[k]
        if k+43>N: return
        r=[sym,grup]
        for u in U: r.append(c[k+u]/fy-1)
        hh,ll=h[k+1:k+43],l[k+1:k+43]
        for X in (0.05,0.10):
            a=np.flatnonzero(hh>=fy*(1+X)); b=np.flatnonzero(ll<=fy*(1-X))
            ta=a[0] if len(a) else 999; tb=b[0] if len(b) else 999
            r.append(1 if ta<tb else (-1 if tb<ta else (0 if ta==999 else -1)))   # ayni 4s mumda ikisi -> dusus sayildi
        R.append(tuple(r))
    for i in range(60,n,3): olc(i,'TABAN rastgele gun')
    for ad,s in st._sar6(gh,gl,gc):
        s=np.asarray(s,float); eq=np.zeros(n,bool); eq[1:]=s[1:]==s[:-1]
        bas=eq.copy(); bas[1:]=eq[1:]&~eq[:-1]
        for i in np.flatnonzero(bas&(gc>s)): 
            if i>=60: olc(i,f'YANA ALT {ad}')
        for i in np.flatnonzero(bas&(gc<s)):
            if i>=60: olc(i,f'YANA UST {ad}')
    return R
g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    R+=calis(B,sym)
R=pd.DataFrame(R,columns=['sym','grup','r1','r2','r3','r7','y5','y10'])
S=[f'GUNLUK yana atan SAR -> sonraki 4s mumlar ({len(veri)} coin). Olay = gunluk mum kapanisi (yana atmanin ilk gunu). Getiri = N gun sonraki 4s kapanis.',
   'Once +%5 / once +%10 = 7 gun icinde 4s mumlarda hangisi once geldi (+X mi -X mi); ayni mumda ikisi -> dusus sayildi.','',
   f"{'grup':22s} {'n':>7s} | {'1g yukari%':>10s} {'1g ort':>7s} | {'2g yuk%':>8s} {'3g yuk%':>8s} {'3g ort':>7s} | {'7g yuk%':>8s} | {'once+5%':>8s} {'once-5%':>8s} | {'once+10%':>8s} {'once-10%':>8s}"]
for gr,x in sorted(R.groupby('grup'),key=lambda t:(0 if t[0].startswith('TABAN') else 1,t[0])):
    S.append(f"{gr:22s} {len(x):7d} | {(x.r1>0).mean()*100:9.1f}% {x.r1.mean()*100:6.2f}% | {(x.r2>0).mean()*100:7.1f}% {(x.r3>0).mean()*100:7.1f}% {x.r3.mean()*100:6.2f}% | {(x.r7>0).mean()*100:7.1f}% | {(x.y5==1).mean()*100:7.1f}% {(x.y5==-1).mean()*100:7.1f}% | {(x.y10==1).mean()*100:7.1f}% {(x.y10==-1).mean()*100:7.1f}%")
open('yana_g4s_sonuc.txt','w').write('\n'.join(S)); print('\n'.join(S))
