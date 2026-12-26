# TEK SEFERLIK ANALIZ (taramayi etkilemez, emir yok). kullanici istegi 03.12.2026.
# roan-maverick/tradingview-indicator-for-ai-agents "ai-agent-lens.pine" varsayilan ayarlariyla birebir kopya:
# skor (trend/momentum/guc/hacim/HTF 20'ser), esik 70 yukari kesisme, rejim filtresi (TREND_DOWN'da long yok,
# TREND_UP'ta short yok, HIGH_VOL'de sinyal yok), giris = sinyal mumu kapanisi, stop 1.5*ATR14, T1 1.5R (kapatmaz), T2 3R kapatir,
# once stop kontrol, giris mumu kontrol edilmez, ters sinyal acik islemi kapanisla degistirir, ayni yon sinyali yok sayilir.
# Kullanim: python ailens_test.py <tf>   (15m 1h 4h 1d 1w)
import sys, time, numpy as np, pandas as pd, requests
try:
    from numba import njit
except ImportError:
    def njit(**k): return lambda f: f
from concurrent.futures import ThreadPoolExecutor

TF = sys.argv[1]
HOST = 'https://data-api.binance.vision'
BAD = {'COCOS','DREP','S','NPXS','PAX','LUNA','APT','BTTC','WBETH','BNSOL','USDSOLD','WBTC','XAUT','USDS','BTCDOM','BFUSD'}
STABLE = {'USDC','FDUSD','TUSD','USDP','DAI','EUR','AEUR','USDE','BUSD','PAXG','XUSD','USD1','RLUSD','EURI'}
TF_SEC = {'15m': 900, '1h': 3600, '4h': 14400, '1d': 86400, '1w': 604800}[TF]
FEE = 0.001   # gidis-donus %0.1 (vadeli taker 0.05% x2), sadece "komisyonlu" sutunu icin

def cek(sym):
    out, bas = [], 0
    for _ in range(2000):
        r = None
        for den in range(4):
            try:
                r = requests.get(HOST + '/api/v3/klines', params=dict(symbol=sym, interval=TF, limit=1000, startTime=bas), timeout=30)
                if r.status_code in (200, 400): break
            except Exception: pass
            time.sleep(2 + 3 * den)
        if r is None or r.status_code != 200: break
        k = r.json()
        if not k: break
        out += k
        bas = k[-1][0] + 1
        if len(k) < 1000: break
    now = int(time.time() * 1000)
    out = [x for x in out if x[6] < now]          # sadece kapanmis mumlar
    if len(out) < 260: return None
    d = np.array([[x[0], float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5])] for x in out])
    return sym, d

# ---------------- Pine ta.* kopyalari ----------------
def sma_seed_ema(x, n, alpha):
    o = np.full(len(x), np.nan); s = None; start = None
    for i in range(len(x)):
        if np.isnan(x[i]):
            continue
        if start is None: start = i
        if s is None:
            if i - start + 1 >= n:
                s = np.mean(x[i - n + 1:i + 1]); o[i] = s
        else:
            s = alpha * x[i] + (1 - alpha) * s; o[i] = s
    return o
def ema(x, n): return sma_seed_ema(x, n, 2.0 / (n + 1))
def rma(x, n): return sma_seed_ema(x, n, 1.0 / n)

def ind(o, h, l, c, v):
    n = len(c)
    pc = np.r_[np.nan, c[:-1]]
    tr = np.where(np.isnan(pc), h - l, np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc))))
    atr = rma(tr, 14)
    e20, e50, e200 = ema(c, 20), ema(c, 50), ema(c, 200)
    ch = np.r_[np.nan, np.diff(c)]
    up_ = rma(np.where(np.isnan(ch), np.nan, np.maximum(ch, 0)), 14)
    dn_ = rma(np.where(np.isnan(ch), np.nan, np.maximum(-ch, 0)), 14)
    with np.errstate(divide='ignore', invalid='ignore'):
        rsi = np.where(dn_ == 0, 100.0, np.where(up_ == 0, 0.0, 100 - 100 / (1 + up_ / dn_)))
    rsi[np.isnan(up_) | np.isnan(dn_)] = np.nan
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    uph = np.r_[np.nan, np.diff(h)]; dnl = np.r_[np.nan, -np.diff(l)]
    pdm = np.where((uph > dnl) & (uph > 0), uph, 0.0); mdm = np.where((dnl > uph) & (dnl > 0), dnl, 0.0)
    pdm[0] = np.nan; mdm[0] = np.nan
    trur = rma(np.r_[np.nan, tr[1:]], 14)
    with np.errstate(divide='ignore', invalid='ignore'):
        dip = 100 * rma(pdm, 14) / trur; dim = 100 * rma(mdm, 14) / trur
        adx = 100 * rma(np.abs(dip - dim) / np.where(dip + dim == 0, 1, dip + dim), 14)
    # ta.percentrank(atr,100): onceki 100 degerin kacinin <= simdiki oldugu (%)
    pr = np.full(n, np.nan)
    if n > 100:
        W = np.lib.stride_tricks.sliding_window_view(atr, 100)[:-1]     # W[j] = atr[j..j+99], simdiki = j+100
        cur = atr[100:]
        pr[100:] = (W <= cur[:, None]).sum(1) * 1.0
        pr[100:][np.isnan(W).any(1) | np.isnan(cur)] = np.nan
    va = pd.Series(v).rolling(20).mean().values
    with np.errstate(divide='ignore', invalid='ignore'):
        rv = np.where(va > 0, v / va, np.nan)
    e200_5 = np.r_[np.full(5, np.nan), e200[:-5]]
    return atr, e20, e50, e200, rsi, hist, dip, dim, adx, pr, rv, e200_5

def htf_bias(t, c):
    """HTF=240 (4S). Grafik 4S ve ustundeyse 0 (N/A). Aksi halde onceki KAPANMIS 4S mumunun kapanisi vs EMA50."""
    if TF_SEC >= 14400: return np.zeros(len(c))
    s = pd.Series(c, index=pd.to_datetime(t, unit='ms'))
    h4 = s.resample('4h', label='left', closed='left').last().dropna()
    e = ema(h4.values, 50)
    b = np.where(h4.values > e, 1.0, np.where(h4.values < e, -1.0, 0.0)); b[np.isnan(e)] = 0.0
    bias = pd.Series(b, index=h4.index).shift(1)           # [1] + lookahead_on = bir onceki 4S mumu
    k = s.index.floor('4h')
    return bias.reindex(k).fillna(0).values

def skorlar(o, h, l, c, v, t):
    atr, e20, e50, e200, rsi, hist, dip, dim, adx, pr, rv, e200_5 = ind(o, h, l, c, v)
    hb = htf_bias(t, c)
    histp = np.r_[np.nan, hist[:-1]]
    L = (7 * (e20 > e50) + 7 * (e50 > e200) + 6 * (c > e20)
         + np.where(rsi > 50, np.where(rsi >= 75, 4, 10), 0) + 5 * (hist > 0) + 5 * (hist > histp)
         + 10 * (dip > dim) + 10 * (adx >= 20)
         + np.where(c > o, np.where(rv >= 1.5, 20, np.where(rv >= 1.0, 12, np.where(np.isnan(rv), 0, 6))), 0)
         + np.where(hb > 0, 20, np.where(hb == 0, 10, 0)))
    S = (7 * (e20 < e50) + 7 * (e50 < e200) + 6 * (c < e20)
         + np.where(rsi < 50, np.where(rsi <= 25, 4, 10), 0) + 5 * (hist < 0) + 5 * (hist < histp)
         + 10 * (dim > dip) + 10 * (adx >= 20)
         + np.where(c < o, np.where(rv >= 1.5, 20, np.where(rv >= 1.0, 12, np.where(np.isnan(rv), 0, 6))), 0)
         + np.where(hb < 0, 20, np.where(hb == 0, 10, 0)))
    hv = pr >= 90
    tup = (c > e200) & (e200 > e200_5) & (adx >= 20)
    tdn = (c < e200) & (e200 < e200_5) & (adx >= 20)
    reg = np.where(hv, 3, np.where(tup, 1, np.where(tdn, 2, 0)))   # 1 UP 2 DOWN 3 HIGHVOL 0 RANGE
    Lp = np.r_[0, L[:-1]]; Sp = np.r_[0, S[:-1]]
    ls = (L >= 70) & (Lp < 70) & (reg != 2) & (reg != 3)
    ss = (S >= 70) & (Sp < 70) & (reg != 1) & (reg != 3)
    both = ls & ss; ls &= ~both; ss &= ~both
    ls[:210] = False; ss[:210] = False   # isinma (EMA200 + ATR yuzdelik)
    return ls, ss, atr

@njit(cache=True)
def sim(h, l, c, ls, ss, atr):
    # cikti: giris_i, cikis_i, yon, giris, stop, sonuc_R, durum(0 stop,1 stopT1,2 T2,3 ters,4 acik), t1 gordu
    out = []
    pos = 0; e = 0.0; st = 0.0; R = 0.0; t1 = 0.0; t2 = 0.0; ei = -1; t1h = False
    n = len(c)
    for i in range(n):
        if pos != 0 and i > ei:
            if pos == 1:
                if l[i] <= st:
                    out.append((ei, i, 1, e, st, -1.0, 1 if t1h else 0, t1h)); pos = 0
                elif h[i] >= t2:
                    out.append((ei, i, 1, e, st, 3.0, 2, True)); pos = 0
                elif h[i] >= t1:
                    t1h = True
            else:
                if h[i] >= st:
                    out.append((ei, i, -1, e, st, -1.0, 1 if t1h else 0, t1h)); pos = 0
                elif l[i] <= t2:
                    out.append((ei, i, -1, e, st, 3.0, 2, True)); pos = 0
                elif l[i] <= t1:
                    t1h = True
        yon = 1 if ls[i] else (-1 if ss[i] else 0)
        if yon != 0 and yon != pos and not np.isnan(atr[i]) and atr[i] > 0:
            if pos != 0:   # ters sinyal: acik islem bu mumun kapanisindan kapanir
                out.append((ei, i, pos, e, st, pos * (c[i] - e) / R, 3, t1h))
            pos = yon; e = c[i]; R = 1.5 * atr[i]; st = e - pos * R
            t1 = e + pos * 1.5 * R; t2 = e + pos * 3.0 * R; ei = i; t1h = False
    if pos != 0:
        out.append((ei, n - 1, pos, e, st, pos * (c[n - 1] - e) / R, 4, t1h))
    return out

def isle(item):
    sym, d = item
    t, o, h, l, c, v = d.T
    ls, ss, atr = skorlar(o, h, l, c, v, t)
    rows = []
    for (ei, xi, yon, e, st, r, du, t1h) in sim(h, l, c, ls, ss, atr):
        Rd = abs(e - st)
        rows.append((sym, int(t[ei]), int(t[xi]), yon, e, Rd / e * 100, r, r - FEE * e / Rd, du, t1h))
    return rows

def ozet(x, ad):
    kap = x[x.durum != 4]; ac = x[x.durum == 4]
    pz = (kap.R > 0).sum(); ng = (kap.R <= 0).sum()
    yuz = (x.R * x.risk_pct).sum()
    return (f'{ad:<14s} n={len(x):6d} | +{pz:6d}  -{ng:6d}  ?{len(ac):4d} | kazanma %{pz / max(1, len(kap)) * 100:4.1f} | '
            f'toplam R brut {x.R.sum():+9.1f}  komisyonlu {x.R_net.sum():+9.1f} | islem basi R {x.R.mean():+.3f} / net {x.R_net.mean():+.3f} | '
            f'toplam %(kaldiracsiz, tek pozisyon toplami) {yuz:+.0f}')

def main():
    g = pd.read_csv('gunluk.csv.gz', usecols=['sym'])
    syms = sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD and s[:-4] not in STABLE)
    print(TF, len(syms), 'sembol deneniyor', flush=True)
    R = []; ncoin = 0
    with ThreadPoolExecutor(8) as ex:
        for it in ex.map(cek, syms):
            if it is None: continue
            ncoin += 1
            R += isle(it)
            if ncoin % 50 == 0: print(ncoin, 'coin', len(R), 'islem', flush=True)
    X = pd.DataFrame(R, columns=['sym', 'giris_t', 'cikis_t', 'yon', 'giris', 'risk_pct', 'R', 'R_net', 'durum', 't1'])
    X.to_csv(f'ailens_{TF}.csv.gz', index=False)
    X['yil'] = pd.to_datetime(X.giris_t, unit='ms').dt.year
    S = [f'=====AILENS {TF}=====', f'AI AGENT LENS varsayilan ayarlar - {TF} - {ncoin} coin (Binance spot, tum gecmis)',
         'durum: + = karla kapandi, - = zararla kapandi, ? = hala acik (belirsiz). R = stop mesafesi (1.5 ATR).',
         ozet(X, 'HEPSI'), ozet(X[X.yon == 1], 'LONG'), ozet(X[X.yon == -1], 'SHORT'),
         'cikis turu: ' + ', '.join(f'{k}={(X.durum == i).sum()}' for i, k in enumerate(['stop', 'T1 sonrasi stop', 'T2 (+3R)', 'ters sinyal', 'acik'])),
         f'T1 (+1.5R) goren islemlerin orani: %{X.t1.mean() * 100:.1f}  | ortalama stop mesafesi %{X.risk_pct.mean():.2f}',
         'YIL bazinda (giris yili):']
    for y, xx in X.groupby('yil'): S.append(ozet(xx, str(y)))
    S.append(f'=====SON {TF}=====')
    txt = '\n'.join(S); print(txt)
    open(f'ailens_{TF}.txt', 'w').write(txt + '\n')

if __name__ == '__main__': main()
