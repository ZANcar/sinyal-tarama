# BILGI AMACLI AYLIK ERKEN UYARI (emir yok) - 27.11.2026 testi
# Ay basinda: (1) bu ay aylik LRC20 turuncu kesismesi KESIN olanlar (gereken ay tepesi <= mevcut fiyat)
# (2) kesismeye yakin: gereken yukselis <= %20 (gereken ay tepesi fiyatiyla)  (3) biten ayda LRC19 turuncu, LRC20 hala yesil (genelde 1 ay sonra LRC20)
# Yeni ayin mumu yoksa mevcut fiyat ayin tepe/dibi kabul edilir (ilk gun). Ay ici dip duserse kesisme kolaylasir.
import numpy as np, pandas as pd
from haftalik_tarama import BAD, vix_satir
def lin_end(x,n):
    y=np.asarray(x[-n:],float); t=np.arange(n); b=np.polyfit(t,y,1); return b[0]*(n-1)+b[1]
W20=lin_end(np.r_[np.zeros(19),1.0],20)
def tara(st,D):
    son_t=D.tarih.max(); yeni_ay=(son_t+pd.Timedelta(days=1)).to_period('M'); S=[]
    for s,g in D.groupby('sym'):
        if s in BAD: continue
        g=g.set_index('tarih').sort_index()
        if len(g)<300 or g.index[-1]<son_t-pd.Timedelta(days=2): continue
        P=g.groupby(g.index.to_period('M')).agg({'high':'max','low':'min'})
        c=g.close.iloc[-1]
        if P.index[-1]==yeni_ay: H,L=P.high.values,P.low.values; kapali=P.iloc[:-1]
        else: kapali=P; H=np.r_[P.high.values,c]; L=np.r_[P.low.values,c]
        if len(kapali)<21: continue
        hi,lo,up19,_=st.lrc(kapali.high.values,kapali.low.values,19)
        h20,l20,u20,d20=st.lrc(kapali.high.values,kapali.low.values,20)
        K=g.groupby(g.index.to_period('M')).agg({'high':'max','low':'min','close':'last'}).loc[kapali.index]
        kh,kl,kc=K.high.values,K.low.values,K.close.values; mi=len(K)
        SM=np.array([x for _,x in st._sar6(kh,kl,kc)])
        ilk_tur=len([x for x in list(u20)+list(d20) if x>=20])==0
        yesil6=bool(((d20<mi)&(d20>=mi-6)).any()); sar_ust=bool((SM[:,-1]>kc[-1]).all()); hareket=kc[-1]/kl[max(0,mi-21):mi].min()>=1.9   # aylik sinir %90 (28.11 testi, kullanici onayi)
        if not (h20[-1]<l20[-1]): continue                    # LRC20 su an yesil durumda degilse atla
        a=lin_end(H,20); b=lin_end(L,20); gerek=H[-1]+(b-a)/W20; r=gerek/c-1
        lrc19=(len(kapali)-1) in set(up19.tolist())
        S.append(dict(coin=s[:-4],fiyat=c,gerek=gerek,r=r,lrc19=lrc19,fark20=(h20[-1]-l20[-1])/c,ilk_tur=ilk_tur,hareket_yok=not hareket,kombi=(not yesil6) and sar_ust and (not hareket)))
    return S,son_t,yeni_ay
def yaz(S,son_t,yeni_ay):
    f=lambda x:f'{x:.6g}'; R=pd.DataFrame(S)
    L=[f'AYLIK LRC20 ERKEN UYARI (bilgi, emir yok) - {yeni_ay} ayi | veri {pd.Timestamp(son_t).date()} kapanisi',
       'Test (27.11): ay basi gereken yukselis <=0 -> o ay kesisme %100, 90 gunde +%50 %59 (ortalama %45) | <=%20 -> kesisme %95-100 | LRC19 turuncu -> LRC20 1-3 ayda %79 (cogu 1 ay sonra), yaniltma %10.',
       'Gereken tepe = bu ay icinde fiyatin en az gormesi gereken seviye (ay dibi daha asagi inerse daha da kolaylasir).']
    vx=vix_satir(); L.append(vx.split(' | ')[0]+' | VIX>=20 testte en temiz grup (39 olumlu / 2 olumsuz, islem basi +%31)')
    L.append('Isaretler (27.11 testi, E cikis kurali, islem basi): [HY]=hareketini yapmamis (dipten <%90; 28.11 testi: aylik kombi <%90 islem basi +%27.7, 57/11) | [KOMBI]=6 ayda yesil yok+aylik SAR ustte+HY +%26.4 (44/4) | [ILK]=coinin ilk LRC20 kesismesi +%21.8 (53/7) | filtresiz +%18.3 (208/53)')
    if R.empty: return '\n'.join(L+['aday yok']),0
    R['isaret']=R.apply(lambda x:' '.join(t for t,v in (('[KOMBI]',x.kombi),('[HY]',x.hareket_yok),('[ILK]',x.ilk_tur)) if v),axis=1)
    a=R[R.r<=0].sort_values('r'); b=R[(R.r>0)&(R.r<=0.2)].sort_values('r'); c=R[R.lrc19].sort_values('r')
    L.append(f'\nOZET: kesin {len(a)} | yakin (<=%20) {len(b)} | LRC19 turuncu {len(c)}')
    L.append('\n--- (1) BU AY KESISME KESIN (mevcut fiyat yetiyor) ---'); L+=[f"{x.coin} {x.isaret}: fiyat {f(x.fiyat)} | mevcut fiyat bile yetiyor (gereken tepe fiyatin %{-x.r*100:.0f} altinda)" for x in a.itertuples()] or ['yok']
    L.append('\n--- (2) KESISMEYE YAKIN (gereken yukselis <= %20) ---'); L+=[f"{x.coin} {x.isaret}: fiyat {f(x.fiyat)} | gereken tepe {f(x.gerek)} (+%{x.r*100:.0f})" for x in b.itertuples()] or ['yok']
    L.append('\n--- (3) LRC19 TURUNCU (biten ay), LRC20 henuz yesil -> genelde gelecek ay ---'); L+=[f"{x.coin} {x.isaret}: fiyat {f(x.fiyat)} | {('bu ay icin gereken tepe '+f(x.gerek)+' (+%'+format(x.r*100,'.0f')+')') if x.r>0 else 'bu ay LRC20 kesismesi KESIN'}" for x in c.itertuples()] or ['yok']
    return '\n'.join(L),len(a)+len(b)+len(c)
if __name__=='__main__':
    import st_main as st
    D=pd.read_csv('gunluk.csv.gz',parse_dates=['tarih']); Y=pd.read_csv('gunluk_son.csv.gz',parse_dates=['tarih']); Y=Y[~Y.acik]
    D=pd.concat([D[['sym','tarih','high','low','close']],Y[['sym','tarih','high','low','close']]]).drop_duplicates(['sym','tarih'],keep='last')
    D=D[D.sym.isin(Y.sym.unique())]
    S,t,ya=tara(st,D); txt,k=yaz(S,t,ya); open('aylik_erken.txt','w').write(txt); print(txt)
