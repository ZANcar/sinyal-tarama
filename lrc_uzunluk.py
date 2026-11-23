import pandas as pd, numpy as np, importlib.util
sp=importlib.util.spec_from_file_location('st','sinyal_tarama_main.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
D=pd.read_pickle('gunluk.pkl')
bad={'COCOSUSDT','DREPUSDT','SUSDT','NPXSUSDT','PAXUSDT','LUNAUSDT','APTUSDT','BTTCUSDT','WBETHUSDT','BNSOLUSDT'}
LN=(50,75,100,150,200,250,300,350,400)
AYIR=np.datetime64('2023-01-01')
rows=[]
for s,g in D.groupby('sym'):
    if s in bad: continue
    g=g.sort_values('tarih'); t=g.tarih.values
    if t[0]>np.datetime64('2020-01-01') or t[-1]<np.datetime64('2026-06-01'): continue
    h,l,c=g.high.values,g.low.values,g.close.values; n=len(c)
    for ln in LN:
        _,_,up,dn=m.lrc(h,l,ln)
        for i in up:
            if i<ln+5: continue
            j=dn[dn>i]; j=j[0] if len(j) else n-1
            rows.append(dict(sym=s,ln=ln,t=t[i],donem='IS' if t[i]<AYIR else 'OOS',r=np.log(c[j]/c[i]),gun=j-i))
R=pd.DataFrame(rows); R.to_pickle('lrc_uzunluk.pkl')
A=R.groupby(['sym','donem','ln']).r.agg(['sum','size']).reset_index()
P=A.pivot_table(index=['sym','ln'],columns='donem',values='sum').fillna(0).reset_index()
print('coin sayisi',P.sym.nunique())
print('\nGenel (tum coinler, islem basina medyan log getiri / toplam):')
print(R.groupby(['donem','ln']).r.agg(n='size',medyan='median',ort='mean').round(3).unstack('donem').to_string())
# coin bazinda: IS'te en iyi uzunluk -> OOS
res=[]
for s,g in P.groupby('sym'):
    g=g.set_index('ln').reindex(LN).fillna(0)
    if 'IS' not in g.columns or 'OOS' not in g.columns: continue
    best=g['IS'].idxmax()
    res.append(dict(sym=s,best=best,oos_best=g.loc[best,'OOS'],oos300=g.loc[300,'OOS'],oos_ort=g['OOS'].mean(),
                    rank_corr=g['IS'].rank().corr(g['OOS'].rank())))
Z=pd.DataFrame(res)
print('\nCoin bazinda IS en iyi uzunluk dagilimi:',Z.best.value_counts().sort_index().to_dict())
print('OOS toplam log getiri medyan: coin-ozel en iyi',round(Z.oos_best.median(),3),'| 300',round(Z.oos300.median(),3),'| tum uzunluklarin ortalamasi',round(Z.oos_ort.median(),3))
print('coin-ozel, 300 u gecti:',round((Z.oos_best>Z.oos300).mean(),3),' esit:',round((Z.oos_best==Z.oos300).mean(),3))
print('IS-OOS sira korelasyonu medyan:',round(Z.rank_corr.median(),3))
print('ortalama exp: coin-ozel',round(np.exp(Z.oos_best).mean(),3),'300',round(np.exp(Z.oos300).mean(),3))
