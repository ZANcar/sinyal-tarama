# DIP + ILK IVME taramasi (kullanici onayi 18.12.2026). Bilgi amacli, emir yok.
# Fikir: dibi tahmin etme; dipteki coin ilk +%10'u yapinca bin.
# Test 18.12 (her gun ayri sayildi, 30 gun, +%20 hedef / -%15 stop):
#   dip + son 3 gun >= +%10                         2025-26: kazanma %54, islem basi +%5.6 | 2026: %47, +%4.0
#   + haftalik TSI yesil (kapanmis hafta)           2025-26: %56, +%6.8                    | 2026: %56, +%7.1
#   + haftalik TSI kirmizi                           2026: %41, +%1.9  (bu yuzden haftalik TSI yesil sart)
#   + hacim >= 30g ortalamanin 2 kati: ek isaret (2025-26 %55, +%6.4)
# Kosullar: (1) kapanis <= 730 gunluk en dusugun 1,3 kati; (2) kapanis / 3 gun onceki kapanis >= 1,10;
#           (3) son kapanmis haftada TSI yesil (TSI'nin 10 mumluk LinReg'i yukseliyor).
# Kagit portfoy: ivme_dip_portfoy.csv, hedef +%20 / stop -%15 / 30 gun; ayni coin 10 gun icinde tekrar yazilmaz.
import numpy as np, pandas as pd, os
from haftalik_tarama import BAD
HEDEF, STOP, SURE = 0.20, 0.15, 30
ema=lambda a,n: pd.Series(a).ewm(span=n,adjust=False).mean().values
def tsi_yesil(c):
    pc=np.diff(c,prepend=c[0])
    with np.errstate(all='ignore'): t=ema(ema(pc,9),3)/ema(ema(np.abs(pc),9),3)
    L=pd.Series(t).rolling(10).apply(lambda y:np.polyval(np.polyfit(range(10),y,1),9),raw=True).values
    return t,np.r_[False,L[1:]>L[:-1]]
def durum(g,V):
    g=g.sort_values('tarih'); l,c=g.low.values,g.close.values; T=g.tarih.values
    if len(c)<120: return None
    if c[-60:].max()/c[-60:].min()-1<0.05: return None
    dip=c[-1]/pd.Series(l).rolling(730,min_periods=1).min().values[-1]
    r3=c[-1]/c[-4]-1
    W=g.set_index('tarih').resample('W-SUN').agg({'close':'last'}).dropna()
    t,y=tsi_yesil(W.close.values); wi=np.searchsorted(W.index.values,T[-1],side='left')-1
    if wi<1: return None
    vr=None
    if V is not None and len(V)>=8:
        v=V.sort_values('tarih'); v=v[v.tarih<=T[-1]]
        if len(v)>=8 and v.tarih.iloc[-1]==T[-1]: vr=float(v.qvol.iloc[-1]/v.qvol.iloc[-31:-1].mean())
    return dict(dip=float(dip),r3=float(r3),wg=bool(y[wi]),wt=float(t[wi]),vr=vr,c=float(c[-1]),t=pd.Timestamp(T[-1]))
def main(D,Vall):
    son_t=D.tarih.max()
    P=pd.read_csv('ivme_dip_portfoy.csv',parse_dates=['giris_t']) if os.path.exists('ivme_dip_portfoy.csv') else pd.DataFrame(columns=['sym','giris_t','giris','hedef','stop','durum','sonuc','gun'])
    G={s:g for s,g in D.groupby('sym') if s not in BAD}; VG={s:v for s,v in Vall.groupby('sym')} if Vall is not None else {}
    yeni=[]; izle=[]
    for s,g in G.items():
        try: r=durum(g,VG.get(s))
        except Exception: continue
        if not r or r['t']!=son_t or r['dip']>1.3: continue
        if r['r3']>=0.10:
            if not r['wg']: izle.append((s,r)); continue
            acik=((P.sym==s)&(P.durum=='ACIK')).any(); yakin=((P.sym==s)&(P.giris_t>=son_t-pd.Timedelta(days=10))).any()
            if not acik and not yakin:
                yeni.append(dict(sym=s,giris_t=son_t,giris=r['c'],hedef=r['c']*(1+HEDEF),stop=r['c']*(1-STOP),durum='ACIK',sonuc=0.0,gun=0,r=r))
    for i,p in P[P.durum=='ACIK'].iterrows():
        g=G.get(p.sym)
        if g is None: continue
        x=g.sort_values('tarih'); x=x[x.tarih>p.giris_t]; res=None
        for k,(hh,ll,cc) in enumerate(zip(x.high,x.low,x.close),1):
            if ll<=p.stop: res=('STOP',-STOP,k); break
            if hh>=p.hedef: res=('HEDEF',HEDEF,k); break
            if k>=SURE: res=('SURE DOLDU',cc/p.giris-1,k); break
        if res: P.loc[i,['durum','sonuc','gun']]=res
        else: P.loc[i,'gun']=len(x); P.loc[i,'sonuc']=float(x.close.iloc[-1]/p.giris-1) if len(x) else 0.0
    if yeni: P=pd.concat([P,pd.DataFrame(yeni)[P.columns]],ignore_index=True)
    P.to_csv('ivme_dip_portfoy.csv',index=False)
    f=lambda v:f"{v:.6g}"; hv=lambda r:('-' if r['vr'] is None else f"{r['vr']:.1f}x")+(' HACIM 2x+' if r['vr'] and r['vr']>=2 else '')
    L=[f'##### DIP + ILK IVME ({son_t.date()} kapanisi, bilgi, emir yok) #####',
       'Kural: dipte (2y dibin <=1,3 kati) + son 3 gun >= +%10 + haftalik TSI yesil (kapanmis hafta). Test 2026: kazanma %56, islem basi +%7.1. Giris kapanis, hedef +%20, stop -%15, 30 gun.']
    L.append(f'YENI SINYAL ({len(yeni)}):' if yeni else 'YENI SINYAL: yok')
    for y in sorted(yeni,key=lambda y:-(y['r']['vr'] or 0)):
        r=y['r']; L.append(f"  {y['sym'][:-4]} giris {f(y['giris'])} | hedef {f(y['hedef'])} | stop {f(y['stop'])} | son 3 gun %{r['r3']*100:+.0f} | dip {r['dip']:.2f}x | haftalik TSI {r['wt']:.2f} yesil | hacim {hv(r)}")
    L.append(f'ELENEN (ivme var ama haftalik TSI kirmizi; test 2026: %41, +%1.9) ({len(izle)}):' if izle else 'ELENEN: yok')
    for s,r in sorted(izle,key=lambda z:-z[1]['r3'])[:10]: L.append(f"  {s[:-4]} {f(r['c'])} | son 3 gun %{r['r3']*100:+.0f} | haftalik TSI {r['wt']:.2f} kirmizi | hacim {hv(r)}")
    A=P[P.durum=='ACIK']; K=P[P.durum!='ACIK']
    L.append(f'KAGIT PORTFOY: acik {len(A)} | kapanan {len(K)} (hedef {(K.durum=="HEDEF").sum()} / stop {(K.durum=="STOP").sum()} / sure doldu {(K.durum=="SURE DOLDU").sum()}) | kapananlarin toplami %{K.sonuc.astype(float).sum()*100:+.0f}')
    for _,p in A.iterrows(): L.append(f"  acik: {p.sym[:-4]} {pd.Timestamp(p.giris_t).date()} @{f(p.giris)} | simdi %{float(p.sonuc or 0)*100:+.1f} | {int(p.gun)}. gun")
    return '\n'.join(L)
if __name__=='__main__':
    D=pd.read_csv('gunluk.csv.gz',parse_dates=['tarih']); Y=pd.read_csv('gunluk_son.csv.gz',parse_dates=['tarih']); Y=Y[~Y.acik.astype(bool)]
    D=pd.concat([D[['sym','tarih','high','low','close']],Y[['sym','tarih','high','low','close']]]).drop_duplicates(['sym','tarih'],keep='last')
    D=D[D.sym.isin(Y.sym.unique())]
    V=Y[['sym','tarih','qvol']] if 'qvol' in Y else None
    txt=main(D,V); open('ivme_dip_tarama.txt','w').write(txt+'\n'); print(txt)
