import pandas as pd, numpy as np
D=pd.read_pickle('gunluk.pkl')
bad={'COCOSUSDT','DREPUSDT','SUSDT','NPXSUSDT','PAXUSDT','LUNAUSDT','APTUSDT','BTTCUSDT','WBETHUSDT','BNSOLUSDT'}
def kanal(y,N,minn):
    # pencere = min(i+1, N); minn altinda NaN. Kumulatif toplamlarla hizli OLS
    L=len(y); t=np.arange(L,dtype=float)
    cy=np.concatenate([[0],np.cumsum(y)]); cty=np.concatenate([[0],np.cumsum(t*y)]); cyy=np.concatenate([[0],np.cumsum(y*y)])
    m=np.full(L,np.nan); sd=np.full(L,np.nan)
    for i in range(L):
        n=min(i+1,N)
        if n<minn: continue
        s=i-n+1
        Sy=cy[i+1]-cy[s]; Sty=cty[i+1]-cty[s]; Syy=cyy[i+1]-cyy[s]
        Sxy=Sty-s*Sy; Sx=n*(n-1)/2; Sxx=(n-1)*n*(2*n-1)/6
        b=(n*Sxy-Sx*Sy)/(n*Sxx-Sx*Sx); a=(Sy-b*Sx)/n
        rss=Syy-a*Sy-b*Sxy
        m[i]=a+b*(n-1); sd[i]=np.sqrt(max(rss,0)/n)
    return m,sd
def test(zd,N,minn,hz,etiket):
    rows=[]
    for s,g in D.groupby('sym'):
        if s in bad: continue
        g=g.set_index('tarih').sort_index()
        w=g if zd=='D' else g.resample('W-MON',label='left',closed='left').agg({'high':'max','low':'min','close':'last'}).dropna()
        c=w.close.values.astype(float); 
        if len(c)<minn+5: continue
        sc=c/np.nanmean(c); m,sd=kanal(sc,N,minn); m*=np.nanmean(c); sd*=np.nanmean(c)
        lo,hi=m-2*sd,m+2*sd; n=len(c); H=hz[-1]
        idx=np.where(~np.isnan(m))[0]
        for i in idx[::(7 if zd=='D' else 1)]:   # gunlukte haftada bir ornek (ortusmeyi azalt)
            konum='ust' if c[i]>hi[i] else ('alt' if c[i]<lo[i] else 'ici')
            r=dict(sym=s,t=w.index[i],konum=konum,pencere=min(i+1,N))
            for h in hz:
                if i+h<n: r[f'r{h}']=c[i+h]/c[i]
            j=np.arange(i+1,min(n,i+H+1))
            if konum!='ici' and len(j)==H:
                r['orta']=bool(((c[j]<=m[j]) if konum=='ust' else (c[j]>=m[j])).any())
            rows.append(r)
    R=pd.DataFrame(rows); R['test']=etiket; return R
A=test('D',300,300,(90,180,365),'G300')
B=test('W',300,52,(13,26,52),'H300deg')
pd.concat([A,B]).to_pickle('kanal300.pkl')
