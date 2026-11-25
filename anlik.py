# BILGI: anlik giris durumu (tek seferlik kontrol) - kesisme TF kendi SAR'lari ile Uludag geri cekilme
import numpy as np, pandas as pd
from cikis_motor import donem
def durum(st,B,bpd,ayarlar,sym=''):
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=int(213*bpd); bar=pd.Timedelta(hours=24/bpd); S=[]
    for ad,kod,lens,pen in ayarlar:
        if kod is None: P=B.copy(); P['son']=np.arange(n); T=(h,l,c)
        else: P=donem(B,kod,bar); T=(h,l,c)
        ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); si=P.son.values.astype(int)
        SP=np.array([v for _,v in st._sar6(ph,pl,pc)])
        TS=np.array([v for _,v in st._sar6(*T)]); tamalt=np.all(TS<c,axis=0); smax=np.nanmax(TS,axis=0)
        for ln in lens:
            if len(P)<ln+2: continue
            _,_,up,dn=st.lrc(ph,pl,ln); up=up[up>=ln]
            if not len(up): continue
            j=int(up[-1]); di=int(si[j])
            if n-1-di>W7 or (dn>j).any(): continue
            kombi=(not ((dn<j)&(dn>=j-pen)).any()) and (SP[:,j]<pc[j]).sum()==0 and pc[j]/pl[max(0,j-20):j+1].min()<1.7
            stt=0; gir=None; tet=False
            for k in range(di,n):
                if stt==0:
                    if tamalt[k]: stt=1; tet=True
                elif l[k]<=smax[k]: stt=0
                elif stt==1:
                    if c[k]<c[k-1]: stt=2
                elif c[k]>c[k-1]: gir=k; break
            S.append(dict(coin=sym[:-4],sinyal=f'{ad} LRC{ln}',kombi=kombi,kesisme=B.index[di],k_fiyat=c[di],fiyat=c[-1],
                          giris=B.index[gir] if gir is not None else None,g_fiyat=c[gir] if gir is not None else np.nan,
                          giris_bar_once=(n-1-gir) if gir is not None else None,durum_kod=stt,tetik_var=tet,
                          tepe=h[gir+1:].max()/c[gir]-1 if gir is not None and gir+1<n else 0.0))
    return S
