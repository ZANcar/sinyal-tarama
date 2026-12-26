# TEK SEFERLIK ANALIZ 06.12.2026 kullanici istegi: ANLIK AL-SAT, ESIK %3.
# Olay: 1 dakikada hacim >= onceki dakika mcap'inin %3'u VE o dakikada agresif alim payi >= %60 (coin-gun basina ilk olay).
# Giris (A) dakika kapanisi, (B) 1 saniyelik veride birikimli hacim %3'u ve birikimli alim payi %60'i gectigi ilk saniye.
# Cikis: tepeden %2 / %3 geri gelince (1sn veri, temkinli). Sure siniri yok (en fazla ~24 saat). Komisyon dahil degil.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from haftalik_tarama import BAD
HOST='https://data-api.binance.vision'; ESIK=0.03
def kl(sym,iv,t0,lim):
    for den in range(5):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval=iv,startTime=int(t0),limit=lim),timeout=30)
            if r.status_code==200:
                k=r.json(); return np.array([[x[0],float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),float(x[10])] for x in k]) if k else np.zeros((0,7))
        except Exception: pass
        time.sleep(2)
    return None
ARZ={}
def gun_isle(a):
    sym,T=a; arz=ARZ[sym]
    H=kl(sym,'1h',T.value//10**6,24)
    if H is None or not len(H): return None
    for i in range(len(H)):
        if H[i,5]<0.9*ESIK*H[i,3]*arz: continue
        M=kl(sym,'1m',int(H[i,0])-60000,61)
        if M is None or len(M)<2: continue
        for j in range(1,len(M)):
            if M[j,5]>=ESIK*M[j-1,4]*arz and M[j,6]>=0.6*M[j,5]:
                return dict(sym=sym,gun=T,t=int(M[j,0]),onceki=M[j-1,4],oran=M[j,5]/(M[j-1,4]*arz),alim=M[j,6]/M[j,5])
    return None
def iz(sym,t_bas,fy,geri):
    tepe=fy; t=t_bas
    for _ in range(90):
        S=kl(sym,'1s',t,1000)
        if S is None or not len(S): break
        for ts,o,h,l,c,q,b in S:
            stp=tepe*(1-geri)
            if l<=stp: return (min(o,stp) if o<stp else stp)/fy-1,(ts-t_bas)/1000,tepe/fy-1
            tepe=max(tepe,h)
        t=S[-1,0]+1000
    return np.nan,np.nan,tepe/fy-1
def olay_isle(e):
    sym,t,onceki=e['sym'],e['t'],e['onceki']; arz=ARZ[sym]
    S=kl(sym,'1s',t,60)
    if S is None or len(S)<2: return None
    r=dict(e); fyA=S[-1,4]
    cq=np.cumsum(S[:,5]); cb=np.cumsum(S[:,6]); w=np.flatnonzero((cq>=ESIK*onceki*arz)&(cb>=0.6*cq))
    for g in (0.02,0.03):
        k=int(g*100); r[f'A{k}'],r[f'A{k}_sn'],r[f'A{k}_tepe']=iz(sym,S[-1,0]+1000,fyA,g)
    if len(w):
        j=int(w[0]); r['B_sn']=j; r['B_giris']=S[j,4]; r['B_fark']=S[j,4]/onceki-1
        for g in (0.02,0.03):
            k=int(g*100); r[f'B{k}'],r[f'B{k}_sn'],r[f'B{k}_tepe']=iz(sym,S[j,0]+1000,S[j,4],g)
    return r
def main():
    A=pd.read_csv('arz_2211.csv'); ARZ.update(dict(zip(A.sym,A.arz)))
    V=pd.read_csv('gunluk_hacim.csv.gz',usecols=['sym','tarih','close','qvol'],parse_dates=['tarih'])
    V=V[V.sym.isin(ARZ)&~V.sym.isin(BAD)&~V.sym.isin({'LUNAUSDT','LUNCUSDT','USTCUSDT'})].sort_values(['sym','tarih'])
    V['pc']=V.groupby('sym').close.shift(1); V['vr']=V.qvol/(V.pc*V.sym.map(ARZ))
    C=V[V.vr>=ESIK]; print('aday gun',len(C),flush=True)
    with ThreadPoolExecutor(14) as ex: E=[x for x in ex.map(gun_isle,zip(C.sym,C.tarih)) if x]
    print('olay',len(E),flush=True)
    with ThreadPoolExecutor(8) as ex: O=pd.DataFrame([x for x in ex.map(olay_isle,E) if x])
    O['mcap']=O.onceki*O.sym.map(ARZ); O.to_csv('anlik3.csv.gz',index=False)
    L=[f'ANLIK AL-SAT, ESIK %3 (06.12.2026): 1dk hacim >= mcap %3 + o dakikada agresif alim >= %60. {len(O)} olay ({O.sym.nunique()} coin), {pd.Timestamp(O.gun.min()).date()} - {pd.Timestamp(O.gun.max()).date()}.',
       f'Yilda ortalama ~{len(O)/max(1,(pd.Timestamp(O.gun.max())-pd.Timestamp(O.gun.min())).days/365):.0f} olay. Cikis tepeden %2/%3. Komisyon DAHIL DEGIL (vadeli gidis-donus ~%0,1).','']
    def blok(X,bas):
        out=[bas]
        for gir,ad in (('A','A) dakika kapanisinda gir'),('B','B) esigin asildigi saniyede gir')):
            out.append('  '+ad+(f"  [esik medyan {X.B_sn.median():.0f}. saniye, fiyat onceki dakikaya gore %{X.B_fark.median()*100:+.1f}]" if gir=='B' and 'B_sn' in X else ''))
            for g in (2,3):
                if f'{gir}{g}' not in X: continue
                p=X[f'{gir}{g}'].dropna()
                if not len(p): continue
                out.append(f"    tepeden %{g}: poz {(p>0).sum()} neg {(p<0).sum()} | TOPLAM %{p.sum()*100:+.1f} | islem basi %{p.mean()*100:+.2f} (komisyon sonrasi %{(p.mean()-0.001)*100:+.2f}) | sure medyan {X[f'{gir}{g}_sn'].median():.0f} sn | en iyi %{p.max()*100:+.1f} en kotu %{p.min()*100:+.1f}")
        return out
    L+=blok(O,'== HEPSI ==')
    for lo,hi,ad in ((0,10e6,'mcap <10M'),(10e6,50e6,'mcap 10-50M'),(50e6,1e15,'mcap 50M+')):
        X=O[(O.mcap>=lo)&(O.mcap<hi)]
        if len(X): L+=blok(X,f'\n== {ad} ({len(X)} olay) ==')
    L.append('\nYillara gore (B, tepeden %2): '+' | '.join(f"{y}: {(x.B2>0).sum()}/{(x.B2<0).sum()} %{x.B2.sum()*100:+.0f}" for y,x in O.groupby(pd.to_datetime(O.gun).dt.year)))
    open('anlik3_sonuc.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
