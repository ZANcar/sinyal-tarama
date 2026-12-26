# BILGI AMACLI HAFTALIK TARAMA (emir yok): Haftalik LRC75 + Aylik LRC20 turuncu kesismeler, Uludag kombi ve giris durumu
import sys, numpy as np, pandas as pd
from cikis_motor import donem
BAD={'COCOSUSDT','DREPUSDT','SUSDT','NPXSUSDT','PAXUSDT','LUNAUSDT','APTUSDT','BTTCUSDT','WBETHUSDT','BNSOLUSDT','USDSOLDUSDT','WBTCUSDT','XAUTUSDT','USDSUSDT','BTCDOMUSDT','BFUSDUSDT','FDUSDUSDT','USDCUSDT','TUSDUSDT','EURUSDT','AEURUSDT','USDPUSDT','DAIUSDT','PAXGUSDT'}
def tara(st,D):
    S=[]; son_t=D.tarih.max()
    for s,g in D.groupby('sym'):
        if s in BAD: continue
        B=g.set_index('tarih').sort_index()[['high','low','close']]
        if B.index[-1]<son_t-pd.Timedelta(days=3) or len(B)<200: continue
        h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); bar=pd.Timedelta(days=1)
        SD=np.array([v for _,v in st._sar6(h,l,c)]); tamalt=np.all(SD<c,axis=0); smax=np.nanmax(SD,axis=0)
        Wk=donem(B,'W-SUN',bar); SW=np.array([v for _,v in st._sar6(*(Wk[x].values.astype(float) for x in ('high','low','close')))])
        for ad,kod,ln,pen in (('Haftalik LRC75','W-SUN',75,26),('Aylik LRC20','M',20,6)):
            P=donem(B,kod,bar)
            if len(P)<ln+2: continue
            ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); si=P.son.values.astype(int)
            SP=np.array([v for _,v in st._sar6(ph,pl,pc)])
            _,_,up,dn=st.lrc(ph,pl,ln)
            up=up[up>=ln]
            if not len(up): continue
            j=int(up[-1]); di=int(si[j])
            if n-1-di>213 or (dn>j).any(): continue        # son 7 ay icinde ve o zamandan beri yesil yok
            yesil=((dn<j)&(dn>=j-pen)).any(); sar_ust=(SP[:,j]<pc[j]).sum()==0; har=pc[j]/pl[max(0,j-20):j+1].min()>=(1.9 if kod=='M' else 1.7)   # hareketini yapmis sinir: haftalik %70, aylik %90 (28.11 testi, kullanici onayi)
            stt=0; gir=None; tet=None
            for k in range(di,n):
                if stt==0:
                    if tamalt[k]: stt=1; tet=tet if tet is not None else k
                elif l[k]<=smax[k]: stt=0
                elif stt==1:
                    if c[k]<c[k-1]: stt=2
                elif c[k]>c[k-1]: gir=k; break
            a=max(0,di-365); tp=a+int(np.argmax(h[a:di+1])); yari=(h[tp]+l[tp:di+1].min())/2
            ws=SW[:,-1]; ws=ws[ws>c[-1]]
            ri=gir if gir is not None else di; ref=c[ri]; tepe=h[ri+1:].max() if ri+1<n else c[ri]
            S.append(dict(coin=s[:-4],sinyal=ad,kombi=(not yesil) and sar_ust and (not har),yesil_yok=not yesil,sar_ust=sar_ust,hareket_yok=not har,
                kesisme=B.index[di].date(),k_fiyat=c[di],fiyat=c[-1],degisim=c[-1]/c[di]-1,
                tetik=B.index[tet].date() if tet is not None else None,giris=B.index[gir].date() if gir is not None else None,
                g_fiyat=c[gir] if gir is not None else np.nan,mum_yarisi=yari,h_sar=ws.min() if len(ws) else np.nan,
                gunluk_sar_alt=bool(tamalt[-1]),ref_tip='giris' if gir is not None else 'kesisme',ref=ref,h30=ref*1.3,h50=ref*1.5,ok30=tepe>=ref*1.3,ok50=tepe>=ref*1.5,tepe=tepe,cik35=max(tepe,ref)*0.65,pencere_sonu=(B.index[di]+pd.Timedelta(days=213)).date()))
    return pd.DataFrame(S), son_t
def vix_satir():
    try:
        import requests, io
        r=requests.get('https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv',timeout=30); r.raise_for_status()
        v=pd.read_csv(io.StringIO(r.text),parse_dates=['DATE']).set_index('DATE').CLOSE; kay='CBOE'
    except Exception:
        try: v=pd.read_csv('vix.csv',parse_dates=['DATE']).set_index('DATE').CLOSE; kay='yedek dosya (guncel olmayabilir)'
        except Exception: return 'VIX: veri alinamadi'
    v=v.sort_index(); son=v.iloc[-1]; o20=v.iloc[-21] if len(v)>21 else np.nan
    grup='>30' if son>=30 else ('20-30' if son>=20 else ('15-20' if son>=15 else '<15'))
    yorum={'>30':'ALIM ICIN UYUMLU: gecmis testte en iyi grup (+%50 gorme %77-100)','20-30':'ALIM ICIN UYUMLU: gecmis testte ortalamanin ustu (+%50 %62-100)',
           '15-20':'NOTR/ZAYIF: gecmis testte en zayif gruplardan (+%50 %48-87)','<15':'DIKKAT: Uludag tespiti - rahatlama bolgesi, tepede yakalanma riski (testte +%50 %54-81)'}[grup]
    return (f"VIX ({kay}): {son:.1f} ({v.index[-1].date()}), 20 gun once {o20:.1f} -> {'yukseliyor' if son>o20 else 'dusuyor'} | VIX {grup}: {yorum}."
            " Satis tarafi icin VIX test edilmedi. Uludag: VIX 55 ustunde kriptoya etkisi azalir; zirvede (herkes korkarken) alim.")
def yaz(R,son_t):
    f=lambda x:f'{x:.6g}' if pd.notna(x) else '-'
    L=[f'HAFTALIK TARAMA (bilgi, emir yok) - veri {pd.Timestamp(son_t).date()} kapanisina kadar',
       'Kombi = son donemde yesil yok + 6 SAR ustte + hareketini yapmamis. Giris = Uludag geri cekilme (gunluk 6 SAR alta dondu, SAR\'a degmeden geri cekilip yukari dondu).',
       'Hedefler (test): mum yarisi; alternatif kesisme yesile donene ya da 7 ay dolana kadar tut. Haftalik SAR = fiyatin ustundeki en yakin haftalik SAR.',
       vix_satir(),
       'Cikis seviyeleri (25.11.2026 testi): +%30 / +%50 hedef (giris olustuysa giris fiyatindan, olusmadiysa kesisme fiyatindan; [OK]=gorulmus), tepeden -%35 = o tarihten beri gorulen en yuksek x 0.65.']
    for ad in ('Haftalik LRC75','Aylik LRC20'):
        x=R[R.sinyal==ad].sort_values(['kombi','kesisme'],ascending=[False,False])
        L.append(f'\n===== {ad}: son 7 ayda turuncu, o zamandan beri yesil yok ({len(x)} coin, kombi {int(x.kombi.sum())})')
        for _,r in x.iterrows():
            eksik=[] if r.kombi else [k for k,v in (('yesil var',not r.yesil_yok),('SAR temasli',not r.sar_ust),('hareketini yapmis',not r.hareket_yok)) if v]
            durum=(f'GIRIS OLUSTU {r.giris} @{f(r.g_fiyat)}' if r.giris else ('tetik var, geri cekilme bekleniyor' if r.tetik else 'tetik yok (gunluk SAR\'lar henuz alta donmedi)'))
            L.append(f"{'*' if r.kombi else ' '} {r.coin:10s} kesisme {r.kesisme} @{f(r.k_fiyat)} | simdi {f(r.fiyat)} ({r.degisim*100:+.0f}%) | {durum} | mum yarisi {f(r.mum_yarisi)} | h.SAR {f(r.h_sar)} | pencere {r.pencere_sonu}"+f" | {r.ref_tip}e gore +%30 {f(r.h30)}{'[OK]' if r.ok30 else ''} +%50 {f(r.h50)}{'[OK]' if r.ok50 else ''} tepeden-%35 {f(r.cik35)}"+(f" | eksik: {', '.join(eksik)}" if eksik else ''))
    return '\n'.join(L)

# ALTTAN YANA ATAN SAR + TSI YESIL (haftalik) - bilgi satiri, 03.12.2026 kullanici onayi.
# Kural: kapanan haftada 6 haftalik SAR'dan biri yatay kaldi (yana atti) ve fiyatin altinda; haftalik TSI(9,3) LinReg10 yukselen (yesil).
# Giris tetigi: SONRAKI hafta bu haftanin tepesi kirilirsa. Test (03.12, tum gecmis, E kurali): 973 islem, 369 poz / 207 neg, islem basi +%8,7;
# son 2 yil +%4,7 (ayni donem rastgele -%2,5); 2019-2021'de rastgeleden zayif. Yardimci sinyal, kombi kadar guclu degil.
def yana_tsi(st,D):
    son_t=D.tarih.max(); bar=pd.Timedelta(days=1); A=[]; T=[]
    ema=lambda a,n: pd.Series(a).ewm(span=n,adjust=False).mean().values
    for s,g in D.groupby('sym'):
        if s in BAD: continue
        B=g.set_index('tarih').sort_index()[['high','low','close']]
        if B.index[-1]<son_t-pd.Timedelta(days=3) or len(B)<200: continue
        P=donem(B,'W-SUN',bar); ph,pl,pc=(P[x].values.astype(float) for x in ('high','low','close')); n=len(pc)
        if n<30: continue
        pcd=np.diff(pc,prepend=pc[0])
        with np.errstate(all='ignore'): tsi=ema(ema(pcd,9),3)/ema(ema(np.abs(pcd),9),3)
        L=pd.Series(tsi).rolling(10).apply(lambda y:np.polyval(np.polyfit(np.arange(10),y,1),9),raw=True).values
        SW=np.array([v for _,v in st._sar6(ph,pl,pc)])
        def kosul(j):
            lv=[x[j] for x in SW if x[j]==x[j-1] and x[j]<pl[j]]
            return (max(lv) if lv and L[j]>L[j-1] else None)
        fiyat=B.close.iloc[-1]
        lv=kosul(n-1)
        if lv is not None: A.append(dict(coin=s[:-4],hafta=P.index[-1].end_time.date(),tetik=ph[-1],sar=lv,fiyat=fiyat))
        lv2=kosul(n-2)
        if lv2 is not None: T.append(dict(coin=s[:-4],tetik=ph[-2],kirildi=bool(ph[-1]>ph[-2]),sar=lv2,fiyat=fiyat))
    return A,T
def yaz_yana(A,T):
    f=lambda x:f'{x:.6g}'
    L=['\n##### ALTTAN YANA ATAN SAR + TSI YESIL (haftalik, bilgi, emir yok) #####',
       'Giris: SONRAKI hafta bu haftanin tepesi (tetik) kirilirsa. Cikis E: tetik x1.5 hedef, x1.2 gorulunce stop girise, x0.5 stop (alternatif stop: yana atan SAR altı).',
       'Test 03.12: 973 islem 369 poz/207 neg, islem basi +%8,7; son 2 yil +%4,7 (rastgele -%2,5). Yardimci sinyal; haftalik kombi kadar guclu degil.',
       f'--- Bu hafta olusan ({len(A)}): gelecek hafta tetik bekleniyor ---']
    L+=[f"{a['coin']}: tetik {f(a['tetik'])} (simdi {f(a['fiyat'])}, {(a['tetik']/a['fiyat']-1)*100:+.0f}%) | yana atan SAR {f(a['sar'])} | hedef {f(a['tetik']*1.5)} · koruma {f(a['tetik']*1.2)} · stop {f(a['tetik']*0.5)}" for a in sorted(A,key=lambda a:a['tetik']/a['fiyat'])][:25] or ['yok']
    if len(A)>25: L.append(f'... ve {len(A)-25} coin daha')
    k=[t for t in T if t['kirildi']]
    L.append(f'--- Gecen hafta olusan, bu hafta TETIK KIRILAN ({len(k)}) ---')
    L+=[f"{t['coin']}: tetik {f(t['tetik'])} kirildi, simdi {f(t['fiyat'])} | yana atan SAR {f(t['sar'])}" for t in k][:25] or ['yok']
    return '\n'.join(L)
if __name__=='__main__':
    import st_main as st
    D=pd.read_csv('gunluk.csv.gz',parse_dates=['tarih']); Y=pd.read_csv('gunluk_son.csv.gz',parse_dates=['tarih']); Y=Y[~Y.acik]
    D=pd.concat([D[['sym','tarih','high','low','close']],Y[['sym','tarih','high','low','close']]]).drop_duplicates(['sym','tarih'],keep='last')
    D=D[D.sym.isin(Y.sym.unique())]
    R,t=tara(st,D); R.to_csv('haftalik_tarama.csv',index=False); txt=yaz(R,t)
    try:
        A,T=yana_tsi(st,D); txt+='\n'+yaz_yana(A,T)
    except Exception as e: txt+=f'\nYana atan bolumu hata: {e}'
    open('haftalik_tarama.txt','w').write(txt); print(len(R))
