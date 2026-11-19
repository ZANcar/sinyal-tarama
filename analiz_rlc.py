import numpy as np, pandas as pd, sinyal_tarama as st, analiz_filtre as af, analiz_piyasa as ap
host = st.pick_host()
print('=====OZET=====')
for s in ('BTCUSDT', 'ARKUSDT'):
    d = st.klines(host, s, '4h', 1500)
    b = ap.btc_baglam(d, '4h').tail(3)
    f = af.filtreler(d)
    print(s, 'son 4S mumlar:', [(f'{t:%d.%m %H}', round(c, 5)) for t, c in zip(pd.to_datetime(d.time.values[-3:], unit='ms'), d.close.values[-3:])])
    print('   uyum/donus/birles:', b[['btc_uyum', 'btc_donus', 'btc_birles']].values.tolist(), '| SAR ort', [round(x, 5) for x in f['ort'][-3:]])
    if s == 'ARKUSDT':
        hi, lo, up, dn = st.lrc(d.high.values, d.low.values, 300)
        print('   bantlar', round(hi[-1], 4), round(lo[-1], 4), '| son kesismeler turuncu', [str(pd.to_datetime(d.time.values[i], unit='ms')) for i in up[-3:]], 'yesil', [str(pd.to_datetime(d.time.values[i], unit='ms')) for i in dn[-3:]])
print('=====SON=====')
