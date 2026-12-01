# TEK SEFERLIK ANALIZ (01.12.2026): coin SHORT sinyali (4S/G LRC300, H LRC75, AY LRC20) + VIX/coin oraninda taze turuncu kesisme filtresi
# Cikis: E kuralinin aynasi (fiyat -%50 kar, -%20 gorulunce stop girise, +%50 stop). Ayrica cikisa kadar gorulen en yuksek yukselis (likidasyon riski).
import pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
import st_main as st
from lrc_4s_test import cek, BAD
V=pd.read_csv('vix.csv'); V['t']=pd.to_datetime(V.DATE,format='%m/%d/%Y'); V=V.set_index('t')[['HIGH','LOW','CLOSE']]
g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
AGG={'high':'max','low':'min','close':'last'}
def tam(B,P,fr):
    son=pd.Series(np.arange(len(B)),index=B.index).groupby(P).max()
    return son
def Es(h,l,c,k):
    fy=c[k]; st_=fy*1.5; kor=False; mx=fy
    for i in range(k+1,len(c)):
        if kor: st_=min(st_,fy)
        mx=max(mx,h[i])
        if h[i]>=st_: return -(st_/fy-1), mx/fy-1
        if l[i]<=fy*0.5: return 0.5, mx/fy-1
        if l[i]<=fy*0.8: kor=True
    return np.nan, mx/fy-1
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    if len(B)<1500: continue
    h,l,c=B.high.values,B.low.values,B.close.values; son_t=B.index[-1]
    # VIX/coin oran: taze turuncu kesisme tarihleri (H LRC75, AY LRC20)
    Dg=B.resample('D').agg(AGG).dropna(); j=Dg.join(V,how='inner')
    taze=[]
    if len(j)>200:
        r=pd.DataFrame({'high':j.HIGH/j.high,'low':j.LOW/j.low,'close':j.CLOSE/j.close},index=j.index)
        for fr,ln in (('W-FRI',75),('MS',20)):
            P=r.resample(fr).agg(AGG).dropna()
            if len(P)<ln+5: continue
            _,_,up,_=st.lrc(P.high.values,P.low.values,ln)
            ofs=pd.Timedelta(days=0) if fr=='W-FRI' else None
            for i in up[up>=ln]:
                t=P.index[i] if fr=='W-FRI' else P.index[i]+pd.offsets.MonthEnd(0)
                taze.append((fr,t))
    def filtre(t):
        return any(t0<=t<=t0+pd.Timedelta(days=90) for _,t0 in taze)
    for tf,fr,ln,tk in (('4S','4h',300,30),('G','D',300,10),('H','W-SUN',75,4),('AY','MS',20,2)):
        if tf=='4S': P=B.copy(); P['son']=np.arange(len(B))
        else:
            key=B.index.floor('D') if fr=='D' else (B.index.to_period('W-SUN').to_timestamp(how='end').floor('D') if fr=='W-SUN' else B.index.to_period('M').to_timestamp())
            P=B.groupby(key).agg(AGG); P['son']=pd.Series(np.arange(len(B)),index=B.index).groupby(key).max().values
            P=P.iloc[:-1]    # son (acik) donem haric
        if len(P)<ln+st.SLOPE_K+5: continue
        ph,pl,pc=P.high.values,P.low.values,P.close.values
        hi,lo,up,dn=st.lrc(ph,pl,ln); allc=np.sort(np.concatenate([up,dn]))
        for q,i in enumerate(allc):
            if i<ln+st.SLOPE_K: continue
            nxt=int(allc[q+1]) if q+1<len(allc) else len(pc)
            kk=next((k for k in range(i,min(nxt,i+tk+1)) if st.sinif(hi,lo,pc,k)=='SHORT'),None)
            if kk is None: continue
            k=int(P.son.values[kk]); t=B.index[k]
            pnl,mx=Es(h,l,c,k)
            R.append(dict(sym=sym,tf=tf,tarih=t,vix=filtre(t),pnl=pnl,mx=mx))
R=pd.DataFrame(R); R.to_csv('vix_short.csv.gz',index=False)
out=[f'COIN SHORT SINYALI + VIX/coin taze turuncu (son 90 gun, H LRC75 veya AY LRC20) | {len(veri)} coin, 4s veri',
     'Cikis: E aynasi (fiyat -%50 kar, -%20 gorulunce stop giris, +%50 stop). "once +%14/+%20": cikisa kadar fiyatin bu kadar yukselmesi (7x/5x likidasyon)']
for tf in ('4S','G','H','AY'):
    for ad,x in (('VIX filtresi VAR',R[(R.tf==tf)&R.vix]),('VIX filtresi YOK',R[(R.tf==tf)&~R.vix]),('HEPSI',R[R.tf==tf])):
        p=x.pnl
        if len(x)==0: out.append(f'{tf} {ad}: yok'); continue
        out.append(f"{tf:2s} {ad:17s} n={len(x):5d} | poz {(p>0).sum():4d} neg {(p<0).sum():4d} basabas {(p==0).sum():4d} belirsiz {p.isna().sum():3d} | TOPLAM {p.sum():+7.1f} | islem basi %{p.mean()*100:+5.1f} | once +%14 %{(x.mx>=0.14).mean()*100:3.0f} +%20 %{(x.mx>=0.2).mean()*100:3.0f}")
    x=R[(R.tf==tf)&R.vix]
    if len(x): out.append('   filtreli yillara gore toplam: '+str(x.groupby(x.tarih.dt.year).pnl.sum().round(1).to_dict()))
open('vix_short_sonuc.txt','w').write('\n'.join(out)+'\n'); print('\n'.join(out))
