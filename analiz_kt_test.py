# KURU TEST: ana daldaki kagit takip kodu (sinyal_tarama_yeni.py). Telegram'a GONDERMEZ.
import time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama_yeni as st
import analiz_kesisme as a1
host = st.pick_host()
syms = a1.coin_listesi(host)
now_ms = int(time.time() * 1000); st.NOW_CUT = now_ms
st.WINDOW_HOURS = 24 * 60          # son 60 gundeki olaylari goster (normalde 4 saat)
def load(s):
    return s, {tf: st.klines(host, s, tf, st.BARS[tf]) for tf in st.TFS}
ol, ac, t0 = [], [], time.time()
with ThreadPoolExecutor(6) as ex:
    for s, d in ex.map(load, syms):
        if any(v is None for v in d.values()):
            continue
        try:
            a, b = st.kagit_takip(s, d, now_ms); ol += a; ac += b
        except Exception as e:
            print('hata', s, e)
print('sure', round(time.time() - t0), 'sn')
print('=====OZET=====')
print('\n'.join(st.kt_satirlari(ol, ac, True)))
c = [r for r in ol if r['tip'] == 'CIKIS']
if c:
    g = np.array([r['getiri'] for r in c]); print(f'\nson 60 gunde kapanan {len(c)} islem: ort {g.mean():+.1f}%, med {np.median(g):+.1f}%, kazanan %{(g>0).mean()*100:.0f}')
print('=====SON=====')
