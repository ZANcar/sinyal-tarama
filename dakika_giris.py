# TEK SEFERLIK ANALIZ (03.12.2026): Uludag tablosu "LRC 2D 3D 4D 5D" = 2/3/4/5 DAKIKA. Sinyal (kombi / erken uyari / 2G HY) geldikten sonra
# 3 gun icinde n-dakikalik LRC300 turuncu kesismesini bekleyip girmek, sinyal aninda girmekten iyi mi? Cikis E kurali (once dakika yolu, sonra gunluk).
import requests, time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st
HOST='https://data-api.binance.vision'
S=pd.read_csv('dakika_sinyal.csv',parse_dates=['t'])
def kl(sym,iv,bas,son):
    out=[]; b=int(bas.timestamp()*1000); e=int(son.timestamp()*1000)
    while b<e:
        for d in range(4):
            try:
                r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval=iv,limit=1000,startTime=b,endTime=e),timeout=30)
                if r.status_code==200: break
            except Exception: pass
            time.sleep(2)
        else: return None
        k=r.json()
        if not k: break
        out+=k; b=k[-1][0]+1
        if len(k)<1000: break
    return np.array([[float(x[0]),float(x[2]),float(x[3]),float(x[4])] for x in out]) if out else None
def E(h,l,c,k,fy=None):
    fy=c[k] if fy is None else fy; st_=fy*0.5; kor=False
    for i in range(k+1,len(c)):
        if kor: st_=max(st_,fy)
        if l[i]<=st_: return st_/fy-1
        if h[i]>=fy*1.5: return 0.5
        if h[i]>=fy*1.2: kor=True
    return np.nan
def isle(row):
    t0=row.t; m=kl(row.sym,'1m',t0-pd.Timedelta(hours=26),t0+pd.Timedelta(days=3))
    gun=kl(row.sym,'1d',t0-pd.Timedelta(days=2),pd.Timestamp(time.time(),unit='s'))
    if m is None or gun is None or len(m)<2000: return None
    M=pd.DataFrame(m[:,1:],columns=['high','low','close'],index=pd.to_datetime(m[:,0],unit='ms'))
    G=pd.DataFrame(gun[:,1:],columns=['high','low','close'],index=pd.to_datetime(gun[:,0],unit='ms'))
    def yol(t_giris,fy):      # girisinden sonra: dakika yolu pencere sonuna kadar, sonra gunluk
        a=M[M.index>t_giris]; b=G[G.index>=a.index[-1].floor('D')+pd.Timedelta(days=1)] if len(a) else G[G.index>t_giris]
        h=np.r_[fy,a.high.values,b.high.values]; l=np.r_[fy,a.low.values,b.low.values]; c=np.r_[fy,a.close.values,b.close.values]
        return E(h,l,c,0,fy)
    i0=M.index.searchsorted(t0)-1
    if i0<0: return None
    fy0=M.close.iloc[i0]; d=dict(sym=row.sym,set=row.set,t=t0,E_sinyal=yol(M.index[i0],fy0))
    for n in (2,3,4,5):
        P=M.resample(f'{n}min').agg({'high':'max','low':'min','close':'last'}).dropna()
        hi,lo,up,dn=st.lrc(P.high.values,P.low.values,300)
        bas=P.index.searchsorted(t0)
        cand=[int(j) for j in np.sort(np.r_[up,dn]) if j>=bas and j>=300]
        if cand:
            j=cand[0]; tg=P.index[j]+pd.Timedelta(minutes=n); fy=P.close.iloc[j]
            d[f'E_{n}dk']=yol(tg,fy); d[f'bekle_{n}dk_saat']=(tg-t0).total_seconds()/3600; d[f'fark_{n}dk']=fy/fy0-1
        else: d[f'E_{n}dk']=np.nan; d[f'bekle_{n}dk_saat']=np.nan; d[f'fark_{n}dk']=np.nan
    return d
with ThreadPoolExecutor(8) as ex: R=pd.DataFrame([x for x in ex.map(isle,S.itertuples()) if x])
R.to_csv('dakika_giris.csv.gz',index=False)
def sat(p,ad,n_tum):
    return f"{ad:22s} islem {p.notna().sum():4d}/{n_tum} | poz {(p>0).sum():4d} neg {(p<0).sum():4d} basabas {(p==0).sum():4d} | TOPLAM {p.sum():+7.1f} | islem basi %{p.mean()*100:+5.1f}"
out=['DAKIKA LRC300 KESISME (RENK AYRIMI YOK) ILE GIRIS ZAMANLAMASI (sinyalden sonra 3 gun icinde ilk kesisme, turuncu veya yesil). Ayni sinyaller, E kurali, komisyon yok.',
     'Not: kesisme olmayan sinyalde islem yok (sayilmaz). "fark" = giris fiyati / sinyal anindaki fiyat.']
for s_ in ('kombi','erken','2G'):
    x=R[R.set==s_]; out.append(f'\n== {s_} ({len(x)} sinyal) ==')
    out.append(sat(x.E_sinyal,'Sinyal aninda giris',len(x)))
    for n in (2,3,4,5):
        c=f'E_{n}dk'; out.append(sat(x[c],f'{n}dk kesisme bekle',len(x))+f" | bekleme med {x[f'bekle_{n}dk_saat'].median():.1f}s | fiyat farki med %{x[f'fark_{n}dk'].median()*100:+.1f}")
        y=x[x[c].notna()]; out.append(sat(y.E_sinyal,f'  ayni sinyaller, aninda',len(y)))
open('dakika_giris_sonuc.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out))
