# TEK SEFERLIK KONTROL: 2ZUSDT 4S son mumlarda SAR degerleri (ZNCR ile Uludag farki icin)
import numpy as np, pandas as pd, sinyal_tarama as st, analiz_filtre as af
host = st.pick_host()
df = st.klines(host, '2ZUSDT', '4h', 400)
h, l, c, o = df.high.values, df.low.values, df.close.values, df.open.values
s = {'PSAR .02/.02': st.pine_sar(h, l, c, .02, .02, .2), 'Slow .01/.01': st.pine_sar(h, l, c, .01, .01, .2),
     'Moderate .01/.02': st.pine_sar(h, l, c, .01, .02, .2), 'Fast .01/.03': st.pine_sar(h, l, c, .01, .03, .2),
     'Linear .02/.01/.1': st.pine_sar(h, l, c, .02, .01, .1), 'Lucid': af.lucid_sar(h, l),
     'sar2 .03/.03': st.pine_sar(h, l, c, .03, .03, .2)}
out = pd.DataFrame({'zaman(UTC)': pd.to_datetime(df.time.values, unit='ms'), 'open': o, 'high': h, 'low': l, 'close': c, **s}).tail(10)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 20)
print('=====OZET=====\n' + out.to_string(index=False, float_format=lambda x: f'{x:.5f}') + '\n=====SON=====')
