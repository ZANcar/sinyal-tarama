# TEK SEFERLIK ANALIZ: iz suren mum-yarisi stopu. Gunluk kesisme -> 4s takip ; 4s kesisme -> 1s takip
import sys, time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
import st_main as st, cikis_motor as cm
from lrc_4s_test import BAD
HOST='https://data-api.binance.vision'
def cek(arg):
    sym,iv=arg; out,bas=[],0
    for _ in range(200):
        for den in range(4):
            try:
                r=requests.get(HOST+'/api/v3/klines',params=dict(symbol=sym,interval=iv,limit=1000,startTime=bas),timeout=30)
                if r.status_code==200: break
            except Exception: pass
            time.sleep(2)
        else: return None
        k=r.json()
        if not k: break
        out+=[(x[0],float(x[2]),float(x[3]),float(x[4])) for x in k]; bas=k[-1][0]+1
        if len(k)<1000: break
    if len(out)<2000: return None
    d=np.array(out); return sym,d
def main(mod):
    iv,bpd,ay=('4h',6,[('Gunluk','D',(50,75),26)]) if mod=='gunluk' else ('1h',24,[('4Saat','4h',(250,300),26)])
    g=pd.read_csv('gunluk.csv.gz',usecols=['sym'])
    syms=sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
    R=[]; say=0
    with ThreadPoolExecutor(8) as ex:
        for v in ex.map(cek,[(s,iv) for s in syms]):
            if not v: continue
            sym,d=v; say+=1
            B=pd.DataFrame(d[:,1:],columns=['high','low','close'],index=pd.to_datetime(d[:,0].astype('int64'),unit='ms'))
            try: R+=cm.calis_iz2(st,B,bpd,ay,sym)
            except Exception as e: print(sym,e)
    print(say,'coin')
    open(f'iz2_{mod}_sonuc.txt','w').write(cm.rapor_iz2(R,f'{ay[0][0]} kesisme, takip {iv} kapanis ({say} coin)'))
if __name__=='__main__': main(sys.argv[1])
