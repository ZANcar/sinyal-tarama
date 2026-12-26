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
       'Cikis (kullanici secimi E, 27.11): +%50 hedefte sat | fiyat +%20 gorunce stop giris fiyatina cekilir | -%50 stop. (Testte 54 olay: islem basi +%14, zararla biten %22, sure med ~20 gun.)',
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

# 2G LRC300 TURUNCU + HAREKETINI YAPMAMIS (03.12.2026 testi, kullanici onayi): 2 gunluk mum (epoch hizali), LRC300 turuncu kesisme,
# kesisme mumunda kapanis / son 21 mumun dibi < 1.7. Testte (tum gecmis, E kurali): 896 sinyal, 367 poz / 109 neg / 345 basabas, toplam +129, islem basi +%15.7.
def tara2g(st,D):
    son_t=D.tarih.max(); S=[]
    for s,g in D.groupby('sym'):
        if s in BAD: continue
        g=g.set_index('tarih').sort_index()[['high','low','close']]
        if len(g)<620 or g.index[-1]<son_t-pd.Timedelta(days=2): continue
        P=g.resample('48h',origin='epoch').agg({'high':'max','low':'min','close':'last'}).dropna()
        P=P[P.index+pd.Timedelta(days=1)<=g.index[-1]]
        if len(P)<320: continue
        ph,pl,pc=P.high.values,P.low.values,P.close.values; n=len(pc)
        hi,lo,up,dn=st.lrc(ph,pl,300)
        for j in up:
            if j<n-5: continue                         # son 5 mum (10 gun)
            if (dn>j).any(): continue                  # sonra yesil olduysa gecersiz
            har=pc[j]/pl[max(0,j-20):j+1].min()
            if har>=1.7: continue
            fy=pc[j]; sonra=g[g.index>P.index[j]+pd.Timedelta(days=1)]
            S.append(dict(coin=s[:-4],tarih=(P.index[j]+pd.Timedelta(days=1)).date(),fy=fy,fiyat=g.close.iloc[-1],har=har,yeni=(j==n-1),
                          hedef_gor=bool((sonra.high>=fy*1.5).any()),kor_gor=bool((sonra.high>=fy*1.2).any()),stop_gor=bool((sonra.low<=fy*0.5).any())))
    return S
def yaz2g(S):
    f=lambda x:f'{x:.6g}'
    L=['\n##### 2G LRC300 TURUNCU + HAREKETINI YAPMAMIS (bilgi, emir yok) #####',
       'Test (03.12, tum gecmis, E kurali): 896 sinyal, 367 poz / 109 neg / 345 basabas, islem basi +%15.7. Giris: kesisme mumunun kapanisi. 2G mum hizasi TradingView ile farkli olabilir (dogrulamadim).']
    yeni=[x for x in S if x['yeni']]; eski=[x for x in S if not x['yeni']]
    def sat(x):
        dur='HEDEF GORULDU' if x['hedef_gor'] else ('koruma gorudu: stop giriste' if x['kor_gor'] else ('STOP' if x['stop_gor'] else 'acik'))
        return f"{x['coin']}: kesisme {x['tarih']} kapanis {f(x['fy'])}, simdi {f(x['fiyat'])} ({(x['fiyat']/x['fy']-1)*100:+.0f}%), dipten x{x['har']:.2f} | hedef {f(x['fy']*1.5)} · koruma {f(x['fy']*1.2)} · stop {f(x['fy']*0.5)} | {dur}"
    L.append(f'--- YENI (son kapanan 2G mum) ({len(yeni)}) ---'); L+=[sat(x) for x in sorted(yeni,key=lambda x:x['coin'])] or ['yok']
    L.append(f'--- Son 10 gun ({len(eski)}) ---'); L+=[sat(x) for x in sorted(eski,key=lambda x:x['tarih'],reverse=True)] or ['yok']
    return '\n'.join(L), len(yeni)
if __name__=='__main__':
    import st_main as st
    D=pd.read_csv('gunluk.csv.gz',parse_dates=['tarih']); Y=pd.read_csv('gunluk_son.csv.gz',parse_dates=['tarih']); Y=Y[~Y.acik]
    D=pd.concat([D[['sym','tarih','high','low','close']],Y[['sym','tarih','high','low','close']]]).drop_duplicates(['sym','tarih'],keep='last')
    D=D[D.sym.isin(Y.sym.unique())]
    S,t=tara(st,D); txt,k=yaz(S,t)
    try:
        txt2,k2=yaz2g(tara2g(st,D)); txt+='\n'+txt2
    except Exception as e: txt+=f'\n2G bolumu hata: {e}'
    open('hareket_tarama.txt','w').write(txt); print(txt)
