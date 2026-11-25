# TEK SEFERLIK ANALIZ: VIX / maliyet tavani - 4s LRC250/300
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st, vix_maliyet as vm
from lrc_4s_test import cek, BAD
vix=vm.vix_yukle('vix.csv'); g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    if len(B)>=1500: R+=vm.calis_sat(st,B,6,[('4Saat',None,(250,300),26,0.3)],vix,sym)
open('vsat_4s_sonuc.txt','w').write(vm.rapor_sat(R,f'VIX satis testi - 4 saatlik ({len(veri)} coin)'))
