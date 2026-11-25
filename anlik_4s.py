import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st, anlik
from lrc_4s_test import cek, BAD
g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    B=B.iloc[:-1]                                   # kapanmamis son 4s mumunu at
    if len(B)>=400: R+=anlik.durum(st,B,6,[('4Saat',None,(250,300),26)],sym)
pd.DataFrame(R).to_csv('anlik_4s.csv',index=False); print(len(R))
