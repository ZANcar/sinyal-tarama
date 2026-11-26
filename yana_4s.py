import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st, yana_test as yt
from lrc_4s_test import cek, BAD
g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    R+=yt.calis(st,B,6,sym,taban_adim=30)
open('yana_4s_sonuc.txt','w').write(yt.rapor(R,f'YANA ATAN SAR + TSI - 4 SAATLIK ({len(veri)} coin; TABAN her 30. mum)'))
