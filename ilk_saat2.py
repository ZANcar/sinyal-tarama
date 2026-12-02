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

HED=(0.1,0.2,0.3); STP=(0.05,0.1,0.15); SUR=(6,12,24)
def gun_ici(h,l,c,k,tp,sl,sur):
    fy=c[k]
    for i in range(k+1,min(k+1+sur,len(c))):
        if l[i]<=fy*(1-sl): return -sl          # ayni mumda ikisi de varsa once stop (temkinli)
        if h[i]>=fy*(1+tp): return tp
    j=min(k+sur,len(c)-1); return c[j]/fy-1     # sure dolunca kapanistan cik
def isle(sym):
    rng=np.random.default_rng(abs(hash(sym))%2**32)
    a=cek(sym)
    if a is None: return []
    t,o,h,l,c,q,tr,tb=a.T; n=len(c)
    dip=pd.Series(l).rolling(24*180,min_periods=24*60).min().shift(1).values
    vmed=pd.Series(q).rolling(168,min_periods=100).median().shift(1).values
    r1=np.r_[0,c[1:]/c[:-1]-1]
    uyu=(np.r_[np.nan,c[:-1]]<=1.4*dip)
    R=[]; son=-10**9
    for k in range(200,n-25):
        if not uyu[k]: continue
        olay = r1[k]>=0.05 and vmed[k]>0 and q[k]>=5*vmed[k] and k-son>=240
        taban = rng.random()<0.003
        if not (olay or taban): continue
        d=dict(sym=sym,t=pd.Timestamp(t[k],unit='ms'),tip='olay' if olay else 'taban',r1=r1[k],hacim_kat=q[k]/vmed[k] if vmed[k]>0 else np.nan,
               max24=h[k+1:k+25].max()/c[k]-1, min24=l[k+1:k+25].min()/c[k]-1)
        for tp in HED:
            for sl in STP:
                for su in SUR: d[f'{int(tp*100)}_{int(sl*100)}_{su}']=gun_ici(h,l,c,k,tp,sl,su)
        R.append(d)
        if olay: son=k
    return R
with ThreadPoolExecutor(8) as ex: R=[x for L in ex.map(isle,syms) for x in L]
R=pd.DataFrame(R); R.to_csv('ilk_saat2.csv.gz',index=False)
out=['GUN ICI: ilk saatte giris (1s kapanisi), hedef/stop/sure. Ayni mumda hedef ve stop varsa stop sayildi. Komisyon dahil degil.']
gr={'TABAN rastgele':R[R.tip=='taban'],'OLAY +%5&5x':R[R.tip=='olay'],'OLAY +%8&10x':R[(R.tip=='olay')&(R.r1>=0.08)&(R.hacim_kat>=10)],'OLAY +%20&10x':R[(R.tip=='olay')&(R.r1>=0.2)&(R.hacim_kat>=10)]}
for ad,x in gr.items():
    out.append(f'== {ad} n={len(x)} | 24s icinde +%10 gorme %{(x.max24>=0.1).mean()*100:.0f} +%20 %{(x.max24>=0.2).mean()*100:.0f} +%30 %{(x.max24>=0.3).mean()*100:.0f} | -%10 gorme %{(x.min24<=-0.1).mean()*100:.0f}')
    for col in [c for c in R.columns if c.count('_')==2]:
        p=x[col]; out.append(f'   hedef%/stop%/saat {col:9s} poz {(p>0).sum():5d} neg {(p<0).sum():5d} | TOPLAM {p.sum():+7.1f} | islem basi %{p.mean()*100:+5.2f}')
open('ilk_saat2_sonuc.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out[:3]))
