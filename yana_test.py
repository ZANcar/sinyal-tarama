# TEK SEFERLIK ANALIZ: yana atan SAR (ZNCR tanimi: SAR==SAR[1], fiyatin alt/ustunde) + TSI dipten/tepeden donus
import numpy as np, pandas as pd
def _ema(x,n):
    a=2/(n+1); o=np.empty_like(x); o[0]=x[0]
    for i in range(1,len(x)): o[i]=a*x[i]+(1-a)*o[i-1]
    return o
def tsi_lr(st,c):
    pc=np.diff(c,prepend=c[0]); num=_ema(_ema(pc,9),3); den=_ema(_ema(np.abs(pc),9),3)
    with np.errstate(invalid='ignore',divide='ignore'): t=np.where(den>0,num/den,0.0)
    return st.linreg_end(t,10)
def calis(st,B,bpd,sym='',taban_adim=5):
    h,l=B.high.values,B.low.values
    c=B.close.values; n=len(c); W=int(90*bpd); R=[]
    if n<120: return R
    S=st._sar6(h,l,c); lr=tsi_lr(st,c)
    up=np.zeros(n,bool); up[1:]=lr[1:]>lr[:-1]
    don_y=np.zeros(n,bool); don_y[2:]=up[2:]&~up[1:-1]         # kirmizidan yesile
    don_k=np.zeros(n,bool); don_k[2:]=~up[2:]&up[1:-1]         # yesilden kirmiziya
    tdip8=don_y&(lr<=-0.8); tdip6=don_y&(lr>-0.8)&(lr<=-0.6)
    ttep8=don_k&(lr>=0.8); ttep6=don_k&(lr<0.8)&(lr>=0.6)
    def sonuc(i,grup):
        if i+1>=n or i<60: return
        fy=c[i]; hh,ll=h[i+1:i+1+W],l[i+1:i+1+W]; yas=len(hh)/bpd
        def ilk(m_): 
            w=np.flatnonzero(m_); return (w[0]+1)/bpd if len(w) else np.nan
        R.append((sym,grup,B.index[i],yas,ilk(hh>=fy*1.3),ilk(hh>=fy*1.5),ilk(ll<=fy*0.8),ilk(ll<=fy*0.7)))
    for i in range(60,n,taban_adim): sonuc(i,'TABAN rastgele mum')
    for i in np.flatnonzero(tdip8): sonuc(i,'TSI dipten yesil (<=-0.8)')
    for i in np.flatnonzero(tdip6): sonuc(i,'TSI dipten yesil (-0.8..-0.6)')
    for i in np.flatnonzero(ttep8): sonuc(i,'TSI tepeden kirmizi (>=0.8)')
    for i in np.flatnonzero(ttep6): sonuc(i,'TSI tepeden kirmizi (0.6..0.8)')
    for ad,s in S:
        s=np.asarray(s,float); eq=np.zeros(n,bool); eq[1:]=s[1:]==s[:-1]
        bas=eq.copy(); bas[1:]=eq[1:]&~eq[:-1]                   # yana atmanin ilk mumu
        alt=bas&(c>s); ust=bas&(c<s)
        for i in np.flatnonzero(alt): sonuc(i,f'YANA ALT {ad}')
        for i in np.flatnonzero(ust): sonuc(i,f'YANA UST {ad}')
        # birlikte: yana atma ile TSI donusu en fazla 3 mum arayla (olay = ikincisinin mumu)
        for ev,td,tad in ((alt,tdip8|tdip6,'YANA ALT + TSI dipten yesil'),(ust,ttep8|ttep6,'YANA UST + TSI tepeden kirmizi')):
            ei=np.flatnonzero(ev); ti=np.flatnonzero(td)
            if not len(ei) or not len(ti): continue
            son=-10
            for a in ei:
                k=np.searchsorted(ti,a-3); 
                if k<len(ti) and ti[k]<=a+3:
                    j=max(a,ti[k])
                    if j-son>3: sonuc(j,f'{tad} [{ad}]'); son=j
    return R
def rapor(R,baslik):
    R=pd.DataFrame(R,columns=['sym','grup','tarih','yas','u30','u50','d20','d30'])
    def o(x,col,b):
        m=(x[col]<=b)|(x.yas>=b); return (x[m][col]<=b).mean()*100
    S=[baslik,'Yana atma = ZNCR tanimi (SAR bu mum = onceki mum; ALT=fiyatin altinda, UST=ustunde), olay = yana atmanin ilk mumu. TSI = 9/3 + linreg10, donus mumu ve o andaki deger.',
       'Birlikte = yana atma ile TSI donusu en fazla 3 mum arayla. Hedefler gun ici tepe/dip. TABAN = her 5. mum (rastgele karsilastirma).','',
       f"{'grup':58s} {'n':>7s} | {'+%30 7g':>8s} {'+%50 7g':>8s} {'+%50 30g':>9s} {'+%50 90g':>9s} | {'-%20 7g':>8s} {'-%30 30g':>9s}"]
    for g,x in sorted(R.groupby('grup'),key=lambda t:(0 if t[0].startswith('TABAN') else 1 if t[0].startswith('TSI') else 2,t[0])):
        S.append(f"{g:58s} {len(x):7d} | {o(x,'u30',7):7.1f}% {o(x,'u50',7):7.1f}% {o(x,'u50',30):8.1f}% {o(x,'u50',90):8.1f}% | {o(x,'d20',7):7.1f}% {o(x,'d30',30):8.1f}%")
    return '\n'.join(S)
