# TEK SEFERLIK ANALIZ: kesisme + Uludag kombi + giris (1 kesisme kapanisi / 5 Uludag geri cekilme) + cikis kurallari, 7 aylik pencere
import numpy as np, pandas as pd
AGG={'high':'max','low':'min','close':'last'}
def donem(B,kod,bar):
    key=B.index.to_period(kod)
    P=B.groupby(key).agg(AGG); P['son']=pd.Series(np.arange(len(B)),index=B.index).groupby(key).max().values
    tam=(P.index.to_timestamp(how='end')<=B.index[-1]+bar)
    return P[tam]
def calis(st,B,bpd,ayarlar,sym=''):
    bar=pd.Timedelta(hours=24/bpd)
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=213*bpd
    SD=np.array([v for _,v in st._sar6(h,l,c)]); tamalt=np.all(SD<c,axis=0); tamust=np.all(SD>c,axis=0); smax=np.nanmax(SD,axis=0)
    Wk=donem(B,'W-SUN',bar); SW=np.array([v for _,v in st._sar6(*(Wk[x].values.astype(float) for x in ('high','low','close')))])
    wpos=np.searchsorted(Wk.son.values,np.arange(n))          # her bar icin icinde bulundugu hafta
    R=[]
    for ad,kod,lens,pen in ayarlar:
        if kod is None: P=B.copy(); P['son']=np.arange(n)
        else: P=donem(B,kod,bar)
        ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); son_i=P.son.values.astype(int)
        if len(P)<min(lens)+2: continue
        SP=SD if kod is None else np.array([v for _,v in st._sar6(ph,pl,pc)])
        for ln in lens:
            if len(P)<ln+2: continue
            _,_,up,dn=st.lrc(ph,pl,ln)
            for j in up[up>=ln]:
                di=int(son_i[j]); bit=di+W7
                if bit>=n: continue
                kombi=(not ((dn<j)&(dn>=j-pen)).any()) and (SP[:,j]<pc[j]).sum()==0 and pc[j]/pl[max(0,j-20):j+1].min()<1.7
                # mum yarisi hedefi: kesismeden onceki 1 yilin tepesi ile o tepeden sonraki dip ortasi
                a=max(0,di-365*bpd); tp=a+int(np.argmax(h[a:di+1])); dp=l[tp:di+1].min(); yari=(h[tp]+dp)/2
                yesil=[int(son_i[d]) for d in dn if d>j]
                gir={'1 Kesisme kapanisi':di}
                stt=0
                for k in range(di,bit):
                    if stt==0:
                        if tamalt[k]: stt=1
                    elif l[k]<=smax[k]: stt=0
                    elif stt==1:
                        if c[k]<c[k-1]: stt=2
                    elif c[k]>c[k-1]: gir['5 Uludag geri cekilme']=k; break
                for gad in ('1 Kesisme kapanisi','5 Uludag geri cekilme'):
                    rec=dict(sym=sym,sinyal=f'{ad} LRC{ln}',kombi=kombi,giris=gad)
                    if gad not in gir: R.append(dict(rec,cikis='-',var=False)); continue
                    k=gir[gad]; fy=c[k]
                    if k+1>bit: R.append(dict(rec,cikis='-',var=False)); continue
                    hh,ll,cc=h[k+1:bit+1],l[k+1:bit+1],c[k+1:bit+1]
                    def kay(cad,idx,px,hedef=True):
                        R.append(dict(rec,cikis=cad,var=True,getiri=px/fy-1,gun=(idx+1)/bpd,dd=ll[:idx+1].min()/fy-1,hedef=hedef))
                    kay('0 Tepe (teorik)',int(np.argmax(hh)),hh.max())
                    kay('6 Pencere sonu (7 ay tut)',len(cc)-1,cc[-1])
                    ws=SW[:,wpos[k]]; ws=ws[ws>fy]
                    if len(ws):
                        t=np.where(hh>=ws.min())[0]; kay('1 Haftalik SAR hedefi',*( (int(t[0]),ws.min()) if len(t) else (len(cc)-1,cc[-1]) ),hedef=bool(len(t)))
                    else: kay('1 Haftalik SAR hedefi',len(cc)-1,cc[-1],hedef=False)
                    if yari>fy:
                        t=np.where(hh>=yari)[0]; kay('2 Mum yarisi hedefi',*( (int(t[0]),yari) if len(t) else (len(cc)-1,cc[-1]) ),hedef=bool(len(t)))
                    else: kay('2 Mum yarisi hedefi',len(cc)-1,cc[-1],hedef=False)
                    y=[d for d in yesil if k<d<=bit]
                    kay('3 Kesisme yesile donunce',*((y[0]-k-1,c[y[0]]) if y else (len(cc)-1,cc[-1])),hedef=bool(y))
                    t=np.where(tamust[k+1:bit+1])[0]
                    kay('4 Gunluk/alt TF 6 SAR uste donunce',*((int(t[0]),cc[int(t[0])]) if len(t) else (len(cc)-1,cc[-1])),hedef=bool(len(t)))
    return R
def rapor(R,baslik):
    R=pd.DataFrame(R); S=[baslik,'Getiri = cikis fiyati / giris fiyati (tepe teorik). hedef% = kural 7 ay icinde tetiklendi (yoksa 7. ay sonunda satildi)']
    for sg,x in R.groupby('sinyal'):
        for etk,y in (('TUMU',x),('KOMBI',x[x.kombi])):
            for gad,z in y.groupby('giris'):
                kc=z[z.cikis=='-']; v=z[z['var']]
                S.append(f'\n=== {sg} | {etk} | giris: {gad} | kesisme n={v[v.cikis.str.startswith("0")].shape[0]} kacan={len(kc)}')
                for cad,q in v.groupby('cikis'):
                    g=q.getiri
                    S.append(f'{cad:36s} medyan %{g.median()*100:5.0f} ort %{g.mean()*100:5.0f} | kar %{(g>0).mean()*100:3.0f} %50+ %{(g>=.5).mean()*100:3.0f} %100+ %{(g>=1).mean()*100:3.0f} | zarar %30+ %{(g<=-.3).mean()*100:3.0f} | sure med {q.gun.median():4.0f}g | hedef %{q.hedef.mean()*100:3.0f}')
    return '\n'.join(S)
