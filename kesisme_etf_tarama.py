# ANALIZ/BILGI (emir YOK): UVXY/SVXY gunluk LRC300 ve haftalik LRC75 kesismeleri -> kesisme_etf_olaylar.json
# Kesisme: yuksek LRC - dusuk LRC isaret degisimi (turuncu = yukari, yesil = asagi). Ana tarama ile ayni hesap.
import json, numpy as np, pandas as pd
def linreg_end(y, n):
    y = np.asarray(y, float)
    out = np.full(len(y), np.nan)
    if len(y) < n:
        return out
    x = np.arange(n, dtype=float)
    xm = x.mean()
    sxx = ((x - xm) ** 2).sum()
    sy = np.convolve(y, np.ones(n), 'valid')
    sxy = np.correlate(y, x, 'valid')
    ym = sy / n
    slope = (sxy - n * xm * ym) / sxx
    out[n - 1:] = ym + slope * (n - 1 - xm)
    return out


def lrc(high, low, n):
    hi, lo = linreg_end(high, n), linreg_end(low, n)
    d = hi - lo
    with np.errstate(invalid='ignore'):
        up = np.where((d[1:] > 0) & (d[:-1] <= 0))[0] + 1      # crossover  = TURUNCU
        dn = np.where((d[1:] < 0) & (d[:-1] >= 0))[0] + 1      # crossunder = YESIL
    return hi, lo, up, dn



v = pd.read_csv('vix_gecmis.csv'); v['tarih'] = pd.to_datetime(v.DATE, format='%m/%d/%Y')
vix_son = (v.tarih.max().date().isoformat(), float(v.set_index('tarih').CLOSE.sort_index().iloc[-1]))
e = pd.read_csv('uvxy_svxy_gunluk.csv'); e['tarih'] = pd.to_datetime(e.tarih); e['f'] = e['adj close'] / e['close']
olaylar = []
for s in ['UVXY', 'SVXY']:
    B = e[e.sym == s].dropna(subset=['close']).set_index('tarih'); B = B[B.index >= pd.Timestamp('2011-10-03')]
    B = pd.DataFrame({'high': B.high * B.f, 'low': B.low * B.f, 'close': B['adj close']})
    W = B.resample('W-SUN').agg({'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    for lab, X, n in [('GUNLUK LRC300', B, 300), ('HAFTALIK LRC75', W, 75)]:
        _, _, up, dn = lrc(X.high.values.astype(float), X.low.values.astype(float), n)
        for d, k in [(d, 'TURUNCU') for d in X.index[up]] + [(d, 'YESIL') for d in X.index[dn]]:
            olaylar.append({'sinyal': s, 'tf': lab, 'tarih': d.date().isoformat(), 'tur': k})
json.dump({'vix_son': vix_son, 'olaylar': olaylar}, open('kesisme_etf_olaylar.json', 'w'), ensure_ascii=False, indent=1)
print('VIX son', vix_son, '| olay sayisi', len(olaylar))
