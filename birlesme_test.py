# TEK SEFERLIK ANALIZ: SAR birlesme (bot KOD3: PSAR=Moderate=Fast, onceki 20 mumda birlesme yok) - SAR'lar USTTE iken
# A) birlesme kapanisinda giris  B) birlesmeden sonra 6 SAR'in hepsi fiyatin altina donunce (kapanis) giris
import numpy as np, pandas as pd
QUIET=20
def calis(st,B,bpd,sym=''):
    h,l,c=B.high.values,B.low.values,B.close.values; n=len(c); R=[]
    if n<200: return R
    par,mod,fast=st.pine_sar(h,l,c,0.02,0.02,0.2),st.pine_sar(h,l,c,0.01,0.02,0.2),st.pine_sar(h,l,c,0.01,0.03,0.2)
    tol=1e-12*np.abs(c)
    with np.errstate(invalid='ignore'): cond=np.isclose(par,mod,rtol=0,atol=tol)&np.isclose(par,fast,rtol=0,atol=tol)
    cond=np.nan_to_num(cond.astype(float)).astype(bool)
    SD=np.array([v for _,v in st._sar6(h,l,c)]); tamalt=np.all(SD<c,axis=0)
    W60=int(60*bpd); W213=int(213*bpd)
    for i in range(30,n):
        if not cond[i] or cond[max(0,i-QUIET):i].any() or not par[i]>c[i]: continue
        if i+1>=n: continue
        def olc(k,gir):
            fy=c[k]; hh,ll=h[k+1:k+1+W213],l[k+1:k+1+W213]; yas=len(hh)
            ilk=lambda mm:(int(np.where(mm)[0][0])+1 if mm.any() else None)
            t50=ilk(hh>=fy*1.5); t100=ilk(hh>=fy*2)
            dd=(ll[:t50].min()/fy-1) if t50 else (ll.min()/fy-1 if yas else np.nan)
            R.append(dict(sym=sym,giris=gir,tarih=B.index[k],yas=yas/bpd,t50=t50/bpd if t50 else np.nan,t100=t100/bpd if t100 else np.nan,dd=dd,
                          bek=(k-i)/bpd,fark=c[k]/c[i]-1))
        olc(i,'A birlesme kapanisi')
        kk=np.where(tamalt[i+1:i+1+W213])[0]
        if len(kk): olc(i+1+kk[0],'B SARlar alta donunce')
    return R
def rapor(R,baslik):
    R=pd.DataFrame(R); S=[baslik,'Birlesme: PSAR=Moderate=Fast ve SAR fiyatin USTUNDE (dusus trendi). Hedef: gun ici tepe. Her ufuk icin yeterince eski olaylar (yas>=ufuk veya hedef gorulmus).',
       'Karsilastirma (onceki test, rastgele coin-gun, gunluk): 30g +%50 %22, 90g %42.']
    def oran(x,col,b):
        mm=(x[col]<=b)|(x.yas>=b); return (x[mm][col]<=b).mean()*100, mm.sum()
    for g,x in R.groupby('giris'):
        S.append(f'\n=== {g} | olay n={len(x)}')
        for col,ad in (('t50','+%50'),('t100','+%100')):
            S.append(f'  {ad}: '+' | '.join(f'{b}g %{oran(x,col,b)[0]:4.1f} (n={oran(x,col,b)[1]})' for b in (7,30,60,90)))
        h=x[x.t50.notna()]
        S.append(f'  +%50 gorenlerde once dusus: medyan %{h.dd.median()*100:.0f} | %20+ %{(h.dd<=-.2).mean()*100:.0f} | %40+ %{(h.dd<=-.4).mean()*100:.0f} | +%50 sure medyan {h.t50.median():.0f}g')
        if g.startswith('B'): S.append(f'  birlesmeden SAR donusune bekleme medyan {x.bek.median():.0f}g | donus fiyati birlesmeye gore medyan %{x.fark.median()*100:+.0f} (dusuk %{(x.fark<0).mean()*100:.0f})')
        for yil,z in x.groupby(x.tarih.dt.year):
            if len(z)>=20: S.append(f'    {yil}: n={len(z)} 30g +%50 %{oran(z,"t50",30)[0]:.0f} 90g %{oran(z,"t50",90)[0]:.0f}')
    return '\n'.join(S)
