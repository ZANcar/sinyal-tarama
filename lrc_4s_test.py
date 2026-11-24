# TEK SEFERLIK ANALIZ (taramayi etkilemez): 4 saatlik turuncu kesismeden sonra fiyat ilk kez +%50'yi ne zaman gordu
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
import st_main as st
LENS = (20, 50, 75, 100, 150, 200, 250, 300)
BAD = {'COCOS','DREP','S','NPXS','PAX','LUNA','APT','BTTC','WBETH','BNSOL','USDSOLD','WBTC','XAUT','USDS','BTCDOM','BFUSD'}
HOST = 'https://data-api.binance.vision'
def cek(sym):
    out, bas = [], 0
    for _ in range(40):
        for den in range(4):
            try:
                r = requests.get(HOST + '/api/v3/klines', params=dict(symbol=sym, interval='4h', limit=1000, startTime=bas), timeout=30)
                if r.status_code == 200: break
            except Exception: pass
            time.sleep(2)
        else: return None
        k = r.json()
        if not k: break
        out += k
        bas = k[-1][0] + 1
        if len(k) < 1000: break
    if len(out) < 600: return None
    d = np.array([[x[0], float(x[2]), float(x[3]), float(x[4])] for x in out])
    return sym, d
def olc(item):
    sym, d = item
    t, h, l, c = d[:, 0], d[:, 1], d[:, 2], d[:, 3]
    n = len(c); sinir = t[-1] - 365 * 86400000
    R = []
    for ln in LENS:
        if n < ln + 10: continue
        _, _, up, dn = st.lrc(h, l, ln)
        for i in up[up >= ln]:
            w = h[i + 1:] >= c[i] * 1.5
            gun = (t[i + 1 + int(np.argmax(w))] - t[i]) / 86400000 if w.any() else np.inf
            R.append((ln, gun, (t[-1] - t[i]) / 86400000))
    return R
def main():
    g = pd.read_csv('gunluk.csv.gz', usecols=['sym'])
    syms = sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
    print(len(syms), 'coin')
    with ThreadPoolExecutor(8) as ex: veri = [v for v in ex.map(cek, syms) if v]
    print(len(veri), 'coin 4s verisi')
    R = []
    for v in veri: R += olc(v)
    R = pd.DataFrame(R, columns=['ln', 'gun', 'yas'])
    S = ['4 SAATLIK turuncu kesisme kapanisindan sonra ILK +%50 (sure siniri yok, en az 1 yillik kesismeler, Binance spot)',
         'LRC     n   | <=3g  <=7g  <=30g <=90g <=365g  (her sure o sureyi doldurmus kesismelerle; son 1 yil dahil)']
    for ln, x in R.groupby('ln'):
        o = []
        for b in (3, 7, 30, 90, 365):
            y = x[(x.gun <= b) | (x.yas >= b)]
            o.append(f'%{(y.gun <= b).mean() * 100:3.0f}')
        S.append(f'LRC{ln:<4d}{len(x):5d} | ' + '  '.join(o))
    open('lrc_4s_sonuc.txt', 'w').write('\n'.join(S) + '\n'); print('\n'.join(S))
if __name__ == '__main__': main()
