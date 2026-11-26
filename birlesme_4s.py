import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st, birlesme_test as bt
from lrc_4s_test import cek, BAD
g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    R+=bt.calis(st,B,6,sym)
open('birlesme_4s_sonuc.txt','w').write(bt.rapor(R,f'SAR BIRLESME - 4 SAATLIK ({len(veri)} coin)'))
