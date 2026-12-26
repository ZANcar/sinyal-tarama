# TEK SEFERLIK ANALIZ (taramayi etkilemez) 06.12.2026 kullanici istegi:
# (1) 1 DAKIKALIK mumda hacim >= bir onceki dakikanin marketcap'inin %5'i (mcap = onceki dakika kapanisi x 22.11 dolasimdaki arz)
# (2) 1 SANIYELIK mumda ayni kosul (Binance'in en kucuk zaman dilimi 1s; 5s yok). 1s olaylari, 1dk olaylarinin alt kumesidir.
# Hacim = Binance spot quote hacmi. Coin-gun basina ILK olay. Sonrasinda fiyat ne olmus: 1s/1dk/gunluk kapanislara gore.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from haftalik_tarama import BAD
HOST='https://data-api.binance.vision'
def kl(sym,iv,t0,lim):
    for den in range(4):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval=iv,startTime=int(t0),limit=lim),timeout=30)
            if r.status_code==200:
                k=r.json(); return np.array([[x[0],float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in k]) if k else np.zeros((0,5))
        except Exception: pass
        time.sleep(2)
    return None
ARZ={}; GUN={}
def gun_isle(a):
    sym,T=a; arz=ARZ[sym]; t0=T.value//10**6
    H=kl(sym,'1h',t0,24)
    if H is None or not len(H): return None
    adaylar=[i for i in range(len(H)) if H[i,4]>=0.045*H[i,2]*arz]          # saat hacmi >= %4.5 x saat dibi x arz (guvenli on-eleme)
    for i in adaylar:
        hs=int(H[i,0]); M=kl(sym,'1m',hs-60000,61)
        if M is None or len(M)<2: continue
        for j in range(1,len(M)):
            if M[j,4]>=0.05*M[j-1,3]*arz:
                return dict(sym=sym,gun=T,t=int(M[j,0]),fy=M[j,3],onceki=M[j-1,3],oran=M[j,4]/(M[j-1,3]*arz),mum=M[j,3]/M[j-1,3]-1)
    return None
def olay_isle(e):
    sym,t,fy=e['sym'],e['t'],e['fy']; arz=ARZ[sym]
    W=kl(sym,'1m',t-60*60000,1000)                                           # 60 dk once .. ~15.6 saat sonra
    if W is None or len(W)<120: return None
    i=int(np.flatnonzero(W[:,0]==t)[0]) if (W[:,0]==t).any() else None
    if i is None: return None
    c=W[:,3]; r=dict(e)
    r['once60']=fy/c[max(0,i-60)]-1
    for m in (5,15,60,240,720):
        r[f'dk{m}']=c[i+m]/fy-1 if i+m<len(c) else np.nan
    g=GUN.get(sym)
    if g is not None:
        gi=g.index.searchsorted(pd.Timestamp(e['gun']))
        for d in (1,7,30):
            r[f'g{d}']=g.close.iloc[gi+d]/fy-1 if gi+d<len(g) else np.nan
        r['max30']=g.high.iloc[gi+1:gi+31].max()/fy-1 if gi+1<len(g) else np.nan
    # 1 saniyelik: olay dakikasinin icinde (60 sn) + sonrasi ~15 dk
    S=kl(sym,'1s',t-1000,1000)
    r['s_veri']=S is not None and len(S)>0
    if S is not None and len(S)>1:
        for j in range(1,min(len(S),62)):
            if S[j,4]>=0.05*S[j-1,3]*arz:
                cs=S[:,3]; f=cs[j]; r['s_olay']=True; r['s_oran']=S[j,4]/(S[j-1,3]*arz)
                for s in (10,60,300,900): r[f's{s}']=cs[j+s]/f-1 if j+s<len(cs) else np.nan
                break
        else: r['s_olay']=False
    return r
def sat(p,ad):
    p=p.dropna(); return f"{ad}: yukari {(p>0).sum()} asagi {(p<0).sum()} ort %{p.mean()*100:+.1f}" if len(p) else f"{ad}: veri yok"
def main():
    A=pd.read_csv('arz_2211.csv'); ARZ.update(dict(zip(A.sym,A.arz)))
    V=pd.read_csv('gunluk_hacim.csv.gz',usecols=['sym','tarih','high','close','qvol'],parse_dates=['tarih'])
    V=V[V.sym.isin(ARZ)&~V.sym.isin(BAD)&~V.sym.isin({'LUNAUSDT','LUNCUSDT','USTCUSDT'})].sort_values(['sym','tarih'])
    for s,g in V.groupby('sym'): GUN[s]=g.set_index('tarih')
    V['pc']=V.groupby('sym').close.shift(1); V['vr']=V.qvol/(V.pc*V.sym.map(ARZ))
    C=V[V.vr>=0.05]; print('aday gun (gunluk hacim >= mcap %5):',len(C),flush=True)
    with ThreadPoolExecutor(12) as ex: E=[x for x in ex.map(gun_isle,zip(C.sym,C.tarih)) if x]
    print('1dk olay:',len(E),flush=True)
    with ThreadPoolExecutor(12) as ex: R=pd.DataFrame([x for x in ex.map(olay_isle,E) if x])
    R['mcap']=R.onceki*R.sym.map(ARZ); R['grup']=pd.cut(R.mcap,[0,20e6,50e6,100e6,np.inf],labels=['<20M','20-50M','50-100M','>100M'])
    R.to_csv('hacim_mcap_dk.csv.gz',index=False)
    L=[f'1 DAKIKADA HACIM >= MCAP %5 (06.12.2026). {V.sym.nunique()} coin, Binance spot, tum gecmis (gunluk hacim verisi {V.tarih.max().date()} e kadar).',
       f'Aday gun {len(C)} -> 1dk olayi olan coin-gun {len(R)} ({R.sym.nunique()} coin). mcap = onceki dakika kapanisi x 22.11 arzi (yaklasik).','']
    L.append(f"Olay dakikasinin kendi mumu: ort %{R.mum.mean()*100:+.1f} (yesil %{(R.mum>0).mean()*100:.0f}) | olaydan onceki 60 dk: ort %{R.once60.mean()*100:+.1f}, +%5 ustu olan %{(R.once60>0.05).mean()*100:.0f}")
    for gr in ['HEPSI','<20M','20-50M','50-100M','>100M']:
        X=R if gr=='HEPSI' else R[R.grup==gr]
        if not len(X): continue
        L.append(f'\n== {gr} ({len(X)} olay, {X.sym.nunique()} coin) ==')
        L.append(' | '.join(sat(X[f'dk{m}'],f'{m}dk') for m in (5,15,60,240)))
        L.append(' | '.join(sat(X[f'g{d}'],f'{d}gun') for d in (1,7,30)) + f" | 30 gunde +%50 goren %{(X.max30>=0.5).mean()*100:.0f}")
    S=R[R.get('s_olay',pd.Series(False,index=R.index)).fillna(False).astype(bool)]
    L.append(f"\n##### 1 SANIYELIK #####\n1s verisi gelen olay {int(R.s_veri.sum())} / {len(R)} (eski tarihlerde 1s verisi olmayabilir). 1 saniyede hacim >= mcap %5 olan: {len(S)}")
    if len(S):
        L.append(' | '.join(sat(S[f's{s}'],f'{s}sn') for s in (10,60,300,900)))
        L.append(' | '.join(sat(S[f'dk{m}'],f'{m}dk') for m in (60,240)) + ' | ' + ' | '.join(sat(S[f'g{d}'],f'{d}gun') for d in (1,7,30)))
        N=R[R.s_veri & ~R.index.isin(S.index)]
        L.append('Karsilastirma (1s verisi olup 1s olayi OLMAYAN 1dk olaylari): '+' | '.join(sat(N[f'g{d}'],f'{d}gun') for d in (1,7,30)))
    L.append('\nSon 30 gunun olaylari: '+', '.join(f"{a[:-4]} {pd.Timestamp(b).date()} x{c:.2f}" for a,b,c in R[R.gun>=R.gun.max()-pd.Timedelta(days=30)].sort_values('gun')[['sym','gun','oran']].values[-25:]))
    open('hacim_mcap_dk_sonuc.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
