# Kuru test: ana dala eklenecek olay_takip fonksiyonu (st_yeni.py) butun coinlerde, son ~500 gun. Emir YOK.
import time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import st_yeni as st
st.WINDOW_HOURS = 24 * 500
host = st.pick_host()
info = st.get_json(host, '/api/v3/exchangeInfo')
syms = sorted(x['symbol'] for x in info['symbols'] if x['status'] == 'TRADING' and x['quoteAsset'] == 'USDT' and x['baseAsset'] not in st.STABLE)
now = int(time.time() * 1000); st.NOW_CUT = now
def load(s):
    return s, {tf: st.klines(host, s, tf, st.BARS[tf]) for tf in ('1d', '1w')}
_, b = load('BTCUSDT')
for tf in ('1d', '1w'):
    d = b[tf]; h, l, c = d.high.values, d.low.values, d.close.values
    o = st._sar_ort(h, l, c); u, k = st.tsi_up(c)
    st.BTC_TF_UY[tf] = (d.close_time.values, u & k & (o == o) & (c > np.nan_to_num(o, nan=np.inf)))
O, A = [], []
with ThreadPoolExecutor(6) as ex:
    for s, d in ex.map(load, syms):
        try:
            a, bb = st.olay_takip(s, d, now); O += a; A += bb
        except Exception as e:
            print('hata', s, e)
print('=====OLAY=====')
for r in O:
    print('OLAY', r['tf'], r['sym'], r['olay'], pd.Timestamp(int(r['giris_t']), unit='ms').date(), '/'.join(map(str, r['lns'])), r.get('neden', ''), round(r.get('getiri', 0), 1))
for r in A:
    print('ACIK', r['tf'], r['sym'], pd.Timestamp(int(r['giris_t']), unit='ms').date(), '/'.join(map(str, r['lns'])), round(r['getiri'], 1), r['gecen'])
print('ornek mesaj:')
print('\n'.join(st.ok_satirlari([x for x in O if x['olay']=='GIRIS'][-3:]+[x for x in O if x['olay']=='CIKIS'][-3:], A, True)))
print('=====SON=====')
