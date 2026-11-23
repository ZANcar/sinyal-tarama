import pandas as pd, numpy as np, importlib.util
sp=importlib.util.spec_from_file_location('st','sinyal_tarama_main.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
D=pd.read_pickle('gunluk.pkl')
bad={'COCOSUSDT','DREPUSDT','SUSDT','NPXSUSDT','PAXUSDT','LUNAUSDT','APTUSDT','BTTCUSDT','WBETHUSDT','BNSOLUSDT'}
T1,T2=[],[]
for s,g in D.groupby('sym'):
    if s in bad or len(g)<420: continue
    g=g.sort_values('tarih'); h,l,c=g.high.values,g.low.values,g.close.values; t=g.tarih.values; n=len(c)
    H3,L3,u3,d3=m.lrc(h,l,300); H8,L8,u8,d8=m.lrc(h,l,298)
    D3=H3-L3; D8=H8-L8
    u3s=set(u3.tolist())
    # Test 1: 298 turuncu -> 300 turuncu takip ediyor mu
    for i in u8:
        if i<310: continue
        nxt=u3[u3>=i]; nd=d8[d8>i]
        j=nxt[0] if len(nxt) else None
        ok = j is not None and (not len(nd) or j<=nd[0]) and j-i<=60
        T1.append(dict(sym=s,t=t[i],ok=ok,lead=(j-i) if ok else np.nan, kaz=(c[j]/c[i]) if ok else np.nan, ayni=(j==i) if ok else False))
    # Test 2: yesil300 -> %20 duzeltme -> bantlar yukari + 298 turuncu (300 henuz degil)
    for gi in d3:
        if gi<310: continue
        sonra=u3[u3>gi]; bitis=sonra[0] if len(sonra) else n
        k=None
        for x in range(gi+1,bitis):
            if c[x]<=0.8*c[gi]: k=x; break
        if k is None: continue
        sig=None
        for x in u8[(u8>=k)&(u8<bitis)]:
            if H3[x]>H3[x-1] and L3[x]>L3[x-1] and D3[x]<=0: sig=x; break
        base=dict(sym=s,t_yesil=t[gi],t_duz=t[k])
        if sig is None:
            T2.append(dict(base,sinyal=False,t300=t[bitis] if bitis<n else None, lead=np.nan)); continue
        r=dict(base,sinyal=True,t_sig=t[sig],t300=t[bitis] if bitis<n else None,
               lead=(bitis-sig) if bitis<n else np.nan, kaz300=(c[bitis]/c[sig]) if bitis<n else np.nan)
        for hz in (30,90,180):
            if sig+hz<n: r[f'r{hz}']=c[sig+hz]/c[sig]
        T2.append(r)
A=pd.DataFrame(T1); B=pd.DataFrame(T2)
A.to_pickle('t298_1.pkl'); B.to_pickle('t298_2.pkl')
print('TEST1 298 turuncu:',len(A),'| 60 gun icinde (298 yesil gelmeden) 300 turuncu:',round(A.ok.mean(),3),'| ayni gun:',round(A.ayni.mean(),3))
print(A[A.ok].lead.describe().round(1).to_string()); print('298->300 arasi fiyat degisimi medyan',round(A[A.ok].kaz.median(),3))
print('\nTEST2 yesil300 + %20 duzeltme olaylari:',len(B),' sinyal olan:',int(B.sinyal.sum()))
S=B[B.sinyal]
print('sinyal sonrasi 300 turuncu geldi mi (veri sonuna kadar):',round(S.lead.notna().mean(),3),'| 60 gun icinde:',round((S.lead<=60).mean(),3))
print('lead (gun):',S.lead.describe().round(1).to_dict())
print('sinyalden 300 kesismesine fiyat medyan',round(S.kaz300.median(),3))
print('getiri medyan 30/90/180:',[round(S[f'r{h}'].median(),3) for h in (30,90,180)])
NS=B[~B.sinyal]; print('sinyal olmayan duzeltmelerde 300 turuncu sonra geldi mi:',round(NS.t300.notna().mean(),3))
S2=S.copy(); S2['yil']=pd.to_datetime(S2.t_sig).dt.year; print(S2.groupby('yil').agg(n=('sym','size'),r90=('r90','median'),r180=('r180','median'),lead=('lead','median')).round(2).to_string())
