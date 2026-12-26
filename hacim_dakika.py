# TEK SEFERLIK ANALIZ (taramayi etkilemez) 06.12.2026 kullanici istegi: roket oncesi 1 DAKIKALIK hacim ipucu veriyor mu?
# Girdi: hacim_saatlik.csv.gz (ayni roket ve kontrol gunleri, h0 saati). h0 dakikasi = roket gununde fiyatin onceki gun kapanisinin
# +%5 ustune ilk ciktigi DAKIKA (kontrolde h0 saatinde rastgele dakika). Taban = h0'dan once 1000..120 dakika arasi dakikalik hacim medyani.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
def cek(sym,t0):
    for den in range(4):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='1m',startTime=int(t0),limit=1000),timeout=30)
            if r.status_code==200: return np.array([[x[0],float(x[2]),float(x[4]),float(x[7])] for x in r.json()])
        except Exception: pass
        time.sleep(2)
    return None
PC={}
def isle(a):
    sym,gun,tip,h0,mn=a
    T=pd.Timestamp(gun).value//10**6; son=T+(h0+1)*3600000          # h0 saatinin sonu
    k=cek(sym,son-1000*60000)
    if k is None or len(k)<1000: return None
    h,c,v=k[:,1],k[:,2],k[:,3]; i0=1000-60                            # h0 saatinin ilk dakikasi
    if tip=='roket':
        pc=PC.get((sym,pd.Timestamp(gun)))
        if not pc: return None
        w=np.flatnonzero(h[i0:]>=pc*1.05)
        if not len(w): return None
        m0=i0+int(w[0])
    else: m0=i0+mn
    base=np.median(v[:m0-120]); 
    if not base>0: return None
    r=v/base; pre=r[:m0]
    d=dict(sym=sym,tip=tip,f60=c[m0-1]/c[m0-61]-1)
    for L in (5,15,30,60,120): d[f'max{L}']=pre[-L:].max(); d[f'ort{L}']=pre[-L:].mean()
    return d
def main():
    G=pd.read_csv('gunluk.csv.gz',usecols=['sym','tarih','close'],parse_dates=['tarih']).sort_values(['sym','tarih'])
    G['pc']=G.groupby('sym').close.shift(1)
    PC.update({(s,t):p for s,t,p in zip(G.sym,G.tarih,G.pc)})
    H=pd.read_csv('hacim_saatlik.csv.gz',parse_dates=['gun'])
    rng=np.random.default_rng(11)
    J=[(s,g,t,int(h),int(rng.integers(0,60))) for s,g,t,h in zip(H.sym,H.gun,H.tip,H.h0)]
    print(len(J),'pencere',flush=True)
    with ThreadPoolExecutor(12) as ex: R=pd.DataFrame([x for x in ex.map(isle,J) if x])
    R.to_csv('hacim_dakika.csv.gz',index=False)
    taban=0.0040; Rk=R[R.tip=='roket']; K=R[R.tip=='kontrol']
    S=[f'ROKET ONCESI 1 DAKIKALIK HACIM (06.12.2026). Roket {len(Rk)}, kontrol {len(K)}. Olcumler hareket baslamadan ONCE (h0 = +%5 asildigi dakika).',
       'Hacim kat = dakikalik hacim / (h0 oncesi 1000..120 dk arasi dakikalik medyan). Taban: bir coin-gununun roket olma ihtimali %0,40 (saatlik testten).','',
       f"{'Ozellik':36s} {'roket':>7s} {'kontrol':>8s} {'oran':>5s} {'o gun roket ihtimali':>21s}"]
    for L,esik in ((5,(5,10,20,50)),(15,(5,10,20,50)),(30,(10,20,50)),(60,(10,20,50)),(120,(20,50))):
        for e in esik:
            a=(Rk[f'max{L}']>=e).mean(); b=(K[f'max{L}']>=e).mean(); o=a/b if b>0 else np.nan
            S.append(f"son {L:3d} dk'da bir dakika >= x{e:<3d}          {a*100:6.1f}% {b*100:7.1f}% {o:5.1f} {taban*o/(1+taban*(o-1))*100:20.2f}%")
    for L,esik in ((5,(3,5,10)),(15,(2,3,5)),(60,(1.5,2,3))):
        for e in esik:
            a=(Rk[f'ort{L}']>=e).mean(); b=(K[f'ort{L}']>=e).mean(); o=a/b if b>0 else np.nan
            S.append(f"son {L:3d} dk ortalama >= x{e:<4}            {a*100:6.1f}% {b*100:7.1f}% {o:5.1f} {taban*o/(1+taban*(o-1))*100:20.2f}%")
    S.append('')
    for lo,hi in ((-1,-0.01),(-0.01,0.01),(0.01,0.03),(0.03,9)):
        S.append(f"h0 oncesi 60 dk fiyat %{lo*100:.0f}..%{hi*100:.0f}: roket %{((Rk.f60>=lo)&(Rk.f60<hi)).mean()*100:.0f} kontrol %{((K.f60>=lo)&(K.f60<hi)).mean()*100:.0f}")
    m=(Rk.ort15>=3)&(Rk.f60>=0.01); mk=(K.ort15>=3)&(K.f60>=0.01); o=m.mean()/mk.mean()
    S.append(f"\nBIRLESIK: son 15 dk ort x3 hacim + son 60 dk fiyat +%1 ustu: roket %{m.mean()*100:.1f} kontrol %{mk.mean()*100:.1f} oran {o:.1f} -> o gun roket ihtimali %{taban*o/(1+taban*(o-1))*100:.2f}")
    open('hacim_dakika_sonuc.txt','w').write('\n'.join(S)+'\n'); print('\n'.join(S))
if __name__=='__main__': main()
