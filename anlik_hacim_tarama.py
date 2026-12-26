# TEK SEFERLIK ANLIK TARAMA (07.12.2026 kullanici istegi). Bilgi amacli, emir yok.
# Tum aktif USDT spot coinleri: gunluk (730 gun), 4 saatlik ve 1 saatlik SON KAPANAN mumlar.
# Kural (07.12 testi): 2 yil dibinin <=1.3 kati + son 5 gunde gunluk hacim >= 3x (20 gun medyani) + o hacim gunu sert dusus (-%10 alti) degil.
# Ek: son kapanan 4s ve 1s mumda hacim kati (coinin kendi son 20 gunluk ayni periyot medyanina gore) ve fiyat degisimi;
#     marketcap = fiyat x 22.11.2026 dolasimdaki arz (yaklasik); son 24 saat hacmi / mcap ve son 4s hacmi / mcap.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from haftalik_tarama import BAD
HOST='https://data-api.binance.vision'
def kl(sym,iv,lim):
    for den in range(5):
        try:
            r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval=iv,limit=lim),timeout=30)
            if r.status_code==200: return np.array([[x[0],float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),x[6]] for x in r.json()],dtype=float)
            if r.status_code==400: return None
        except Exception: pass
        time.sleep(2)
    return None
ARZ={}
def isle(sym):
    now=time.time()*1000
    d=kl(sym,'1d',740); h4=kl(sym,'4h',130); h1=kl(sym,'1h',500)
    if d is None or len(d)<60 or h4 is None or h1 is None or len(h1)<100: return None
    def kapali(k): return k[k[:,6]<now]                      # sadece KAPANMIS mumlar
    dk=kapali(d); acik=d[-1] if d[-1,6]>=now else None
    c=dk[:,4]; q=dk[:,5]; med=pd.Series(q).rolling(20,min_periods=10).median().shift(1).values; vr=q/med
    r=np.r_[np.nan,c[1:]/c[:-1]-1]
    dip=min(dk[-730:,3].min(), acik[3] if acik is not None else 1e18)
    fiyat=(acik[4] if acik is not None else c[-1])
    j=len(q)-5+int(np.nanargmax(vr[-5:]))
    out=dict(sym=sym[:-4],fiyat=fiyat,dip_kat=fiyat/dip,max5=vr[j],max5_gun=pd.Timestamp(dk[j,0],unit='ms').strftime('%d.%m'),max5_fiyat=r[j])
    for ad,k,n in (('4s',kapali(h4),120),('1s',kapali(h1),480)):
        qq=k[:,5]; m=np.median(qq[-n-1:-1]); out[f'{ad}_hacim']=qq[-1]/m if m>0 else np.nan
        out[f'{ad}_fiyat']=k[-1,4]/k[-1,1]-1; out[f'{ad}_mum']=pd.Timestamp(k[-1,0],unit='ms').strftime('%d.%m %H:%M')
    hk=kapali(h1); q24=hk[-24:,5].sum(); q4=hk[-4:,5].sum()
    a=ARZ.get(sym)
    out['mcap_M']=fiyat*a/1e6 if a else np.nan
    out['hacim24_mcap']=q24/(fiyat*a) if a else np.nan
    out['hacim4s_mcap']=q4/(fiyat*a) if a else np.nan
    out['kural']=bool(out['dip_kat']<=1.3 and out['max5']>=3 and out['max5_fiyat']>-0.10)
    return out
def main():
    A=pd.read_csv('arz_2211.csv'); ARZ.update(dict(zip(A.sym,A.arz)))
    ex=requests.get(HOST+'/api/v3/exchangeInfo',timeout=60).json()
    S=[s['symbol'] for s in ex['symbols'] if s['quoteAsset']=='USDT' and s['status']=='TRADING' and s['symbol'] not in BAD
       and not s.get('isTokenizedStock',False) and not (s['baseAsset'].endswith('B') and s['baseAsset'][:-1].isupper() and s['baseAsset'] in __import__('builtins').globals().get('_HISSE',set())) and s['baseAsset'] not in ('USDC','FDUSD','TUSD','USDP','EUR','BUSD','USDE','XUSD','USD1','RLUSD','BFUSD','AEUR','EURI','PAXG','WBTC','WBETH','BNSOL')]
    with ThreadPoolExecutor(12) as e: R=pd.DataFrame([x for x in e.map(isle,S) if x])
    R=R[~(R.sym.str.endswith('B')&R.mcap_M.isna()&(R.sym.str.len()>=4))]   # tokenize hisse senetleri (ASMLB, AMZNB vb.) cikar
    R.to_csv('anlik_hacim_tarama.csv',index=False)
    zaman=pd.Timestamp.now('UTC').strftime('%d.%m.%Y %H:%M UTC')
    L=[f'ANLIK HACIM TARAMASI {zaman} - {len(R)} coin. Bilgi amacli, emir yok.',
       'Kural (07.12 testi): 2y dip<=1.3x + son 5 kapanmis gunde gunluk hacim>=3x + o gun sert dusus degil. 4s/1s = SON KAPANAN mum; hacim kati coinin kendi medyanina gore.',
       'mcap = fiyat x 22.11 arzi (yaklasik). 24s hacim/mcap: Binance spot. Test (06.12): 1 dakikada mcap %5+ hacim sonrasi fiyat cogunlukla dustu (tepe isareti).','']
    def yaz(X,bas):
        L.append(bas)
        for _,x in X.iterrows():
            mc=f"mcap {x.mcap_M:.1f}M, 24s hacim/mcap %{x.hacim24_mcap*100:.0f}, 4s %{x.hacim4s_mcap*100:.1f}" if x.mcap_M==x.mcap_M else 'mcap yok'
            L.append(f"  {x.sym:10s} {x.fiyat:.6g} | dip x{x.dip_kat:.2f} | gunluk hacim zirvesi x{x.max5:.1f} ({x.max5_gun}, fiyat {x.max5_fiyat:+.1%}) | 4s ({x['4s_mum']}) hacim x{x['4s_hacim']:.1f} fiyat {x['4s_fiyat']:+.1%} | 1s ({x['1s_mum']}) hacim x{x['1s_hacim']:.1f} fiyat {x['1s_fiyat']:+.1%} | {mc}")
    K=R[R.kural]
    yaz(K[(K['4s_hacim']>=3)|(K['1s_hacim']>=3)].sort_values('4s_hacim',ascending=False),f'##### KURALA UYAN + SON 4s/1s MUMDA HACIM >=3x ({((K["4s_hacim"]>=3)|(K["1s_hacim"]>=3)).sum()}) #####')
    yaz(K[(K['4s_hacim']<3)&(K['1s_hacim']<3)].sort_values('max5',ascending=False).head(30),f'\n##### KURALA UYAN, SON 4s/1s SAKIN (ilk 30 / {((K["4s_hacim"]<3)&(K["1s_hacim"]<3)).sum()}) #####')
    yaz(R[~R.kural&((R['4s_hacim']>=5)|(R['1s_hacim']>=5))].sort_values('4s_hacim',ascending=False).head(20),'\n##### KURAL DISI (dipten uzak vb.) AMA SON 4s/1s HACIM >=5x (ilk 20) #####')
    open('anlik_hacim_tarama.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
if __name__=='__main__': main()
