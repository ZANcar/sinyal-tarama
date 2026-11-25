# TEK SEFERLIK ANALIZ: 4 saatlik LRC250/300 kesismeleri icin giris/cikis testi (cikis_motor ile)
import pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
import st_main as st, cikis_motor as cm
from lrc_4s_test import cek, BAD
def main():
    g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
    syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
    with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
    print(len(veri),'coin')
    R=[]; RS=[]
    for sym,d in veri:
        B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
        if len(B)<1500: continue
        R+=cm.calis(st,B,6,[('4Saat',None,(250,300),26)],sym)
        RS+=cm.calis_sabit(st,B,6,[('4Saat',None,(250,300),26)],sym)
    open('sabit_4s_sonuc.txt','w').write(cm.rapor_sabit(RS,'4 SAATLIK LRC250/300: sabit kar hedefi + stop'))
    pd.DataFrame(R).to_csv('cikis_4s.csv.gz',index=False)
    open('cikis_4s_sonuc.txt','w').write(cm.rapor(R,'4 SAATLIK verisiyle: 4Saat LRC250/300 (yesil yok penceresi 26 bar, hareket 20 bar, tetik/cikis 4s SAR)'))
if __name__=='__main__': main()
