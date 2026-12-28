# TEST (bilgi, emir YOK): haftalik LRC75 + haftalik TSI donusu. Long (tarihsel kural) ve short (ayna) karsilastirmasi.
import json, time, requests, numpy as np, pandas as pd
import re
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



HOSTS = ['https://data-api.binance.vision', 'https://api.binance.com', 'https://api1.binance.com', 'https://api2.binance.com']
def kline(sym, aralik, limit):
    for h in HOSTS:
        r = requests.get(h + '/api/v3/klines', params={'symbol': sym, 'interval': aralik, 'limit': limit}, timeout=60)
        if r.status_code == 200:
            return r.json()
    return None

def ema(x, n): return pd.Series(x).ewm(span=n, adjust=False).mean().values
def tsi_vals(c):
    pc = np.diff(c, prepend=np.nan); pc[0] = 0.0
    num = ema(ema(pc, 9), 3); den = ema(ema(np.abs(pc), 9), 3)
    with np.errstate(invalid='ignore', divide='ignore'):
        tsi = np.where(den > 0, num / den, 0.0)
    lr = linreg_end(tsi, 10)
    up = np.zeros(len(c), bool); up[1:] = lr[1:] > lr[:-1]
    return tsi, up

info = requests.get(HOSTS[0] + '/api/v3/exchangeInfo', timeout=60).json()
semboller = [s['symbol'] for s in info['symbols'] if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING' and s.get('isSpotTradingAllowed', True)]
semboller = [s for s in semboller if not re.search(r'(UP|DOWN|BULL|BEAR)USDT$', s)]
print('coin sayisi', len(semboller))

ol = []  # (sym, tur, acilis_tarihi, sonuc, getiri)
for sym in semboller:
    w = kline(sym, '1w', 500); d = kline(sym, '1d', 1000)
    if not w or not d or len(w) < 120: continue
    W = pd.DataFrame(w, columns=['t','o','h','l','c','v','ct','q','n','tb','tq','x'])
    W = W.iloc[:-1]  # son acik hafta disarida
    W[['h','l','c']] = W[['h','l','c']].astype(float)
    W['t'] = pd.to_datetime(W.t, unit='ms')
    D = pd.DataFrame(d, columns=['t','o','h','l','c','v','ct','q','n','tb','tq','x'])
    D[['h','l','c']] = D[['h','l','c']].astype(float); D['t'] = pd.to_datetime(D.t, unit='ms')
    D = D.iloc[:-1]  # acik gun disarida
    hi, lo, up, dn = lrc(W.h.values, W.l.values, 75)
    tsi, tup = tsi_vals(W.c.values)
    n = len(W)
    for i in range(30, n):
        # son 26 hafta icindeki kesisme
        son_up = any(up[j] for j in range(max(1, i - 25), i + 1))
        son_dn = any(dn[j] for j in range(max(1, i - 25), i + 1))
        turn_long = (not tup[i - 1]) and tup[i] and tsi[i - 1] < -0.5    # red->green, -0.5 alti
        turn_short = tup[i - 1] and (not tup[i]) and tsi[i - 1] > 0.5     # green->red, +0.5 ustu
        for tur, kosul in [('LONG', son_up and turn_long), ('SHORT', son_dn and turn_short)]:
            if not kosul: continue
            t0 = W.t.iloc[i]; c0 = W.c.iloc[i]
            # kapanis haftanin SONRASI, gunluk mumlar (30 gun)
            fut = D[(D.t > t0) & (D.t <= t0 + pd.Timedelta(days=30))]
            if len(fut) < 5: continue
            hit = None
            for _, r in fut.iterrows():
                if tur == 'LONG':
                    if r.h >= c0 * 1.20 and r.l <= c0 * 0.85: hit = 'NEG'; break
                    if r.h >= c0 * 1.20: hit = 'POS'; break
                    if r.l <= c0 * 0.85: hit = 'NEG'; break
                else:
                    if r.l <= c0 * 0.80 and r.h >= c0 * 1.15: hit = 'NEG'; break
                    if r.l <= c0 * 0.80: hit = 'POS'; break
                    if r.h >= c0 * 1.15: hit = 'NEG'; break
            ol.append((sym, tur, str(t0.date()), hit or 'BELIRSIZ', round((fut.c.iloc[-1] / c0 - 1) * 100, 2)))
    # taban: her hafta icin ayni 30 gunluk short/long sonucu (kosulsuz)
    if n > 40:
        pass
time.sleep(0)
df = pd.DataFrame(ol, columns=['sym','tur','tarih','sonuc','getiri_30g'])
df.to_csv('short_test_olaylar.csv', index=False)
for tur in ['LONG', 'SHORT']:
    x = df[df.tur == tur]
    pos = (x.sonuc == 'POS').sum(); neg = (x.sonuc == 'NEG').sum(); bel = (x.sonuc == 'BELIRSIZ').sum()
    pl = pos * 20 - neg * 15 + x[x.sonuc == 'BELIRSIZ'].getiri_30g.sum() * (1 if tur == 'LONG' else -1)
    print(f'{tur}: n={len(x)} | poz {pos} | neg {neg} | bel {bel} | toplam P&L (+20/-15, belirsiz getiri isaretli) {pl:.1f}')
