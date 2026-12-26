# TEK SEFERLIK ANALIZ 06.12.2026 kullanici istegi: ANLIK AL-SAT. Giris: 1 dakikada hacim >= mcap %5 VE agresif alim payi >= %60 (hacim_taker.csv.gz).
# Giris ani iki sekilde: (A) olay dakikasinin kapanisi  (B) 1 SANIYELIK veride, dakika icinde birikimli hacim mcap %5'i gectigi ve birikimli alim payi >= %60 oldugu ILK saniyenin kapanisi.
# Cikis: girisden sonraki en yuksek fiyattan %2 / %3 geri gelince (1 saniyelik veriyle; ayni saniyede once stop kontrolu, sonra tepe guncellemesi = temkinli). Sure siniri yok (en fazla 24 saat).
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
HOST='https://data-api.binance.vision'
def kl(sym,t0,lim=1000):
    for den in range(5):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval='1s',startTime=int(t0),limit=lim),timeout=30)
            if r.status_code==200:
                k=r.json(); return np.array([[x[0],float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),float(x[10])] for x in k]) if k else np.zeros((0,7))
        except Exception: pass
        time.sleep(2)
    return None
def iz(sym,t_bas,fy,geri):
    tepe=fy; t=t_bas
    for _ in range(90):
        S=kl(sym,t)
        if S is None or not len(S): break
        for ts,o,h,l,c,q,b in S:
            stp=tepe*(1-geri)
            if l<=stp: return (min(o,stp) if o<stp else stp)/fy-1,(ts-t_bas)/1000,tepe/fy-1
            tepe=max(tepe,h)
        t=S[-1,0]+1000
    return np.nan,np.nan,tepe/fy-1
def isle(a):
    sym,t,onceki,arz=a
    S=kl(sym,t,60)
    if S is None or len(S)<2: return None
    r=dict(sym=sym,t=t)
    # A: dakika kapanisi
    fyA=S[-1,4]; r['A_giris']=fyA
    # B: birikimli
    esik=0.05*onceki*arz; cq=np.cumsum(S[:,5]); cb=np.cumsum(S[:,6]); w=np.flatnonzero((cq>=esik)&(cb/np.maximum(cq,1e-12)>=0.6))
    if len(w):
        j=int(w[0]); r['B_sn']=j; r['B_giris']=S[j,4]; r['B_dakikaya_gore']=S[j,4]/onceki-1
    for geri in (0.02,0.03):
        g=int(geri*100)
        r[f'A{g}'],r[f'A{g}_sn'],r[f'A{g}_tepe']=iz(sym,S[-1,0]+1000,fyA,geri)
        if 'B_giris' in r: r[f'B{g}'],r[f'B{g}_sn'],r[f'B{g}_tepe']=iz(sym,S[j,0]+1000,r['B_giris'],geri)
    return r
def main():
    R=pd.read_csv('hacim_taker.csv.gz'); A=pd.read_csv('arz_2211.csv'); arz=dict(zip(A.sym,A.arz))
    R=R[R.alim_olay>=0.6]
    with ThreadPoolExecutor(6) as ex: O=pd.DataFrame([x for x in ex.map(isle,zip(R.sym,R.t,R.onceki,R.sym.map(arz))) if x])
    O.to_csv('anlik_al_sat.csv.gz',index=False)
    L=[f'ANLIK AL-SAT (06.12.2026): giris = 1dk hacim >= mcap %5 + agresif alim >= %60. {len(O)} olay ({O.sym.nunique()} coin), Binance spot 1 saniyelik veri.',
       'Cikis = giristen sonraki tepeden %2 / %3 geri gelince. Sure siniri yok. Komisyon DAHIL DEGIL (vadeli taker gidis-donus ~%0,1).','']
    for gir,ad in (('A','A) olay dakikasinin kapanisinda gir'),('B','B) 1 saniyede esik asildigi anda gir')):
        L.append(f'== {ad} ==')
        if gir=='B': L.append(f"   esik asilan saniye: dakikanin medyan {O.B_sn.median():.0f}. saniyesi; o anki fiyat onceki dakika kapanisina gore medyan %{O.B_dakikaya_gore.median()*100:+.1f}")
        for g in (2,3):
            p=O.get(f'{gir}{g}')
            if p is None: continue
            p=p.dropna(); sn=O[f'{gir}{g}_sn'].dropna(); tp=O[f'{gir}{g}_tepe'].dropna()
            L.append(f"  tepeden %{g}: poz {(p>0).sum()} neg {(p<0).sum()} basabas {(p==0).sum()} | TOPLAM %{p.sum()*100:+.1f} | islem basi %{p.mean()*100:+.2f} | komisyon sonrasi islem basi %{(p.mean()-0.001)*100:+.2f} | sure medyan {sn.median():.0f} sn | gorulen tepe medyan %{tp.median()*100:+.1f}")
            L.append(f"     en iyi %{p.max()*100:+.1f}, en kotu %{p.min()*100:+.1f}")
        L.append('')
    L.append('Olay bazinda (B, %2): '+', '.join(f"{a[:-4]} {pd.Timestamp(t,unit='ms'):%Y-%m-%d} %{x*100:+.1f}" for a,t,x in O[['sym','t','B2']].dropna().values))
    open('anlik_al_sat_sonuc.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
