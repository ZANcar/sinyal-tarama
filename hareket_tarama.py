# BILGI AMACLI GUNLUK TARAMA (emir yok): "hareket basi + geri cekilme" (27.11.2026 testi)
# Aday: kapanmis gunluk mum onceki kapanisa gore >= +%15, onceki kapanis son 180 gunun dibinin en fazla %40 ustunde (28.11),
# ayni coinde son 10 gunde baska aday yok. KOMBI = o gun haftalik LRC75 cizgileri arasi fark 0..-%5 (kesismeye yakin, yesil taraf).
# Giris seviyeleri: mumun %38 / %50 / %61 geri cekilmesi (onceki kapanis -> mum kapanisi). Gecerlilik 10 gun. Hedef: giris +%50.
import numpy as np, pandas as pd
from haftalik_tarama import BAD
def tara(st,D):
    son_t=D.tarih.max(); S=[]
    for s,g in D.groupby('sym'):
        if s in BAD: continue
        g=g.set_index('tarih').sort_index()[['high','low','close']]
        if len(g)<200 or g.index[-1]<son_t-pd.Timedelta(days=2): continue
        h,l,c=g.high.values,g.low.values,g.close.values; n=len(c)
        r1=np.r_[0,c[1:]/c[:-1]-1]; dip=pd.Series(l).rolling(180,min_periods=60).min().shift(1).values
        son_aday=-99
        for d in range(max(1,n-60),n):
            if not (r1[d]>=0.15 and c[d-1]<=1.4*dip[d]): continue
            if d-son_aday<=10: son_aday=d; continue
            son_aday=d
            if n-1-d>10: continue
            s_=g.iloc[:d+1]; P=s_.groupby(s_.index.to_period('W-SUN')).agg({'high':'max','low':'min'})
            fh=np.nan
            if len(P)>=76:
                hi,lo,_,_=st.lrc(P.high.values,P.low.values,75); fh=(hi[-1]-lo[-1])/c[d]
            sev={}
            for f in (0.382,0.5,0.618):
                lv=c[d]-f*(c[d]-c[d-1]); w=np.flatnonzero(l[d+1:min(n,d+11)]<=lv)
                sev[f]=(lv,g.index[d+1+w[0]].date() if len(w) else None)
            S.append(dict(coin=s[:-4],mum=g.index[d].date(),art=r1[d],onceki=c[d-1],kapanis=c[d],fiyat=c[-1],fh=fh,
                          kombi=bool(-0.05<fh<=0) if fh==fh else False,son_gecerli=(g.index[d]+pd.Timedelta(days=10)).date(),
                          yeni=(d==n-1),sev=sev,gun_once=n-1-d))
    return S,son_t
def yaz(S,son_t):
    f=lambda x:f'{x:.6g}'
    dun=pd.Timestamp(son_t).date()
    L=[f'HAREKET BASI TARAMASI (bilgi, emir yok) - {dun} kapanisina kadar',
       'Kural (27.11 testi; dibe yakinlik siniri 28.11 itibariyla %40): onceki kapanis 180 gun dibinin en fazla %40 ustunde, +%15 ve ustu gunluk mum; giris = mumun %38/%50/%61 geri cekilmesi (10 gun gecerli); coin basi en fazla %10.',
       'Cikis (Ozan secimi E, 27.11): +%50 hedefte sat | fiyat +%20 gorunce stop giris fiyatina cekilir | -%50 stop. (Testte 54 olay: islem basi +%14, zararla biten %22, sure med ~20 gun.)',
       'KOMBI = haftalik LRC75 kesismeye yakin (testte en iyi grup: 1 yilda +%50 %90-93, 54 olay). Digerleri: ~%80, daha cok derin dusus.']
    yeni=[x for x in S if x['yeni']]; gor=[x for x in S if any(v[1]==dun for v in x['sev'].values())]
    acik=[x for x in S if not x['yeni'] and x not in gor and x['son_gecerli']>dun and any(v[1] is None for v in x['sev'].values())]
    L.append(f'\nOZET: yeni aday {len(yeni)} (kombi {sum(x["kombi"] for x in yeni)}) | bugun giris seviyesi gorulen {len(gor)} | bekleyen {len(acik)}')
    def sat(x):
        sv=' | '.join(f"%{int(k*100)} {f(v[0])}{' GORULDU '+str(v[1]) if v[1] else ''} (hedef {f(v[0]*1.5)}, koruma +%20 {f(v[0]*1.2)}, stop {f(v[0]*0.5)})" for k,v in x['sev'].items())
        return f"{'*KOMBI* ' if x['kombi'] else ''}{x['coin']}: mum {x['mum']} +%{x['art']*100:.0f} ({f(x['onceki'])}->{f(x['kapanis'])}), simdi {f(x['fiyat'])}, hLRC75 fark {x['fh']*100:+.1f}% | {sv} | gecerli {x['son_gecerli']}"
    for ad,lst in (('YENI ADAY (dunku mum)',yeni),('BUGUN GIRIS SEVIYESI GORULEN',gor),('BEKLEYEN (gecerlilik suruyor, en az bir seviye henuz gorulmedi)',acik)):
        L.append(f'\n--- {ad} ---'); L+= [sat(x) for x in sorted(lst,key=lambda x:(not x['kombi'],x['coin']))] or ['yok']
    return '\n'.join(L), len(yeni)+len(gor)
if __name__=='__main__':
    import st_main as st
    D=pd.read_csv('gunluk.csv.gz',parse_dates=['tarih']); Y=pd.read_csv('gunluk_son.csv.gz',parse_dates=['tarih']); Y=Y[~Y.acik]
    D=pd.concat([D[['sym','tarih','high','low','close']],Y[['sym','tarih','high','low','close']]]).drop_duplicates(['sym','tarih'],keep='last')
    D=D[D.sym.isin(Y.sym.unique())]
    S,t=tara(st,D); txt,k=yaz(S,t); open('hareket_tarama.txt','w').write(txt); print(txt)
