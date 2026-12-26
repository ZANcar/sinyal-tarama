# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru (kullanici): Gunluk LONG + HEPSI UYUMLU girisinden sonra ZIRVEYE en yakin cikis hangi kural?
# Olcu: yakalama orani = getiri / (girisle 120 gun icindeki zirve arasi hareket); zirveden geri verilen.
# Cikislar (hepsi en fazla 120 gun, kaldiracsiz, komisyon %0.1):
#   B : gunluk kapanis G SAR ort altinda
#   E1: haftalik kapanis H SAR ort altinda (kapanan hafta)
#   E2: tepeden -%25 iz suren stop   | E3: tepeden -%15 iz suren stop
#   E4: ust uste 2 gunluk kapanis G SAR ort altinda
#   E5: +%30'a kadar stop giristeki G SAR ort; +%30 gorulunce 4S'e gec: 4S TSI kirmizi VE 4S kapanis 4S SAR ort altinda -> cik
#   E6: +%20 gorulduktan sonra gunluk TSI kirmiziya donunce cik (oncesinde stop giristeki G SAR ort)
# Karsilastirma: ayni cikislar RASTGELE gunlerde (giris filtresi yok).
import time, zlib
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af

KOM = 0.1
MAXG = 120
CIK = ('B', 'E1', 'E2', 'E3', 'E4', 'E5', 'E6')


def hazirla(d):
    D, W, F = d['1d'], d['1w'], d['4h']
    fd = af.filtreler(D)
    fw = af.filtreler(W)
    ff = af.filtreler(F)
    return dict(
        o=D.open.values, h=D.high.values, l=D.low.values, c=D.close.values, ct=D.close_time.values, tm=D.time.values,
        ort=fd['ort'], tsi=fd['tsi'], tsiok=fd['tsi_ok'],
        wct=W.close_time.values, wc=W.close.values, wort=fw['ort'],
        fct=F.close_time.values, fo=F.open.values, fh=F.high.values, fl=F.low.values, fc=F.close.values,
        fort=ff['ort'], ftsi=ff['tsi'], ftok=ff['tsi_ok'])


def islem(X, k):
    """giris: gunluk k kapanisi. Her cikis icin (getiri, gun)."""
    o, h, l, c, ort = X['o'], X['h'], X['l'], X['c'], X['ort']
    n = len(c)
    g = c[k]
    son = min(k + MAXG, n - 1)
    if son <= k + 1:
        return None
    zirve = h[k + 1:son + 1].max()
    R = dict(max=(zirve / g - 1) * 100)
    stop0 = ort[k] if ort[k] == ort[k] and ort[k] < g else g * 0.8
    res = {}
    tepe = g
    alti = 0
    gordu20 = gordu30 = False
    for j in range(k + 1, son + 1):
        # ilk durum stoplari (E5/E6 icin, hedef oncesi)
        if 'B' not in res and ort[j] == ort[j] and c[j] < ort[j]:
            res['B'] = (c[j], j)
        alti = alti + 1 if (ort[j] == ort[j] and c[j] < ort[j]) else 0
        if 'E4' not in res and alti >= 2:
            res['E4'] = (c[j], j)
        for key, pct in (('E2', 0.75), ('E3', 0.85)):
            if key not in res and l[j] <= tepe * pct:
                res[key] = (min(tepe * pct, o[j]), j)
        tepe = max(tepe, h[j])
        # E1: bu gun bir hafta kapandiysa
        p = np.searchsorted(X['wct'], X['ct'][j], side='right') - 1
        if 'E1' not in res and p >= 0 and X['wct'][p] > X['ct'][k] and X['wct'][p] <= X['ct'][j]:
            if X['wort'][p] == X['wort'][p] and X['wc'][p] < X['wort'][p]:
                res['E1'] = (X['wc'][p], j)
        # E6
        if 'E6' not in res:
            if not gordu20 and l[j] <= stop0:
                res['E6'] = (min(stop0, o[j]), j)
            elif gordu20 and X['tsiok'][j] and not X['tsi'][j]:
                res['E6'] = (c[j], j)
        # E5 (gunluk dongu icinde 4S mumlarini tara)
        if 'E5' not in res:
            if not gordu30:
                if l[j] <= stop0:
                    res['E5'] = (min(stop0, o[j]), j)
            else:
                a = np.searchsorted(X['fct'], X['ct'][j - 1], side='right')
                b = np.searchsorted(X['fct'], X['ct'][j], side='right')
                for q in range(a, b):
                    if X['ftok'][q] and not X['ftsi'][q] and X['fort'][q] == X['fort'][q] and X['fc'][q] < X['fort'][q]:
                        res['E5'] = (X['fc'][q], j)
                        break
        if h[j] >= g * 1.2:
            gordu20 = True
        if h[j] >= g * 1.3:
            gordu30 = True
        if len(res) == len(CIK):
            break
    for key in CIK:
        px, j = res.get(key, (c[son], son))
        r = (px / g - 1) * 100 - KOM
        R[key] = r
        R[key + '_gun'] = j - k
        R[key + '_yak'] = r / R['max'] if R['max'] > 1 else np.nan
    return R


def analiz(sym, d):
    if any(d.get(t) is None for t in ('1d', '1w', '4h')) or len(d['1d']) < af.LN + 60 or len(d['1w']) < 40 or len(d['4h']) < 400:
        return []
    X = hazirla(d)
    h, l, c, ct = X['h'], X['l'], X['c'], X['ct']
    n = len(c)
    uct, uup, uok = X['wct'], *af.tsi_up(X['wc'])
    hi, lo, up, dn = st.lrc(h, l, af.LN)
    allc = np.sort(np.concatenate([up, dn]))
    out = []
    for idx, i in enumerate(allc):
        i = int(i)
        if i < af.LN + st.SLOPE_K:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = next((kk for kk in range(i, min(nxt, i + af.TAKIP['1d'] + 1)) if st.sinif(hi, lo, c, kk) == 'LONG'), None)
        if k is None or k >= n - 2 or ct[k] < X['fct'][0]:
            continue
        p = np.searchsorted(uct, ct[k], side='right') - 1
        if not (X['tsiok'][k] and X['tsi'][k] and p >= 0 and uok[p] and uup[p] and X['ort'][k] == X['ort'][k] and c[k] > X['ort'][k]):
            continue
        R = islem(X, k)
        if R:
            out.append(dict(sym=sym, zaman=pd.to_datetime(X['tm'][k], unit='ms'), rastgele=False, **R))
    rng = np.random.default_rng(zlib.crc32(sym.encode()))
    bas = int(np.searchsorted(ct, X['fct'][0])) + 30
    if n - 3 > bas + 10:
        for k in rng.choice(np.arange(bas, n - 3), size=min(8, n - 3 - bas), replace=False):
            R = islem(X, int(k))
            if R:
                out.append(dict(sym=sym, zaman=pd.to_datetime(X['tm'][k], unit='ms'), rastgele=True, **R))
    return out


def pf(g):
    g = g.dropna().values
    k = -g[g < 0].sum()
    return g[g > 0].sum() / k if k > 0 else float('inf')


AD = {'B': 'G SAR ort kapanis', 'E1': 'H SAR ort kapanis', 'E2': 'tepeden -%25', 'E3': 'tepeden -%15',
      'E4': '2 gun SAR ort alti', 'E5': '+%30 sonra 4S TSI+SAR', 'E6': '+%20 sonra G TSI kirmizi'}


def blok(ad, x):
    if len(x) < 5:
        return [f'  {ad}: n={len(x)} (cok az)']
    b = x[x['max'] >= 50]
    S = [f'  {ad}: n={len(x)} ({x.sym.nunique()} coin) | 120 gunde zirve medyan +%{x["max"].median():.0f}, +%50 goren %{(x["max"] >= 50).mean()*100:.0f}, +%80 goren %{(x["max"] >= 80).mean()*100:.0f}']
    for k in CIK:
        y = x[k]
        yb = b[k + '_yak'] if len(b) else pd.Series(dtype=float)
        S.append(f'     {k:<3}{AD[k]:<24}: kazanc %{(y > 0).mean()*100:3.0f} | ort %{y.mean():+6.1f} med %{y.median():+6.1f} | PF {pf(y):5.2f} | '
                 f'sure med {x[k + "_gun"].median():3.0f} gun | zirvesi +%50 olan {len(b)} islemde: yakalama med %{(yb.median() * 100 if len(yb) else np.nan):.0f}, '
                 f'zirvenin yarisini yakalayan %{((yb >= 0.5).mean() * 100 if len(yb) else np.nan):.0f}')
    return S


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {'1d': st.klines(host, s, '1d', 1000), '1w': st.klines(host, s, '1w', 200), '4h': st.klines(host, s, '4h', 6000)}
    ev, t0 = [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            if not a1.gecerli(s, d.get('1d')):
                continue
            try:
                ev += analiz(s, d)
            except Exception as er:
                print('hata', s, er)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('cikis2_analiz.csv', index=False)
    S = ['ZIRVEYE EN YAKIN CIKIS: gunluk LONG + HEPSI UYUMLU girisi (kaldiracsiz, en fazla 120 gun, komisyon %0.1)',
         'yakalama = islem getirisi / girisle 120 gunluk zirve arasi hareket (%100 = tam zirvede cikis). Sadece zirvesi +%50 olan islemlerde.', '']
    S += blok('SINYAL (G LONG + HEPSI UYUMLU)', df[~df.rastgele])
    S += blok('SINYAL, 2024 sonrasi', df[~df.rastgele & (df.zaman >= '2024-01-01')])
    S += blok('RASTGELE GUN (karsilastirma)', df[df.rastgele])
    S.append('')
    s = df[~df.rastgele]
    S.append(f'Donem: {s.zaman.min():%d.%m.%Y} - {s.zaman.max():%d.%m.%Y}, coin: {s.sym.nunique()} (kaldirilmis: {s[s.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    txt = '\n'.join(S)
    open('cikis2_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
