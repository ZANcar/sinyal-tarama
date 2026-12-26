# DIP + 6 SAR ALTTA + HAFTALIK ALTTAN YANA ATAN SAR taramasi (kullanici onayi 07.12.2026). Bilgi amacli, emir yok.
# Test 07.12 (2025-26, giris kurulum gunu kapanisi, 30 gun): +%20 hedef / -%15 stop -> once hedef 87, once stop 23, 30 gunde ikisi de yok 26.
# Kosullar: (1) kapanis <= 2 yillik (730 gun) en dusuk fiyatin 1,3 kati; (2) gunluk 6 SAR'in hepsi kapanisin altinda;
#           (3) son KAPANMIS haftada en az bir haftalik SAR bir onceki haftayla ayni (yana atan) ve haftalik kapanisin altinda.
# Kagit portfoy: her yeni sinyal dip_sar_portfoy.csv'ye yazilir; hedef +%20 / stop -%15 / 30 gun sure ile takip edilir.
import numpy as np, pandas as pd, os
from haftalik_tarama import BAD
HEDEF, STOP, SURE = 0.20, 0.15, 30
def durum(st,g):
    g=g.sort_values('tarih'); h,l,c=g.high.values,g.low.values,g.close.values; T=g.tarih.values
    if len(c)<120: return None
    if c[-60:].max()/c[-60:].min()-1<0.05: return None   # sabit fiyatli (stabil benzeri, ör. KGST) coinleri atla
    S=np.array([x for _,x in st._sar6(h,l,c)]); alt=(S<c).sum(0)
    dipk=c/np.minimum.accumulate(l[::-1])[::-1] if False else c/pd.Series(l).rolling(730,min_periods=1).min().values
    W=g.set_index('tarih').resample('W-SUN').agg({'high':'max','low':'min','close':'last'}).dropna()
    if len(W)<10: return None
    WS=np.array([x for _,x in st._sar6(W.high.values,W.low.values,W.close.values)])
    wy=((WS==np.roll(WS,1,1))&(WS<W.close.values)).any(0); wy[0]=False
    def gun(i):
        wi=np.searchsorted(W.index.values,T[i],side='left')-1
        yana=bool(wy[wi]) if wi>=1 else False
        ws=[round(float(WS[k,wi]),8) for k in range(len(WS)) if wi>=1 and WS[k,wi]==WS[k,wi-1] and WS[k,wi]<W.close.values[wi]]
        ys=max(ws) if ws else None
        uyari=(ys is not None and c[i]<=ys)            # bilgi: fiyat yana atan SAR'in altinda (Uludag kural 2: destek iptal) - kurala eklenmedi, test edilmedi
        return dict(dip=float(dipk[i]),alt=int(alt[i]),yana=yana,yana_sar=ys,uyari=uyari,kosul=bool(dipk[i]<=1.3 and alt[i]==6 and yana))
    return gun(len(c)-1),gun(len(c)-2),c[-1],pd.Timestamp(T[-1])
def main(st,D):
    son_t=D.tarih.max(); P=pd.read_csv('dip_sar_portfoy.csv',parse_dates=['giris_t']) if os.path.exists('dip_sar_portfoy.csv') else pd.DataFrame(columns=['sym','giris_t','giris','hedef','stop','durum','sonuc','gun'])
    yeni=[]; izle=[]
    G={s:g for s,g in D.groupby('sym') if s not in BAD}
    for s,g in G.items():
        try: r=durum(st,g)
        except Exception: continue
        if not r: continue
        b,d,c,t=r
        if t!=son_t: continue
        acik=((P.sym==s)&(P.durum=='ACIK')).any()
        yakin=((P.sym==s)&(P.giris_t>=son_t-pd.Timedelta(days=10))).any()
        if b['kosul'] and not acik and not yakin:
            yeni.append(dict(sym=s,giris_t=son_t,giris=c,hedef=c*(1+HEDEF),stop=c*(1-STOP),durum='ACIK',sonuc=0.0,gun=0,yana_sar=b['yana_sar'],dip=b['dip'],dun=d['kosul'],uyari=b['uyari']))
        elif b['dip']<=1.3 and b['yana'] and b['alt']<6:
            izle.append((s,c,b['alt'],b['dip'],b['yana_sar'],b['uyari']))
    # portfoy guncelle
    for i,p in P[P.durum=='ACIK'].iterrows():
        g=G.get(p.sym)
        if g is None: continue
        g=g.sort_values('tarih'); x=g[g.tarih>p.giris_t]
        res=None
        for k,(hh,ll,cc,tt) in enumerate(zip(x.high,x.low,x.close,x.tarih),1):
            if ll<=p.stop: res=('STOP',-STOP,k); break
            if hh>=p.hedef: res=('HEDEF',HEDEF,k); break
            if k>=SURE: res=('SURE DOLDU',cc/p.giris-1,k); break
        if res: P.loc[i,['durum','sonuc','gun']]=res
        else: P.loc[i,'gun']=len(x); P.loc[i,'sonuc']=float(x.close.iloc[-1]/p.giris-1) if len(x) else 0.0
    if yeni: P=pd.concat([P,pd.DataFrame(yeni)[P.columns]],ignore_index=True)
    P.to_csv('dip_sar_portfoy.csv',index=False)
    f=lambda v:f"{v:.6g}"
    L=[f'##### DIP + 6 SAR ALTTA + HAFTALIK ALTTAN YANA ATAN SAR ({son_t.date()} kapanisi, bilgi, emir yok) #####',
       'Test 07.12 (2025-26): +%20 hedef / -%15 stop -> once hedef 87, once stop 23, 30 gunde ikisi de yok 26. 5x: hedef = marjin +%100, stop = -%75.']
    L.append(f'YENI SINYAL ({len(yeni)}):' if yeni else 'YENI SINYAL: yok')
    for y in sorted(yeni,key=lambda y:y['dip']):
        L.append(f"  {y['sym'][:-4]} giris {f(y['giris'])} | hedef {f(y['hedef'])} | stop {f(y['stop'])} | 2y dibin {y['dip']:.2f} kati | haftalik yana atan SAR {f(y['yana_sar']) if y['yana_sar'] else '-'}"+(' | UYARI: fiyat yana atan SARin altinda (Uludag: destek iptal)' if y['uyari'] else ''))
    L.append(f'IZLEME (dip + haftalik yana atan var, gunluk SARlarin hepsi henuz altta degil) ({len(izle)}):' if izle else 'IZLEME: yok')
    for s,c,a,dp,ys,u in sorted(izle,key=lambda z:-z[2])[:15]:
        L.append(f"  {s[:-4]} {f(c)} | gunluk SAR altta {a}/6 | dip {dp:.2f}x | haftalik yana atan SAR {f(ys) if ys else '-'}"+(' | UYARI: fiyat yana atan SARin altinda (Uludag: destek iptal)' if u else ''))
    A=P[P.durum=='ACIK']; K=P[P.durum!='ACIK']
    L.append(f'KAGIT PORTFOY: acik {len(A)} | kapanan {len(K)} (hedef {(K.durum=="HEDEF").sum()} / stop {(K.durum=="STOP").sum()} / sure doldu {(K.durum=="SURE DOLDU").sum()}) | kapananlarin toplami %{K.sonuc.astype(float).sum()*100:+.0f}')
    for _,p in A.iterrows(): L.append(f"  acik: {p.sym[:-4]} {pd.Timestamp(p.giris_t).date()} @{f(p.giris)} | simdi %{float(p.sonuc or 0)*100:+.1f} | {int(p.gun)}. gun")
    return '\n'.join(L)
if __name__=='__main__':
    import st_main as st
    D=pd.read_csv('gunluk.csv.gz',parse_dates=['tarih']); Y=pd.read_csv('gunluk_son.csv.gz',parse_dates=['tarih']); Y=Y[~Y.acik]
    D=pd.concat([D[['sym','tarih','high','low','close']],Y[['sym','tarih','high','low','close']]]).drop_duplicates(['sym','tarih'],keep='last')
    D=D[D.sym.isin(Y.sym.unique())]
    txt=main(st,D); open('dip_sar_tarama.txt','w').write(txt+'\n'); print(txt)
