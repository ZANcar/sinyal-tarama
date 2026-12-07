# HACIM AJANI TARAMASI (prototip, 07.12.2026). Bilgi amacli, emir yok. anlik_hacim_tarama.py'nin kopyasi + gecmis testle dogrulanan iki liste.
# Gecmis test (Binance spot gunluk, 2018-2026, train<=2024 / test 2025-26):
#  BOGA HACMI: 2y dip<=1.3x + son 5 kapanmis gunde gunluk hacim>=3x (20g medyan) + o gun fiyat >-%10.  Ek not: hacim >=30x veya taker alis payi >%60 -> zayif.
#  TEPE RISKI: 2y dipten >2x uzak + (24s hacim/mcap>=%20 veya 24s hacim>=30x gunluk medyan veya 24s fiyat >+%40). Etkisi asil 5 gunde (dusus).
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from haftalik_tarama import BAD
HOST='https://data-api.binance.vision'
def kl(sym,iv,lim):
    for den in range(5):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval=iv,limit=lim),timeout=30)
            if r.status_code==200: return np.array([[x[0],float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),x[6],float(x[10])] for x in r.json()],dtype=float)
            if r.status_code==400: return None
        except Exception: pass
        time.sleep(2)
    return None
ARZ={}
def isle(sym):
    now=time.time()*1000
    d=kl(sym,'1d',740); h4=kl(sym,'4h',130); h1=kl(sym,'1h',500)
    if d is None or len(d)<60 or h4 is None or h1 is None or len(h1)<100: return None
    def kapali(k): return k[k[:,6]<now]
    dk=kapali(d); acik=d[-1] if d[-1,6]>=now else None
    c=dk[:,4]; q=dk[:,5]; med=pd.Series(q).rolling(20,min_periods=10).median().shift(1).values; vr=q/med
    r=np.r_[np.nan,c[1:]/c[:-1]-1]
    dip=min(dk[-730:,3].min(), acik[3] if acik is not None else 1e18)
    hk=kapali(h1); fiyat=hk[-1,4]
    j=len(q)-5+int(np.nanargmax(vr[-5:]))
    run=0
    for k in range(j,max(j-10,0),-1):
        if vr[k]>=2: run+=1
        else: break
    out=dict(sym=sym[:-4],fiyat=fiyat,dip_kat=fiyat/dip,max5=vr[j],max5_gun=pd.Timestamp(dk[j,0],unit='ms').strftime('%d.%m'),
             max5_fiyat=r[j],max5_taker=dk[j,7]/q[j] if q[j]>0 else np.nan,ardisik=run)
    for ad,k,n in (('4s',kapali(h4),120),('1s',hk,480)):
        qq=k[:,5]; m=np.median(qq[-n-1:-1]); out[f'{ad}_hacim']=qq[-1]/m if m>0 else np.nan
        out[f'{ad}_fiyat']=k[-1,4]/k[-1,1]-1; out[f'{ad}_mum']=pd.Timestamp(k[-1,0],unit='ms').strftime('%d.%m %H:%M')
    q24=hk[-24:,5].sum(); q4=hk[-4:,5].sum()
    out['h24_kat']=q24/med[-1] if med[-1]>0 else np.nan          # son 24s hacim / 20g gunluk medyan
    out['f24']=fiyat/hk[-25,4]-1
    a=ARZ.get(sym)
    out['mcap_M']=fiyat*a/1e6 if a else np.nan
    out['hacim24_mcap']=q24/(fiyat*a) if a else np.nan
    out['hacim4s_mcap']=q4/(fiyat*a) if a else np.nan
    out['boga']=bool(out['dip_kat']<=1.3 and out['max5']>=3 and out['max5_fiyat']>-0.10)
    vm=out['hacim24_mcap']
    out['tepe']=bool(out['dip_kat']>2 and ((vm==vm and vm>=0.20) or out['h24_kat']>=30 or out['f24']>0.40))
    return out
def main():
    A=pd.read_csv('arz_2211.csv'); ARZ.update(dict(zip(A.sym,A.arz)))
    ex=requests.get(HOST+'/api/v3/exchangeInfo',timeout=60).json()
    S=[s['symbol'] for s in ex['symbols'] if s['quoteAsset']=='USDT' and s['status']=='TRADING' and s['symbol'] not in BAD
       and not s.get('isTokenizedStock',False) and s['baseAsset'] not in ('USDC','FDUSD','TUSD','USDP','EUR','BUSD','USDE','XUSD','USD1','RLUSD','BFUSD','AEUR','EURI','PAXG','WBTC','WBETH','BNSOL')]
    with ThreadPoolExecutor(12) as e: R=pd.DataFrame([x for x in e.map(isle,S) if x])
    R=R[~(R.sym.str.endswith('B')&R.mcap_M.isna()&(R.sym.str.len()>=4))]   # tokenize hisseler
    R.to_csv('hacim_ajani_tarama.csv',index=False)
    zaman=pd.Timestamp.now('UTC').strftime('%d.%m.%Y %H:%M UTC')
    L=[f'HACIM AJANI {zaman} - {len(R)} coin tarandi. Bilgi amacli, emir yok.','']
    B=R[R.boga].copy(); B['zayif']=(B.max5>=30)|(B.max5_taker>0.60)
    B=B.sort_values(['zayif','max5'],ascending=[True,False])
    L.append(f'## BOGA HACMI ({len(B)}): 2y dip<=1.3x + 5 gunde gunluk hacim>=3x + o gun dusus yok. Test 2025-26: 30g +%20 once %49, -%30 once %15.')
    for _,x in B.iterrows():
        mc=f"24s hacim/mcap %{x.hacim24_mcap*100:.0f}" if x.mcap_M==x.mcap_M else 'mcap yok'
        nt=' [ZAYIF: '+('hacim>=30x ' if x.max5>=30 else '')+('taker>%60' if x.max5_taker>0.60 else '')+']' if x.zayif else ''
        L.append(f"  {x.sym:9s} {x.fiyat:.6g} dip x{x.dip_kat:.2f} | hacim x{x.max5:.1f} {x.max5_gun} fiyat {x.max5_fiyat:+.0%} taker %{x.max5_taker*100:.0f} ardisik {x.ardisik} | 4s x{x['4s_hacim']:.1f} | {mc}{nt}")
    T=R[R.tepe].sort_values('hacim24_mcap',ascending=False)
    L.append('')
    L.append(f'## TEPE RISKI ({len(T)}): dipten >2x uzak + 24s hacim/mcap>=%20 veya 24s hacim>=30x veya 24s fiyat>+%40. Test 2025-26: 5 gunde -%7 once %69 (taban %54).')
    for _,x in T.iterrows():
        mc=f"hacim/mcap %{x.hacim24_mcap*100:.0f}" if x.mcap_M==x.mcap_M else 'mcap yok'
        L.append(f"  {x.sym:9s} {x.fiyat:.6g} dip x{x.dip_kat:.1f} | 24s fiyat {x.f24:+.0%} | 24s hacim x{x.h24_kat:.1f} | {mc} | mcap {x.mcap_M:.0f}M")
    open('hacim_ajani_tarama.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
