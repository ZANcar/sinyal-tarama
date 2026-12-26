# TEK SEFERLIK ANALIZ 06.12.2026 kullanici istegi: 1dk hacim >= mcap %5 olaylarinda (hacim_mcap_dk.csv.gz) agresif ALIM payi
# (taker buy quote / quote hacim) ile sonraki fiyat degisimi. Kural yok, sadece fiyata etkisi.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
def isle(a):
    sym,t=a
    for den in range(4):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='1m',startTime=int(t)-60*60000,limit=61),timeout=30)
            if r.status_code==200:
                k=r.json(); q=np.array([float(x[7]) for x in k]); b=np.array([float(x[10]) for x in k])
                return dict(sym=sym,t=t,alim_olay=b[-1]/q[-1] if q[-1]>0 else np.nan,alim_once60=b[:-1].sum()/q[:-1].sum() if q[:-1].sum()>0 else np.nan)
        except Exception: pass
        time.sleep(2)
    return None
def main():
    R=pd.read_csv('hacim_mcap_dk.csv.gz')
    with ThreadPoolExecutor(8) as ex: T=pd.DataFrame([x for x in ex.map(isle,zip(R.sym,R.t)) if x])
    R=R.merge(T,on=['sym','t']); R.to_csv('hacim_taker.csv.gz',index=False)
    L=[f'1DK HACIM >= MCAP %5 OLAYLARI: AGRESIF ALIM PAYINA GORE SONRAKI FIYAT (06.12.2026). {len(R)} olay. Kural yok; olay dakikasi kapanisindan itibaren fiyat degisimi.',
       f'Olay dakikasinda agresif alim payi: ortalama %{R.alim_olay.mean()*100:.0f} (%50 = alim ve satim esit)','']
    for ad,col in (('OLAY DAKIKASI',"alim_olay"),('OLAYDAN ONCEKI 60 DK','alim_once60')):
        L.append(f'== {ad} agresif alim payi ==')
        for lo,hi in ((0,0.4),(0.4,0.5),(0.5,0.6),(0.6,0.7),(0.7,1.01)):
            X=R[(R[col]>=lo)&(R[col]<hi)]
            if not len(X): continue
            s=f"alim %{lo*100:.0f}-{min(hi,1)*100:.0f}: {len(X):3d} olay"
            for k,l in (('dk5','5dk'),('dk60','1sa'),('g1','1gun'),('g7','7gun'),('g30','30gun')):
                p=X[k].dropna(); s+=f" | {l} {(p>0).sum()}/{(p<0).sum()} ort %{p.mean()*100:+.1f}"
            L.append(s)
        L.append('')
    L.append('(x/y = yukari/asagi sayisi)')
    open('hacim_taker_sonuc.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
