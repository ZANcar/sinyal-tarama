# TEK SEFERLIK ANALIZ (03.12.2026): "hareket basladi" tetigi SADECE yapisal adaylarda
# Pencereler: haftalik LRC75 kombi kesisme kapanisi ve aylik erken uyari (ay basi) -> sonraki 90 gun.
# Tetik: 15dk, fiyat son 24s dibinden +%5 (ve +%10) esigini gecer (hacim kosulu yok / >=3x). Taban: ayni pencerelerde rastgele 15dk.
# Cikis: hedef/stop (sure siniri yok) ve E kurali. Komisyon yok.
import requests, time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
W=pd.read_csv('yapisal_pencere.csv',parse_dates=['bas','son'])
def cek(sym,bas):
    out=[]; b=int((bas-pd.Timedelta(days=8)).timestamp()*1000)
    for _ in range(400):
        for d in range(4):
            try:
                r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='15m',limit=1000,startTime=b),timeout=30)
                if r.status_code==200: break
            except Exception: pass
            time.sleep(2)
        else: return None
        k=r.json()
        if not k: break
        out+=k; b=k[-1][0]+1
        if len(k)<1000: break
    if len(out)<96*10: return None
    return np.array([[float(x[0]),float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in out])
TP=(0.15,0.20,0.25); SL=(0.05,0.10,0.15)
def cikis(h,l,c,k,tp,sl):
    fy=c[k]; ust=fy*(1+tp); alt=fy*(1-sl)
    a=np.flatnonzero(l[k+1:]<=alt); b=np.flatnonzero(h[k+1:]>=ust)
    ia=a[0] if len(a) else None; ib=b[0] if len(b) else None
    if ia is None and ib is None: return np.nan
    if ia is not None and (ib is None or ia<=ib): return -sl
    return tp
def E(h,l,c,k):
    fy=c[k]; st=fy*0.5; kor=False
    i20=np.flatnonzero(h[k+1:]>=fy*1.2); i50=np.flatnonzero(h[k+1:]>=fy*1.5); idip=np.flatnonzero(l[k+1:]<=fy*0.5)
    j20=i20[0] if len(i20) else 10**9; j50=i50[0] if len(i50) else 10**9; jd=idip[0] if len(idip) else 10**9
    if jd<min(j20,j50): return -0.5
    if j50<=j20: return 0.5 if j50<10**9 else np.nan
    # +%20 goruldu: stop girise
    ig=np.flatnonzero(l[k+1+j20:]<=fy); jg=j20+ig[0] if len(ig) else 10**9
    if j50<jg: return 0.5
    return 0.0 if jg<10**9 else np.nan
def isle(row):
    a=cek(row.sym,row.bas)
    if a is None: return []
    t,h,l,c,q=a.T; tt=pd.to_datetime(t,unit='ms')
    lo24=pd.Series(l).rolling(96).min().shift(1).values; vmed=pd.Series(q).rolling(96*7,min_periods=96).median().shift(1).values
    ib=np.searchsorted(tt,row.bas); ie=np.searchsorted(tt,row.son)
    rng=np.random.default_rng(abs(hash((row.sym,str(row.bas))))%2**32); R=[]; son={}
    for k in range(max(ib,96),min(ie,len(c)-1)):
        tet=[]
        for x in (0.05,0.10):
            if c[k]/lo24[k]-1>=x and c[k-1]/lo24[k]-1<x:
                for kk in (0,3):
                    if kk==0 or (vmed[k]>0 and q[k]>=kk*vmed[k]):
                        key=(x,kk)
                        if k-son.get(key,-10**9)>=96: tet.append(key); son[key]=k
        if rng.random()<0.01: tet.append(('taban',0))
        for x,kk in tet:
            d=dict(sym=row.sym,tip=row.tip,t=tt[k],x=x,k=kk,E=E(h,l,c,k))
            for tp in TP:
                for sl in SL: d[f'{int(tp*100)}_{int(sl*100)}']=cikis(h,l,c,k,tp,sl)
            R.append(d)
    return R
with ThreadPoolExecutor(8) as ex: R=pd.DataFrame([x for L in ex.map(isle,W.itertuples()) for x in L])
R.to_csv('yapisal_tetik.csv.gz',index=False)
out=[f'YAPISAL PENCERELERDE (kombi {sum(W.tip=="kombi")}, erken uyari {sum(W.tip=="erken")}; 90 gun) HAREKET TETIGI | 15dk | komisyon yok']
cols=['E']+[f'{int(tp*100)}_{int(sl*100)}' for tp in TP for sl in SL]
for tip in ('kombi','erken'):
    for (x,kk),gr in R[R.tip==tip].groupby(['x','k']):
        ad='TABAN rastgele' if x=='taban' else (f'+%{int(float(x)*100)} hacim>={kk}x' if kk else f'+%{int(float(x)*100)} kosulsuz')
        for col in cols:
            p=gr[col]; out.append(f'{tip:5s} {ad:18s} {col:6s} n={len(p):5d} poz {(p>0).sum():5d} neg {(p<0).sum():5d} basabas {(p==0).sum():4d} belirsiz {p.isna().sum():4d} | TOPLAM {p.sum():+7.1f} | islem basi %{p.mean()*100:+5.2f}')
open('yapisal_tetik_sonuc.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out[:5]))
