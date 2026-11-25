# TEK SEFERLIK ANALIZ: Uludag 19.10.2025 notlari - VIX filtresi ve aylik SAR maliyet tavani
import numpy as np, pandas as pd
from cikis_motor import donem
def vix_yukle(p='vix.csv'):
    v=pd.read_csv(p,parse_dates=['DATE']).set_index('DATE').CLOSE.sort_index(); return v
def calis(st,B,bpd,ayarlar,vix,sym=''):
    bar=pd.Timedelta(hours=24/bpd); h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=int(213*bpd)
    SD=np.array([v for _,v in st._sar6(h,l,c)]); tamalt=np.all(SD<c,axis=0); smax=np.nanmax(SD,axis=0)
    Mo=donem(B,'M',bar)
    if len(Mo)<3: return []
    SM=np.array([v for _,v in st._sar6(*(Mo[x].values.astype(float) for x in ('high','low','close')))])
    mpos=np.searchsorted(Mo.son.values,np.arange(n))        # bar -> icinde bulundugu ay (o ayin SAR degeri ay basinda bilinir)
    vv=vix.reindex(pd.DatetimeIndex(B.index.normalize()).unique()).ffill() if False else None
    vd=vix.asof(B.index.normalize()); vd=pd.Series(vd.values if hasattr(vd,'values') else vd,index=B.index)
    v20=vix.shift(20).asof(B.index.normalize()); v20=pd.Series(v20.values if hasattr(v20,'values') else v20,index=B.index)
    R=[]
    for ad,kod,lens,pen in ayarlar:
        if kod is None: P=B.copy(); P['son']=np.arange(n)
        else: P=donem(B,kod,bar)
        ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); si=P.son.values.astype(int)
        if len(P)<min(lens)+2: continue
        SP=SD if kod is None else np.array([v for _,v in st._sar6(ph,pl,pc)])
        for ln in lens:
            if len(P)<ln+2: continue
            _,_,up,dn=st.lrc(ph,pl,ln)
            for j in up[up>=ln]:
                di=int(si[j]); bit=di+W7
                if bit>=n: continue
                kombi=(not ((dn<j)&(dn>=j-pen)).any()) and (SP[:,j]<pc[j]).sum()==0 and pc[j]/pl[max(0,j-20):j+1].min()<1.7
                k=None; stt=0
                for q in range(di,bit):
                    if stt==0:
                        if tamalt[q]: stt=1
                    elif l[q]<=smax[q]: stt=0
                    elif stt==1:
                        if c[q]<c[q-1]: stt=2
                    elif c[q]>c[q-1]: k=q; break
                if k is None: continue
                fy=c[k]; hh,cc=h[k+1:bit+1],c[k+1:bit+1]; L=len(cc)
                if L<2: continue
                ilk=lambda m_:(np.where(m_)[0][0] if m_.any() else 10**9)
                t50=ilk(hh>=fy*1.5); t30=ilk(hh>=fy*1.3); pk=np.maximum.accumulate(hh)
                def yarim(X,tx):
                    if tx<10**9:
                        w=np.where(cc[tx:]<pk[tx:]*0.65)[0]; r2=cc[tx+w[0]]/fy-1 if len(w) else cc[-1]/fy-1; return 0.5*X+0.5*r2
                    tp=ilk(cc<pk*0.65); return cc[tp]/fy-1 if tp<10**9 else cc[-1]/fy-1
                ust=SM[:,mpos[k]]; ust=np.sort(ust[ust>fy])
                if len(ust)>=2: tav=ust[-2]; durum='hedef tavanin ALTINDA' if fy*1.5<tav else 'hedef tavanin USTUNDE'; kirdi=bool((hh>=tav).any())
                elif len(ust)==1: tav=ust[0]; durum='ustte tek aylik SAR'; kirdi=bool((hh>=tav).any())
                else: tav=np.nan; durum='ustte aylik SAR yok'; kirdi=np.nan
                R.append(dict(sym=sym,sinyal=f'{ad} LRC{ln}',kombi=kombi,vix=vd.iloc[k],vix20=v20.iloc[k],durum=durum,kirdi=kirdi,
                              ok50=t50<10**9,r_h50=0.5 if t50<10**9 else cc[-1]/fy-1,r_y30=yarim(0.3,t30),r_y50=yarim(0.5,t50),tarih=B.index[k]))
    return R
def rapor(R,baslik):
    R=pd.DataFrame(R); R=R[R.tarih>='2018-01-01']
    R['vix_grup']=pd.cut(R.vix,[0,15,20,30,200],labels=['VIX <15','VIX 15-20','VIX 20-30','VIX >30'],right=False)
    R['vix_yon']=np.where(R.vix>R.vix20,'VIX yukseliyor (20g)','VIX dusuyor (20g)')
    S=[baslik,'Giris: Uludag geri cekilme. +%50 = 7 ayda gorme orani. Getiriler: h50=+%50 hedef stopsuz, y30=yarisi +%30 kalan tepeden -%35, y50=yarisi +%50 kalan tepeden -%35.',
       'Tavan = giriste fiyatin ustundeki en yuksek iki aylik SAR\'in alttaki (yorum). kirdi = 7 ayda fiyat tavani gordu mu.']
    def sat(x): return f"n={len(x):4d} | +%50 %{x.ok50.mean()*100:3.0f} | ort h50 %{x.r_h50.mean()*100:5.1f} y30 %{x.r_y30.mean()*100:5.1f} y50 %{x.r_y50.mean()*100:5.1f} | med y30 %{x.r_y30.median()*100:4.0f}"
    for sg,x in R.groupby('sinyal'):
        for etk,y in (('TUMU',x),('KOMBI',x[x.kombi])):
            if len(y)<5: continue
            S.append(f'\n=== {sg} | {etk} | {sat(y)}')
            for g,z in y.groupby('vix_grup',observed=True): S.append(f'  {g:24s} {sat(z)}')
            for g,z in y.groupby('vix_yon'): S.append(f'  {g:24s} {sat(z)}')
            for g,z in y.groupby('durum'): S.append(f"  {g:24s} {sat(z)} | tavani gordu %{pd.to_numeric(z.kirdi).mean()*100:3.0f}")
    return '\n'.join(S)
