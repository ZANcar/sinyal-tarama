# TEK SEFERLIK ANALIZ 07.12.2026 kullanici istegi: 2 yil dibine yakin (<=1.3x) coinlerde 1 DAKIKALIK hacim artisi dakikalar icinde fiyati yukseltiyor mu?
# 1500 rastgele dip-bolgesi coin-gunu (2025-2026). Her gun icin 1dk mumlar. Tetik tanimlari (her biri ayri; gun icindeki ILK tetik):
#  onceki dakikaya gore hacim +%20 / 2x / 5x ; son 60 dk ortalamasina gore 1.2x / 2x / 5x / 10x ; ayrica "ve o dakika yesil" varyanti.
# Sonuc: tetik dakikasi kapanisindan 5/15/60 dk sonra ve gun sonu getirisi; gun icinde ONCE +%5 mi ONCE -%5 mi.
# Karsilastirma: ayni gunlerde rastgele dakika.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
def kl(sym,t0,lim=1000):
    for den in range(5):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='1m',startTime=int(t0),limit=lim),timeout=30)
            if r.status_code==200:
                k=r.json(); return np.array([[float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in k]) if k else np.zeros((0,5))
        except Exception: pass
        time.sleep(2)
    return None
def ilk_temas(h,l,c0,i):
    for a,b in zip(h[i+1:],l[i+1:]):
        if b<=c0*0.95: return -1
        if a>=c0*1.05: return 1
    return 0
def isle(a):
    sym,t=a; t0=pd.Timestamp(t).value//10**6
    x=kl(sym,t0-60*60000,1000); y=kl(sym,t0-60*60000+1000*60000,500)
    if x is None or y is None or len(x)+len(y)<1400: return None
    k=np.vstack([x,y]); o,h,l,c,v=k.T
    ort60=pd.Series(v).rolling(60,min_periods=30).mean().shift(1).values; onc=np.r_[np.nan,v[:-1]]
    gun=np.arange(60,min(len(c),60+1440)); son=gun[-1]
    tan={'onceki dk +%20':v>=1.2*onc,'onceki dk 2x':v>=2*onc,'onceki dk 5x':v>=5*onc,
         '60dk ort 1.2x':v>=1.2*ort60,'60dk ort 2x':v>=2*ort60,'60dk ort 5x':v>=5*ort60,'60dk ort 10x':v>=10*ort60}
    yes=c>o
    out=[]
    def kayit(ad,i):
        r=dict(sym=sym,t=t,tanim=ad,dk=i-60)
        for m in (5,15,60): r[f'r{m}']=c[min(i+m,son)]/c[i]-1
        r['gun_sonu']=c[son]/c[i]-1; r['temas']=ilk_temas(h[:son+1],l[:son+1],c[i],i); out.append(r)
    for ad,mk in tan.items():
        mk=mk&(onc>0)
        for ek,mm in (('',mk),(' + yesil dk',mk&yes)):
            w=[i for i in gun[:-60] if mm[i]]
            if w: kayit(ad+ek,w[0])
    rng=np.random.default_rng(abs(hash((sym,str(t))))%2**32); kayit('RASTGELE dakika',int(rng.integers(gun[0],son-60)))
    return out
def main():
    G=pd.read_csv('dip_gunler.csv')
    with ThreadPoolExecutor(10) as ex: R=pd.DataFrame([r for x in ex.map(isle,zip(G.sym,G.t)) if x for r in x])
    R.to_csv('dk_hacim20.csv.gz',index=False)
    L=[f'2 YIL DIBINE YAKIN COINLERDE 1 DAKIKALIK HACIM ARTISI (07.12.2026). {R.t.nunique()} coin-gunu (2025-2026, rastgele), Binance spot. Gun icindeki ILK tetik.',
       'Getiri tetik dakikasi kapanisindan. "+5 once" = gun bitmeden fiyat once +%5 gordu; "-5 once" = once -%5 gordu.','']
    for ad,x in R.groupby('tanim',sort=False):
        s=f"{ad:28s} n={len(x):4d} medyan tetik {x.dk.median():4.0f}. dk |"
        for m in ('r5','r15','r60','gun_sonu'): s+=f" {m[1:] if m!='gun_sonu' else 'gun sonu'}: ort %{x[m].mean()*100:+.2f} yukari %{(x[m]>0).mean()*100:.0f} |"
        s+=f" +5 once %{(x.temas==1).mean()*100:.0f} / -5 once %{(x.temas==-1).mean()*100:.0f}"
        L.append(s)
    open('dk_hacim20_sonuc.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
