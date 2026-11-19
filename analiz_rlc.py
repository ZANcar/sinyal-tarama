# KURU TEST: BTC etiketi. 19.11.2026 12:14 UTC taramasini yeniden uretir (Telegram'a GONDERMEZ).
import datetime, numpy as np, sinyal_tarama_yeni as st
now = int(datetime.datetime(2026, 11, 19, 12, 14, tzinfo=datetime.timezone.utc).timestamp() * 1000)
st.NOW_CUT = now; st.WINDOW_HOURS = 4
host = st.pick_host()
d = {tf: st.klines(host, 'BTCUSDT', tf, st.BARS[tf]) for tf in st.TFS}
b4 = d['4h']; bh, bl, bc = b4.high.values, b4.low.values, b4.close.values
bo = st._sar_ort(bh, bl, bc); bu, bok = st.tsi_up(bc)
uy = bu & bok & (bo == bo) & (bc > np.nan_to_num(bo, nan=np.inf))
st.BTC_UY.update({int(t): bool(u) for t, u in zip(b4.close_time.values, uy)})
print('=====OZET=====')
for s in ('ARKUSDT', 'MARSCOINUSDT'):
    dd = {tf: st.klines(host, s, tf, st.BARS[tf]) for tf in st.TFS}
    for r in st.scan_coin(s, dd, {}, now):
        if r['tip'] == 'LRC':
            print(st.fmt_p(r))
print('=====SON=====')
