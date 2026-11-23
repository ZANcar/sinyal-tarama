import pandas as pd, numpy as np, importlib.util
sp=importlib.util.spec_from_file_location('st','sinyal_tarama_main.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
D=pd.read_pickle('gunluk.pkl')
bad={'COCOSUSDT','DREPUSDT','SUSDT','NPXSUSDT','PAXUSDT','LUNAUSDT','APTUSDT','BTTCUSDT','WBETHUSDT','BNSOLUSDT'}
agg={'high':'max','low':'min','close':'last'}
H,A,BH,BA=[],[],[],[]
for s,g in D.groupby('sym'):
    if s in bad: continue
    g=g.set_index('tarih').sort_index()
    W=g.resample('W-MON',label='left',closed='left').agg(agg).dropna()
    M=g.resample('MS').agg(agg).dropna()
    # haftalik
    h,l,c=W.high.values,W.low.values,W.close.values; n=len(c); t=W.index
    kes={}
    for ln in (50,75,100,150,200,250,300):
        if n<ln+10: continue
        _,_,up,dn=m.lrc(h,l,ln); kes[ln]=up[up>=ln+2]
    for ln,up in kes.items():
        for i in up:
            kisa=any(((np.abs(kes[k]-i))<=26).any() for k in (50,75,100,150) if k in kes)
            r=dict(sym=s,ln=ln,t=t[i],kisa_var=kisa)
            for hz in (26,52,104):
                if i+hz<n: r[f'r{hz}']=c[i+hz]/c[i]
            j=slice(i+1,min(n,i+53)); r['dd52']=l[j].min()/c[i] if i+1<n else np.nan
            H.append(r)
    for i in range(60,n,4):
        r=dict(sym=s,t=t[i])
        for hz in (26,52,104):
            if i+hz<n: r[f'r{hz}']=c[i+hz]/c[i]
        BH.append(r)
    # aylik
    h,l,c=M.high.values,M.low.values,M.close.values; n=len(c); t=M.index
    for ln in (10,20,50,100):
        if n<ln+3: continue
        Hh,Ll,up,dn=m.lrc(h,l,ln)
        for tip,ix in (('TURUNCU',up),('YESIL',dn)):
            for i in ix[ix>=ln+1]:
                r=dict(sym=s,ln=ln,tip=tip,t=t[i])
                for hz in (3,6,12,24):
                    if i+hz<n: r[f'r{hz}']=c[i+hz]/c[i]
                A.append(r)
    for i in range(12,n):
        r=dict(sym=s,t=t[i])
        for hz in (3,6,12,24):
            if i+hz<n: r[f'r{hz}']=c[i+hz]/c[i]
        BA.append(r)
H,A,BH,BA=map(pd.DataFrame,(H,A,BH,BA))
pd.to_pickle((H,A,BH,BA),'hafta_ay_lrc.pkl')
