# KURU TEST: DIP uyarilari, son 30 gun (Telegram'a GONDERMEZ)
import time, numpy as np
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama_yeni as st, analiz_kesisme as a1
host = st.pick_host(); syms = a1.coin_listesi(host)
now = int(time.time() * 1000); st.NOW_CUT = now; st.WINDOW_HOURS = 24 * 30
ev = []
with ThreadPoolExecutor(6) as ex:
    for s, d in ex.map(lambda s: (s, {'4h': st.klines(host, s, '4h', st.BARS['4h'])}), syms):
        try:
            ev += st.dip_takip(s, d, now)
        except Exception as e:
            print('hata', s, e)
print('=====OZET=====')
L = st.dip_satirlari(ev)
print('\n'.join(L[:60]))
c = [r for r in ev if r['olay'] == 'CIKIS']
for t in ('DIP DONUS', 'DIP KESISME'):
    g = np.array([r['getiri'] for r in c if r['tip'] == t])
    if len(g):
        print(f'{t}: son 30 gunde kapanan {len(g)} islem, ort {g.mean():+.1f}%, kazanan %{(g > 0).mean() * 100:.0f}')
print('=====SON=====')
