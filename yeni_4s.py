# TEK SEFERLIK ANALIZ: 4s LRC250/300 icin zaman stopu / yarim satis secenekleri
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_main as st, cikis_motor as cm
from lrc_4s_test import cek, BAD
g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
with ThreadPoolExecutor(8) as ex: veri=[v for v in ex.map(cek,syms) if v]
R=[]
for sym,d in veri:
    B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0],unit='ms'))
    if len(B)>=1500: R+=cm.calis_yeni(st,B,6,(250,300),'4Saat',sym)
open('yeni_4s_sonuc.txt','w').write(cm.rapor_yeni(R,f'4 SAATLIK: zaman stopu / yarim satis ({len(veri)} coin)'))
