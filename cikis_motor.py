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

# ---- sabit kar hedefi + stop testi (kisa vade) ----
HEDEF=(0.2,0.3,0.5,1.0); STOP=(0.1,0.2,0.3,None)
def calis_sabit(st,B,bpd,ayarlar,sym=''):
    bar=pd.Timedelta(hours=24/bpd)
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=213*bpd
    SD=np.array([v for _,v in st._sar6(h,l,c)]); tamalt=np.all(SD<c,axis=0); smax=np.nanmax(SD,axis=0)
    R=[]
    for ad,kod,lens,pen in ayarlar:
        if kod is None: P=B.copy(); P['son']=np.arange(n)
        else: P=donem(B,kod,bar)
        ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); son_i=P.son.values.astype(int)
        SP=SD if kod is None else np.array([v for _,v in st._sar6(ph,pl,pc)])
        for ln in lens:
            if len(P)<ln+2: continue
            _,_,up,dn=st.lrc(ph,pl,ln)
            for j in up[up>=ln]:
                di=int(son_i[j]); bit=di+W7
                if bit>=n: continue
                kombi=(not ((dn<j)&(dn>=j-pen)).any()) and (SP[:,j]<pc[j]).sum()==0 and pc[j]/pl[max(0,j-20):j+1].min()<1.7
                gir={'1 Kesisme kapanisi':di}; stt=0
                for k in range(di,bit):
                    if stt==0:
                        if tamalt[k]: stt=1
                    elif l[k]<=smax[k]: stt=0
                    elif stt==1:
                        if c[k]<c[k-1]: stt=2
                    elif c[k]>c[k-1]: gir['5 Uludag geri cekilme']=k; break
                for gad,k in gir.items():
                    if k+1>bit: continue
                    fy=c[k]; hh,ll,cc=h[k+1:bit+1],l[k+1:bit+1],c[k+1:bit+1]
                    for T in HEDEF:
                        th=np.where(hh>=fy*(1+T))[0]; ti=th[0] if len(th) else 10**9
                        for S in STOP:
                            sl=np.where(ll<=fy*(1-S))[0] if S else []; si=sl[0] if len(sl) else 10**9
                            if si<=ti and si<10**9: g,t,s='stop',si,-S
                            elif ti<10**9: g,t,s='hedef',ti,T
                            else: g,t,s='sure',len(cc)-1,cc[-1]/fy-1
                            R.append((sym,f'{ad} LRC{ln}',kombi,gad,T,S if S else 0,g,s,(t+1)/bpd))
    return R
def rapor_sabit(R,baslik):
    R=pd.DataFrame(R,columns=['sym','sinyal','kombi','giris','hedef','stop','sonuc','getiri','gun'])
    S=[baslik,'Ayni mumda hem hedef hem stop -> stop sayildi. Ne hedef ne stop 7 ay icinde gelmezse 7. ay kapanisinda satildi.',
       'ort = islem basina ortalama getiri (beklenen deger), hedef% = hedefe ulasan, stop% = stopla cikan, sure = medyan gun']
    for (sg,gad),x in R.groupby(['sinyal','giris']):
        for etk,y in (('TUMU',x),('KOMBI',x[x.kombi])):
            S.append(f'\n=== {sg} | {etk} | giris: {gad} | n={len(y)//(len(HEDEF)*len(STOP))}')
            for (T,Sp),z in y.groupby(['hedef','stop']):
                S.append(f"hedef +%{T*100:3.0f} stop {'-%'+str(int(Sp*100)) if Sp else 'yok':5s} | ort %{z.getiri.mean()*100:5.1f} medyan %{z.getiri.median()*100:5.0f} | hedef %{(z.sonuc=='hedef').mean()*100:3.0f} stop %{(z.sonuc=='stop').mean()*100:3.0f} sure-sonu %{(z.sonuc=='sure').mean()*100:3.0f} | sure {z.gun.median():4.0f}g")
    return '\n'.join(S)

# ---- iz suren stop: kesisme TF'sinde her yukselen mumun (kapanis > onceki kapanis) dip-tepe ortasi; alt TF kapanisi altina inerse cik ----
def donem2(B,kod,bar):
    if kod in ('4h','D'):
        key=B.index.floor('4h' if kod=='4h' else 'D')
        P=B.groupby(key).agg(AGG); P['son']=pd.Series(np.arange(len(B)),index=B.index).groupby(key).max().values
        tam=(P.index+pd.Timedelta(kod if kod=='4h' else '1D'))<=B.index[-1]+bar
        return P[tam]
    return donem(B,kod,bar)
def calis_iz(st,B,bpd,ayarlar,sym=''):
    # B: takip (alt) zaman dilimi. ayarlar: (ad, kod, lens, pen, bar_gun) ; tetik SAR'lari: W/M icin B (gunluk), D/4h icin kesisme TF'si
    bar=pd.Timedelta(hours=24/bpd)
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=int(213*bpd)
    R=[]
    for ad,kod,lens,pen in ayarlar:
        P=donem2(B,kod,bar)
        ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); son_i=P.son.values.astype(int)
        if len(P)<min(lens)+2: continue
        SP=np.array([v for _,v in st._sar6(ph,pl,pc)])
        if kod in ('W-SUN','M'): T_h,T_l,T_c,T_son=h,l,c,np.arange(n); TS=np.array([v for _,v in st._sar6(h,l,c)])
        else: T_h,T_l,T_c,T_son=ph,pl,pc,son_i; TS=SP
        tamalt=np.all(TS<T_c,axis=0); smax=np.nanmax(TS,axis=0); Tpos=np.searchsorted(T_son,np.arange(n))
        yuk=np.r_[False,pc[1:]>pc[:-1]]; orta=(ph+pl)/2
        for ln in lens:
            if len(P)<ln+2: continue
            _,_,up,dn=st.lrc(ph,pl,ln)
            for j in up[up>=ln]:
                di=int(son_i[j]); bit=di+W7
                if bit>=n: continue
                kombi=(not ((dn<j)&(dn>=j-pen)).any()) and (SP[:,j]<pc[j]).sum()==0 and pc[j]/pl[max(0,j-20):j+1].min()<1.7
                gir={'1 Kesisme kapanisi':di}; stt=0; t0=Tpos[di]
                for q in range(t0,len(T_c)):
                    if T_son[q]>bit: break
                    if stt==0:
                        if tamalt[q]: stt=1
                    elif T_l[q]<=smax[q]: stt=0
                    elif stt==1:
                        if T_c[q]<T_c[q-1]: stt=2
                    elif T_c[q]>T_c[q-1]: gir['5 Uludag geri cekilme']=int(T_son[q]); break
                for gad,k in gir.items():
                    if k+1>bit: continue
                    fy=c[k]; stp=np.full(bit+2-k,-np.inf)      # stp[i] -> B[k+i] icin gecerli stop
                    js=np.where(yuk&(son_i>=k)&(son_i<bit))[0]
                    for jj in js: stp[son_i[jj]+1-k]=max(stp[son_i[jj]+1-k],orta[jj])
                    stp=np.maximum.accumulate(stp)[1:bit+1-k]
                    cc,hh=c[k+1:bit+1],h[k+1:bit+1]
                    sx=np.where(cc<stp)[0]; ts=sx[0] if len(sx) else 10**9
                    tx=np.where(hh>=fy*1.5)[0]; tt=tx[0] if len(tx) else 10**9
                    for var,ttt in (('Hedefsiz',10**9),('+%50 hedef',tt)):
                        if ts<10**9 and ts<=ttt: s,g,t=cc[ts]/fy-1,'stop',ts
                        elif ttt<10**9: s,g,t=0.5,'hedef',ttt
                        else: s,g,t=cc[-1]/fy-1,'sure',len(cc)-1
                        R.append(dict(sym=sym,sinyal=f'{ad} LRC{ln}',kombi=kombi,giris=gad,var=var,sonuc=g,getiri=s,gun=(t+1)/bpd,
                                      stop_kurdu=bool(len(js))))
    return R
def rapor_iz(R,baslik):
    R=pd.DataFrame(R); S=[baslik,'Stop: kesisme TF\'sinde her yukselen mumun (kapanis>onceki kapanis) dip-tepe ortasi, sadece yukari; alt TF mumu altinda KAPANIRSA cikis (o kapanistan).',
       'Ayni alt TF mumunda hedef ve stop -> stop sayildi. 7 ayda ikisi de yoksa 7. ay kapanisinda satildi.']
    for (sg,gad),x in R.groupby(['sinyal','giris']):
        for etk,y in (('TUMU',x),('KOMBI',x[x.kombi])):
            S.append(f'\n=== {sg} | {etk} | giris: {gad} | n={len(y)//2}')
            for var,z in y.groupby('var'):
                g=z.getiri
                S.append(f"{var:11s} | ort %{g.mean()*100:5.1f} medyan %{g.median()*100:5.0f} | kar %{(g>0).mean()*100:3.0f} %50+ %{(g>=.5).mean()*100:3.0f} zarar %20+ %{(g<=-.2).mean()*100:3.0f} %30+ %{(g<=-.3).mean()*100:3.0f} | stop %{(z.sonuc=='stop').mean()*100:3.0f} hedef %{(z.sonuc=='hedef').mean()*100:3.0f} sure %{(z.sonuc=='sure').mean()*100:3.0f} | sure med {z.gun.median():4.0f}g")
    return '\n'.join(S)

# ---- stop varyasyonlari (v2) ----
def kurallar():
    K=[]
    for tip in ('orta','dip'):
        for esik in (0,0.10,0.20):
            for kon in ('alt','ust'): K.append(('mum',tip,esik,kon))
    for x in (0.25,0.35):
        for kon in ('alt','ust'): K.append(('tepe',x,None,kon))
    K.append(('atr',3,None,'ust')); K.append(('sar',None,None,'ust')); K.append(('yok',None,None,None))
    return K
def kad(r):
    if r[0]=='mum': return f"mum {r[1]} esik%{int(r[2]*100)} {r[3]}TF"
    if r[0]=='tepe': return f"tepeden -%{int(r[1]*100)} {r[3]}TF"
    if r[0]=='atr': return 'ATR x3 (kesisme TF)'
    if r[0]=='yok': return 'STOPSUZ (karsilastirma)'
    return 'PSAR donusu (kesisme TF)'
def calis_iz2(st,B,bpd,ayarlar,sym=''):
    bar=pd.Timedelta(hours=24/bpd)
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=int(213*bpd); K=kurallar()
    R=[]
    for ad,kod,lens,pen in ayarlar:
        P=donem2(B,kod,bar)
        ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); si=P.son.values.astype(int); m_=len(pc)
        if m_<min(lens)+2: continue
        SP=np.array([v for _,v in st._sar6(ph,pl,pc)])
        if kod in ('W-SUN','M'): T_l,T_c,T_son=l,c,np.arange(n); TS=np.array([v for _,v in st._sar6(h,l,c)])
        else: T_l,T_c,T_son=pl,pc,si; TS=SP
        tamalt=np.all(TS<T_c,axis=0); smax=np.nanmax(TS,axis=0); Tpos=np.searchsorted(T_son,np.arange(n))
        art=np.r_[0,pc[1:]/pc[:-1]-1]; orta=(ph+pl)/2
        tr=np.maximum(ph-pl,np.maximum(abs(ph-np.r_[pc[0],pc[:-1]]),abs(pl-np.r_[pc[0],pc[:-1]]))); atr=pd.Series(tr).rolling(14,min_periods=1).mean().values
        psar=SP[0]
        for ln in lens:
            if m_<ln+2: continue
            _,_,up,dn=st.lrc(ph,pl,ln)
            for j in up[up>=ln]:
                di=int(si[j]); bit=di+W7
                if bit>=n: continue
                kombi=(not ((dn<j)&(dn>=j-pen)).any()) and (SP[:,j]<pc[j]).sum()==0 and pc[j]/pl[max(0,j-20):j+1].min()<1.7
                gir={'1 Kesisme kapanisi':di}; stt=0
                for q in range(Tpos[di],len(T_c)):
                    if T_son[q]>bit: break
                    if stt==0:
                        if tamalt[q]: stt=1
                    elif T_l[q]<=smax[q]: stt=0
                    elif stt==1:
                        if T_c[q]<T_c[q-1]: stt=2
                    elif T_c[q]>T_c[q-1]: gir['5 Uludag geri cekilme']=int(T_son[q]); break
                for gad,k in gir.items():
                    if k+1>bit: continue
                    fy=c[k]; cc,hh=c[k+1:bit+1],h[k+1:bit+1]; L=len(cc)
                    tx=np.where(hh>=fy*1.5)[0]; tt=tx[0] if len(tx) else 10**9
                    J=np.where((si>=k)&(si<=bit))[0]               # girisle/sonra kapanan kesisme TF mumlari
                    Ju=J[si[J]>k]                                   # cikis kontrolu yapilabilecek kesisme TF kapanislari
                    peakB=np.maximum.accumulate(hh)
                    for r in K:
                        ex=10**9                                    # B icinde (k+1 tabanli) cikis indeksi
                        if r[0]=='mum':
                            lv=orta if r[1]=='orta' else pl
                            ok=J[(art[J]>r[2])&(art[J]>0)]
                            if r[3]=='alt':
                                stp=np.full(L+1,-np.inf)
                                for jj in ok:
                                    p=si[jj]-k                      # mum kapanisi B[k+p]; stop B[k+p+1]'den itibaren -> cc indeksi p
                                    if p<L: stp[p]=max(stp[p],lv[jj])
                                stp=np.maximum.accumulate(stp)[:L]; w=np.where(cc<stp)[0]; ex=w[0] if len(w) else ex
                            else:
                                cur=-np.inf; okset=set(ok.tolist())
                                for jj in J:
                                    if si[jj]>k and pc[jj]<cur: ex=si[jj]-k-1; break
                                    if jj in okset: cur=max(cur,lv[jj])
                        elif r[0]=='tepe':
                            if r[3]=='alt':
                                w=np.where(cc<peakB*(1-r[1]))[0]; ex=w[0] if len(w) else ex
                            else:
                                for jj in Ju:
                                    if pc[jj]<peakB[si[jj]-k-1]*(1-r[1]): ex=si[jj]-k-1; break
                        elif r[0]=='atr':
                            for jj in Ju:
                                if pc[jj]<peakB[si[jj]-k-1-0]-3*atr[jj-1]: ex=si[jj]-k-1; break
                        elif r[0]=='sar':
                            alt=False
                            for jj in Ju:
                                if psar[jj]<pc[jj]: alt=True
                                elif alt and psar[jj]>pc[jj]: ex=si[jj]-k-1; break
                        for var,ttt in (('Hedefsiz',10**9),('+%50',tt)):
                            if ex<10**9 and ex<=ttt: s,t=cc[ex]/fy-1,ex
                            elif ttt<10**9: s,t=0.5,ttt
                            else: s,t=cc[-1]/fy-1,L-1
                            R.append((sym,f'{ad} LRC{ln}',kombi,gad,kad(r),var,s,(t+1)/bpd))
    return R
def rapor_iz2(R,baslik):
    R=pd.DataFrame(R,columns=['sym','sinyal','kombi','giris','kural','var','getiri','gun'])
    S=[baslik,"altTF = alt zaman dilimi kapanisi ile kontrol, ustTF = kesisme zaman dilimi kapanisi ile. esik = sadece o oranin ustunde yukselen mumlar stopu yukari ceker.",
       "Sirali: islem basina ortalama getiriye gore. 7 ayda cikis yoksa 7. ay kapanisi."]
    for (sg,etk),x in [((a,'TUMU'),y) for a,y in R.groupby('sinyal')]+[((a,'KOMBI'),y[y.kombi]) for a,y in R.groupby('sinyal')]:
        for gad,y in x.groupby('giris'):
            S.append(f'\n=== {sg} | {etk} | {gad} | n={len(y)//(R.kural.nunique()*2)}')
            T=y.groupby(['kural','var']).agg(ort=('getiri','mean'),med=('getiri','median'),kar=('getiri',lambda g:(g>0).mean()),z30=('getiri',lambda g:(g<=-.3).mean()),p50=('getiri',lambda g:(g>=.5).mean()),gun=('gun','median')).sort_values('ort',ascending=False)
            for (kk,vv),r in T.iterrows():
                S.append(f"{kk:28s} {vv:8s} | ort %{r.ort*100:5.1f} med %{r.med*100:4.0f} | kar %{r.kar*100:3.0f} %50+ %{r.p50*100:3.0f} zarar%30+ %{r.z30*100:3.0f} | {r.gun:4.0f}g")
    return '\n'.join(S)

# ---- yeni secenekler: zaman stopu, yarim satis + tepeden geri, haftalik filtre ----
def calis_yeni(st,B,bpd,lens,ad,sym=''):
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); W7=int(213*bpd); R=[]
    SD=np.array([v for _,v in st._sar6(h,l,c)]); tamalt=np.all(SD<c,axis=0); smax=np.nanmax(SD,axis=0)
    for ln in lens:
        if n<ln+2: continue
        _,_,up,dn=st.lrc(h,l,ln)
        for di in up[up>=ln]:
            bit=di+W7
            if bit>=n: continue
            gir={'1':di}; stt=0
            for k in range(di,bit):
                if stt==0:
                    if tamalt[k]: stt=1
                elif l[k]<=smax[k]: stt=0
                elif stt==1:
                    if c[k]<c[k-1]: stt=2
                elif c[k]>c[k-1]: gir['5']=k; break
            for gk,k in gir.items():
                fy=c[k]; hh,cc=h[k+1:bit+1],c[k+1:bit+1]; L=len(cc)
                def ilk(mask):
                    w=np.where(mask)[0]; return w[0] if len(w) else 10**9
                t50=ilk(hh>=fy*1.5); t30=ilk(hh>=fy*1.3); pk=np.maximum.accumulate(hh); tp35=ilk(cc<pk*0.65)
                res={'+%50 stopsuz':(0.5,t50) if t50<10**9 else (cc[-1]/fy-1,L-1)}
                for N in (30,60,90):
                    Nb=int(N*bpd); res[f'+%50, {N}g dolmazsa sat']=(0.5,t50) if t50<Nb else (cc[min(Nb,L)-1]/fy-1,min(Nb,L)-1)
                res['+%50 veya tepeden -%35']=(0.5,t50) if t50<tp35 else ((cc[tp35]/fy-1,tp35) if tp35<10**9 else (cc[-1]/fy-1,L-1))
                if t30<10**9:
                    w=np.where(cc[t30:]<pk[t30:]*0.65)[0]; r2=(cc[t30+w[0]]/fy-1,t30+w[0]) if len(w) else (cc[-1]/fy-1,L-1)
                    res['yarisi +%30, kalan tepeden -%35']=(0.15+0.5*r2[0],r2[1])
                else: res['yarisi +%30, kalan tepeden -%35']=(cc[tp35]/fy-1,tp35) if tp35<10**9 else (cc[-1]/fy-1,L-1)
                for kk,(r,t) in res.items(): R.append((sym,f'{ad} LRC{ln}',gk,kk,r,(t+1)/bpd))
    return R
def rapor_yeni(R,baslik):
    R=pd.DataFrame(R,columns=['sym','sinyal','giris','kural','getiri','gun']); S=[baslik]
    for (sg,gk),y in R.groupby(['sinyal','giris']):
        S.append(f'\n== {sg} giris {gk} | n={len(y)//6}')
        T=y.groupby('kural').getiri.agg(ort='mean',med='median',kar=lambda g:(g>0).mean(),z30=lambda g:(g<=-.3).mean()).join(y.groupby('kural').gun.median()).sort_values('ort',ascending=False)
        for k,r in T.iterrows(): S.append(f'  {k:34s} ort %{r.ort*100:5.1f} med %{r.med*100:4.0f} kar %{r.kar*100:3.0f} zarar30+ %{r.z30*100:3.0f} {r.gun:4.0f}g')
    return '\n'.join(S)
