# TEK SEFERLIK ANALIZ (taramayi etkilemez) 06.12.2026 kullanici istegi: roket mumundan ONCE saatlik hacim ipucu veriyor mu?
# Roket = dibe yakin (onceki kapanis <= 180 gun dibinin 1.4 kati) gunluk +%15 ve ustu kapanis (hareket basi tanimi).
# Hareket baslangici h0 = roket gununde fiyatin onceki kapanisin +%5 ustune ilk ciktigi saat. Ozellikler h0'dan ONCEKI saatlerden.
# Kontrol = ayni coinlerde roket olmayan rastgele gunler (h0 = rastgele saat). Taban hacim = gun basindan 72-24 saat onceki saatlik hacim medyani.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from haftalik_tarama import BAD
HOST='https://data-api.binance.vision'
def cek(sym,t0):
    for den in range(4):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='1h',startTime=int(t0),limit=96),timeout=30)
            if r.status_code==200: return np.array([[x[0],float(x[2]),float(x[4]),float(x[7])] for x in r.json()])
        except Exception: pass
        time.sleep(2)
    return None
def isle(a):
    sym,T,tip,hr=a
    k=cek(sym,T.value//10**6-72*3600*1000)
    if k is None or len(k)<96: return None
    h,c,v=k[:,1],k[:,2],k[:,3]; pc=c[71]; base=np.median(v[:48])
    if not base>0 or not pc>0: return None
    if tip=='roket':
        w=np.flatnonzero(h[72:]>=pc*1.05)
        if not len(w): return None
        h0=72+int(w[0])
    else: h0=72+hr
    r=v/base; pre=r[:h0]
    return dict(sym=sym,gun=T,tip=tip,h0=h0-72,max6=pre[-6:].max(),max24=pre[-24:].max(),sum24=pre[-24:].mean(),sum6=pre[-6:].mean(),
                fiyat24=c[h0-1]/c[h0-25]-1, tepe_saat_once=24-int(np.argmax(pre[-24:])))
def main():
    D=pd.read_csv('gunluk.csv.gz',usecols=['sym','tarih','high','low','close'],parse_dates=['tarih'])
    rng=np.random.default_rng(7); J=[]; tum_gun=0; rk_say=0
    for s,g in D.groupby('sym'):
        if s in BAD or len(g)<250: continue
        g=g.sort_values('tarih'); c=g.close.values; l=g.low.values; t=g.tarih.values; n=len(c)
        r1=np.r_[0,c[1:]/c[:-1]-1]; dip=pd.Series(l).rolling(180,min_periods=60).min().shift(1).values
        ok=np.arange(n)>=60; tum_gun+=ok.sum()
        rk=np.flatnonzero(ok&(r1>=0.15)&(np.r_[np.nan,c[:-1]]<=1.4*dip)); rk_say+=len(rk)
        for d in rk: J.append((s,pd.Timestamp(t[d]),'roket',0))
        yasak=set(); [yasak.update(range(d-3,d+4)) for d in rk]
        aday=[d for d in range(60,n) if d not in yasak]
        for d in rng.choice(aday,min(len(aday),max(10,3*len(rk))),replace=False): J.append((s,pd.Timestamp(t[d]),'kontrol',int(rng.integers(0,24))))
    print(len(J),'pencere indiriliyor', flush=True)
    with ThreadPoolExecutor(12) as ex: R=pd.DataFrame([x for x in ex.map(isle,J) if x])
    R.to_csv('hacim_saatlik.csv.gz',index=False)
    taban=rk_say/tum_gun; Rk=R[R.tip=='roket']; K=R[R.tip=='kontrol']
    S=[f'ROKET ONCESI SAATLIK HACIM (06.12.2026, tum gecmis, Binance spot 1s). Roket {len(Rk)} (h0 bulunan), kontrol {len(K)} gun.',
       f'Taban: herhangi bir coin-gununun roket olma ihtimali %{taban*100:.2f} ({rk_say} roket / {tum_gun} gun).',
       'Hacim kat = saatlik hacim / (72-24 saat onceki saatlik medyan). Tum olcumler hareket baslamadan (h0 = +%5 asildigi saat) ONCE.',
       f'Roketlerde h0 saati (UTC) medyan {Rk.h0.median():.0f}; h0 = 0 olan (gun acilisinda hemen +%5) %{(Rk.h0==0).mean()*100:.0f}.','']
    S.append(f"{'Ozellik':34s} {'roket oncesi':>13s} {'kontrol':>9s} {'oran':>6s} {'bu durumda o gun roket ihtimali':>32s}")
    for col,esikler,ad in (('max6',(3,5,10,20),'son 6 saatte en yuksek saat >= x'),('max24',(5,10,20),'son 24 saatte en yuksek saat >= x'),
                           ('sum24',(1.5,2,3,5),'son 24 saat ortalama >= x'),('sum6',(2,3,5),'son 6 saat ortalama >= x')):
        for e in esikler:
            a=(Rk[col]>=e).mean(); b=(K[col]>=e).mean(); oran=a/b if b>0 else np.nan
            p=taban*oran/(1+taban*(oran-1)) if oran==oran else np.nan
            S.append(f"{ad+str(e):34s} {a*100:12.1f}% {b*100:8.1f}% {oran:6.1f} {p*100:31.2f}%")
    S.append('')
    for lo,hi in ((-1,-0.05),(-0.05,0),(0,0.05),(0.05,9)):
        a=((Rk.fiyat24>=lo)&(Rk.fiyat24<hi)).mean(); b=((K.fiyat24>=lo)&(K.fiyat24<hi)).mean()
        S.append(f"h0 oncesi 24s fiyat %{lo*100:.0f}..%{hi*100:.0f}: roket %{a*100:.0f} kontrol %{b*100:.0f}")
    m=(Rk.max6>=5)&(Rk.fiyat24.abs()<0.05); mk=(K.max6>=5)&(K.fiyat24.abs()<0.05); o=m.mean()/mk.mean()
    S.append(f"\nBIRLESIK: son 6 saatte x5 hacim + 24s fiyat sakin (|%5|): roket %{m.mean()*100:.1f} kontrol %{mk.mean()*100:.1f} -> o gun roket ihtimali %{taban*o/(1+taban*(o-1))*100:.2f}")
    S.append(f"Roket oncesi en yuksek hacim saati, h0'dan medyan {Rk.tepe_saat_once.median():.0f} saat once")
    open('hacim_saatlik_sonuc.txt','w').write('\n'.join(S)+'\n'); print('\n'.join(S))
if __name__=='__main__': main()
