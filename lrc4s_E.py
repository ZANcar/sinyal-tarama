# TEK SEFERLIK ANALIZ (taramayi etkilemez) 03.12.2026 kullanici istegi:
# Saatlik taramadaki 4 SAAT LRC300 LONG sinyali (kesisme + 30 mum icinde ilk LONG kosulu, main ile ayni) -> E kurali
# A) +%50 hedef, +%20 gorulunce stop girise, stop -%50 (simdiki E)   B) +%20 hedef, stop -%50
# Karsilastirma: ayni coinlerde rastgele 4s mumlarda giris.
import time, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
import st_main as st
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
        out += k; bas = k[-1][0] + 1
        if len(k) < 1000: break
    if len(out) < 600: return None
    return sym, np.array([[x[0], float(x[2]), float(x[3]), float(x[4])] for x in out])
def E(h, l, c, k, tp, be):
    fy = c[k]; stp = fy * 0.5; kor = False
    for i in range(k + 1, len(c)):
        if kor: stp = max(stp, fy)
        if l[i] <= stp: return (stp if h[i] >= stp else c[i]) / fy - 1, i
        if h[i] >= fy * (1 + tp): return tp, i
        if be and h[i] >= fy * 1.2: kor = True
    return np.nan, len(c) - 1
def olc(item):
    sym, d = item
    t, h, l, c = d[:, 0], d[:, 1], d[:, 2], d[:, 3]; n = len(c); ln = 300
    R = []
    if n < ln + 60: return R
    hi, lo, up, dn = st.lrc(h, l, ln)
    allc = np.sort(np.concatenate([up, dn]))
    for idx, i in enumerate(allc):
        if i < ln + st.SLOPE_K: continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = next((kk for kk in range(i, min(nxt, i + st.TAKIP_BARS['4h'] + 1)) if st.sinif(hi, lo, c, kk) == 'LONG'), None)
        if k is None or k >= n - 1: continue
        a, ia = E(h, l, c, k, 0.5, True); b, ib = E(h, l, c, k, 0.2, False)
        R.append(dict(tip='sinyal', sym=sym, t=t[k], renk='turuncu' if i in set(up) else 'yesil', A=a, B=b, gunA=(t[ia]-t[k])/864e5, gunB=(t[ib]-t[k])/864e5))
    rng = np.random.default_rng(sum(sym.encode()) * 7919)
    for k in rng.integers(ln, n - 1, 30):
        a, ia = E(h, l, c, k, 0.5, True); b, ib = E(h, l, c, k, 0.2, False)
        R.append(dict(tip='rastgele', sym=sym, t=t[k], renk='', A=a, B=b, gunA=(t[ia]-t[k])/864e5, gunB=(t[ib]-t[k])/864e5))
    return R
def sat(p, ad):
    return f"{ad:28s} n={len(p):5d} | poz {(p>0).sum():5d} neg {(p<0).sum():5d} basabas {(p==0).sum():4d} belirsiz {p.isna().sum():4d} | TOPLAM {p.sum():+8.1f} | islem basi %{p.mean()*100:+5.1f}"
def main():
    g = pd.read_csv('gunluk.csv.gz', usecols=['sym'])
    syms = sorted(s for s in g.sym.unique() if s.endswith('USDT') and s[:-4] not in BAD)
    with ThreadPoolExecutor(8) as ex: veri = [v for v in ex.map(cek, syms) if v]
    R = []
    for v in veri: R += olc(v)
    R = pd.DataFrame(R); R['yil'] = pd.to_datetime(R.t, unit='ms').dt.year
    R.to_csv('lrc4s_E.csv.gz', index=False)
    S = [f'4 SAAT LRC300 LONG sinyali (saatlik tarama kosulu) -> E kurali. {len(veri)} coin, Binance spot 4s, tum gecmis. Sure siniri yok.',
         'A = +%50 hedef (+%20 gorulunce stop girise), stop -%50 | B = +%20 hedef, stop -%50 | belirsiz = hala acik', '']
    for ad, x in (('SINYAL (tumu)', R[R.tip=='sinyal']), ('  turuncu kesisme', R[(R.tip=='sinyal')&(R.renk=='turuncu')]),
                  ('  yesil kesisme', R[(R.tip=='sinyal')&(R.renk=='yesil')]), ('RASTGELE', R[R.tip=='rastgele'])):
        S.append(sat(x.A, ad + ' A +%50')); S.append(sat(x.B, ad + ' B +%20'))
        S.append(f"{'':28s} sure medyan gun: A {x.gunA[x.A.notna()].median():.0f}  B {x.gunB[x.B.notna()].median():.0f}")
    S.append('\nSon 2 yil (2025-2026):')
    for ad, x in (('SINYAL', R[(R.tip=='sinyal')&(R.yil>=2025)]), ('RASTGELE', R[(R.tip=='rastgele')&(R.yil>=2025)])):
        S.append(sat(x.A, ad + ' A +%50')); S.append(sat(x.B, ad + ' B +%20'))
    S.append('\nYillara gore SINYAL (poz/neg toplam) A | B:')
    for y, x in R[R.tip=='sinyal'].groupby('yil'):
        S.append(f"{y}: A {(x.A>0).sum()}/{(x.A<0).sum()} {x.A.sum():+.1f} | B {(x.B>0).sum()}/{(x.B<0).sum()} {x.B.sum():+.1f}   rastgele A islem basi %{R[(R.tip=='rastgele')&(R.yil==y)].A.mean()*100:+.1f} B %{R[(R.tip=='rastgele')&(R.yil==y)].B.mean()*100:+.1f}")
    open('lrc4s_E_sonuc.txt', 'w').write('\n'.join(S) + '\n'); print('\n'.join(S))
if __name__ == '__main__': main()
