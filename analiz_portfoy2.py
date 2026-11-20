# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# PORTFOY SIMULASYONU, Ozan'in gercek ayarlari: 100$ kasa, CROSS marjin, 5x, islem basi 10$ teminat (50$ pozisyon), en fazla N pozisyon.
# Sistemler:
#   S1 (4S): LRC300 LONG kosulu + HEPSI UYUMLU + BTC uyumlu. Stop giristeki 4S SAR ort, hedef +%20, en fazla 4 gun.
#   S2 (HAFTALIK): H LRC100 turuncu kesisme -> fiyat kesisme fiyatinin %30 altina iner -> sonra gunluk HEPSI UYUMLU -> al.
#                  Cikis kesisme fiyati, stop YOK, en fazla 1 yil.
# Her islem gercek tarihinde acilir, gercek fiyat yoluyla takip edilir. Tasfiye kontrolu EN KOTU durum:
#   her gun butun acik pozisyonlar o gunun EN DUSUK fiyatinda sayilir. Bakim marji %0.5 (pozisyon degeri).
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_piyasa as ap

KOM = 0.1          # % (gidis-donus)
TEM, KAL = 10.0, 5.0
BAKIM = 0.005


def gun(ms):
    return pd.Timestamp(int(ms), unit='ms').normalize()


def s1(sym, d, btc4):
    D, G = d['4h'], d['1d']
    if D is None or G is None or len(D) < af.LN + 60 or len(G) < 40:
        return []
    o, h, l, c, ct = (D[x].values for x in ('open', 'high', 'low', 'close', 'close_time'))
    n = len(c)
    f = af.filtreler(D)
    gu, gok = af.tsi_up(G.close.values)
    gct = G.close_time.values
    hi, lo, up, dn = st.lrc(h, l, af.LN)
    allc = np.sort(np.concatenate([up, dn]))
    out = []
    for idx, i in enumerate(allc):
        i = int(i)
        if i < af.LN + st.SLOPE_K:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = next((kk for kk in range(i, min(nxt, i + af.TAKIP['4h'] + 1)) if st.sinif(hi, lo, c, kk) == 'LONG'), None)
        if k is None or k >= n - 2:
            continue
        p = np.searchsorted(gct, ct[k], side='right') - 1
        if not (f['tsi_ok'][k] and f['tsi'][k] and p >= 0 and gok[p] and gu[p] and f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k]):
            continue
        if not btc4.get(int(ct[k]), False):
            continue
        g, stop = c[k], f['ort'][k]
        yol, cik = [], None
        for j in range(k + 1, min(k + 24, n - 1) + 1):
            yol.append((ct[j], l[j], c[j]))
            if l[j] <= stop:
                cik = (ct[j], min(stop, o[j])); break
            if h[j] >= g * 1.2:
                cik = (ct[j], g * 1.2); break
        if cik is None:
            cik = (yol[-1][0], yol[-1][2]) if yol else None
        if cik:
            out.append(dict(sis='S1', sym=sym, giris_t=ct[k], giris=g, cikis_t=cik[0], cikis=cik[1], yol=yol, stop_mes=(stop / g - 1) * 100))
    return out


def s2(sym, d):
    W, G = d['1w'], d['1d']
    if W is None or G is None or len(W) < 130 or len(G) < 200:
        return []
    f = af.filtreler(G)
    wu, wok = af.tsi_up(W.close.values)
    wct, dct = W.close_time.values, G.close_time.values
    o, h, l, c = (G[x].values for x in ('open', 'high', 'low', 'close'))
    pp = np.searchsorted(wct, dct, side='right') - 1
    ust = np.where(pp >= 0, wu[np.clip(pp, 0, None)] & wok[np.clip(pp, 0, None)], False)
    uy = f['tsi'] & f['tsi_ok'] & ust & (f['ort'] == f['ort']) & (c > np.nan_to_num(f['ort'], nan=np.inf))
    hi, lo, up, dn = st.lrc(W.high.values, W.low.values, 100)
    out = []
    for i in up:
        i = int(i)
        if i < 100 + st.SLOPE_K:
            continue
        g = W.close.values[i]
        s = int(np.searchsorted(dct, wct[i], side='right'))
        e = min(s + 365, len(c))
        d30, k = None, None
        for j in range(s, e):
            if d30 is None and l[j] <= g * 0.7:
                d30 = j
            elif d30 is not None and uy[j]:
                k = j; break
        if k is None:
            continue
        yol, cik = [], None
        for j in range(k + 1, min(k + 365, len(c) - 1) + 1):
            yol.append((dct[j], l[j], c[j]))
            if h[j] >= g:
                cik = (dct[j], max(g, o[j])); break
        if cik is None and yol:
            cik = (yol[-1][0], yol[-1][2])
        if cik:
            out.append(dict(sis='S2', sym=sym, giris_t=dct[k], giris=c[k], cikis_t=cik[0], cikis=cik[1], yol=yol))
    return out


def s3(sym, d):
    """S3: gunluk LRC300 LONG + HEPSI UYUMLU (G TSI, H TSI, G SAR ort), BTC filtresi YOK.
       a: stop giristeki G SAR ort, hedef +20, en fazla 10 gun | b: +%30'a kadar ayni stop, sonra 4S TSI kirmizi + 4S SAR ort alti -> cik, en fazla 120 gun"""
    G, W, F = d['1d'], d['1w'], d['4h']
    if G is None or W is None or len(G) < af.LN + 60 or len(W) < 30:
        return []
    o, h, l, c, ct = (G[x].values for x in ('open', 'high', 'low', 'close', 'close_time'))
    n = len(c)
    f = af.filtreler(G)
    wu, wok = af.tsi_up(W.close.values)
    wct = W.close_time.values
    ff = af.filtreler(F) if F is not None and len(F) > 400 else None
    hi, lo, up, dn = st.lrc(h, l, af.LN)
    allc = np.sort(np.concatenate([up, dn]))
    out = []
    for idx, i in enumerate(allc):
        i = int(i)
        if i < af.LN + st.SLOPE_K:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = next((kk for kk in range(i, min(nxt, i + af.TAKIP['1d'] + 1)) if st.sinif(hi, lo, c, kk) == 'LONG'), None)
        if k is None or k >= n - 2:
            continue
        p = np.searchsorted(wct, ct[k], side='right') - 1
        if not (f['tsi_ok'][k] and f['tsi'][k] and p >= 0 and wok[p] and wu[p] and f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k]):
            continue
        g, stop = c[k], f['ort'][k]
        # a
        yol, cik = [], None
        for j in range(k + 1, min(k + 10, n - 1) + 1):
            yol.append((ct[j], l[j], c[j]))
            if l[j] <= stop:
                cik = (ct[j], min(stop, o[j])); break
            if h[j] >= g * 1.2:
                cik = (ct[j], g * 1.2); break
        if cik is None and yol:
            cik = (yol[-1][0], yol[-1][2])
        if cik:
            out.append(dict(sis='S3a', sym=sym, giris_t=ct[k], giris=g, cikis_t=cik[0], cikis=cik[1], yol=yol))
        # b (4S verisi bu tarihi kapsiyorsa)
        if ff is None or F.close_time.values[0] > ct[k]:
            continue
        fct, fh, fl, fc = F.close_time.values, F.high.values, F.low.values, F.close.values
        yol, cik, gordu = [], None, False
        q0 = int(np.searchsorted(fct, ct[k], side='right'))
        sonms = ct[min(k + 120, n - 1)]
        for q in range(q0, len(fct)):
            if fct[q] > sonms:
                break
            yol.append((fct[q], fl[q], fc[q]))
            if not gordu:
                if fl[q] <= stop:
                    cik = (fct[q], stop); break
                if fh[q] >= g * 1.3:
                    gordu = True
            elif ff['tsi_ok'][q] and not ff['tsi'][q] and ff['ort'][q] == ff['ort'][q] and fc[q] < ff['ort'][q]:
                cik = (fct[q], fc[q]); break
        if cik is None and yol:
            cik = (yol[-1][0], yol[-1][2])
        if cik:
            out.append(dict(sis='S3b', sym=sym, giris_t=ct[k], giris=g, cikis_t=cik[0], cikis=cik[1], yol=yol,
                            stop_mes=(stop / g - 1) * 100))
    return out


def simule(islemler, N, bas=None, mod='sabit', risk=3.0, maxtem=30.0):
    T = sorted([x for x in islemler if bas is None or x['giris_t'] >= bas], key=lambda x: x['giris_t'])
    if not T:
        return None
    gunler = pd.date_range(gun(T[0]['giris_t']), gun(max(x['cikis_t'] for x in T)), freq='D')
    nakit, acik, alinan, atlanan = 100.0, [], 0, 0
    tepe, maxdd, mineq, liq, maxacik, eqs = 100.0, 0.0, 100.0, None, 0, []
    ti = 0
    kayit = []
    for gn in gunler:
        gson = int((gn + pd.Timedelta(days=1)).timestamp() * 1000)
        # gun icindeki olaylari zaman sirasiyla isle: cikislar ve girisler
        olaylar = [('C', p['cikis_t'], p) for p in acik if p['cikis_t'] < gson]
        while ti < len(T) and T[ti]['giris_t'] < gson:
            olaylar.append(('G', T[ti]['giris_t'], T[ti])); ti += 1
        for tip, t, p in sorted(olaylar, key=lambda z: (z[1], z[0] == 'G')):
            if tip == 'C':
                if p in acik:
                    r = p['cikis'] / p['giris'] - 1
                    nakit += p['tem'] * KAL * r - p['tem'] * KAL * KOM / 100
                    acik.remove(p)
                    kayit.append(r * 100)
            else:
                gerceklesmemis = sum(q['tem'] * KAL * (q['son'] / q['giris'] - 1) for q in acik)
                tem = TEM
                if mod == 'risk':
                    eqn = nakit + gerceklesmemis
                    sm = abs(p.get('stop_mes', -10.0)) or 10.0
                    tem = min(eqn * risk / 100 / (KAL * sm / 100), maxtem)      # kaybi kasanin %risk'i olacak teminat
                kul = sum(q['tem'] for q in acik)
                if len(acik) < N and tem >= 1 and nakit + gerceklesmemis - kul >= tem:
                    q = dict(p); q['son'] = q['giris']; q['tem'] = tem; acik.append(q); alinan += 1
                else:
                    atlanan += 1
        for q in [q for q in acik if q['cikis_t'] < gson]:          # ayni gun acilip kapanan
            r = q['cikis'] / q['giris'] - 1
            nakit += q['tem'] * KAL * r - q['tem'] * KAL * KOM / 100
            acik.remove(q)
            kayit.append(r * 100)
        # gun sonu: acik pozisyonlarin bu gunku en dusuk ve kapanis fiyati
        dus, kap = 0.0, 0.0
        for q in acik:
            gy = [y for y in q['yol'] if gn.value // 10**6 <= y[0] < gson]
            if gy:
                q['son'] = gy[-1][2]
                lmin = min(y[1] for y in gy)
            else:
                lmin = q['son']
            dus += q['tem'] * KAL * (lmin / q['giris'] - 1)
            kap += q['tem'] * KAL * (q['son'] / q['giris'] - 1)
        eq_dus, eq = nakit + dus, nakit + kap
        maxacik = max(maxacik, len(acik))
        mineq = min(mineq, eq_dus)
        if eq_dus <= BAKIM * KAL * sum(q['tem'] for q in acik) and acik and liq is None:
            liq = (gn, len(acik), eq_dus)
        tepe = max(tepe, eq)
        maxdd = max(maxdd, (tepe - eq_dus) / tepe * 100)
        eqs.append(eq)
    k = np.array(kayit)
    return dict(son=nakit, alinan=alinan, atlanan=atlanan, maxdd=maxdd, mineq=mineq, liq=liq, maxacik=maxacik,
                kaz=(k > 0).mean() * 100 if len(k) else np.nan, n=len(k), bas=gunler[0], bit=gunler[-1])


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    def load(s):
        return s, {'4h': st.klines(host, s, '4h', af.BARS['4h']), '1d': st.klines(host, s, '1d', 1600), '1w': st.klines(host, s, '1w', 400)}
    _, bd = load('BTCUSDT')
    b = ap.btc_baglam(bd['4h'], '4h')
    btc4 = dict(zip((bd['4h'].close_time.values).astype(np.int64), b.btc_uyum.values))
    T1, T2, T3 = [], [], []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, d in ex.map(load, syms):
            if s == 'BTCUSDT' or not a1.gecerli(s, d.get('1d')):
                continue
            try:
                T1 += s1(s, d, btc4)
                T2 += s2(s, d)
                T3 += s3(s, d)
            except Exception as er:
                print('hata', s, er)
    S = ['PORTFOY SIMULASYONU | 100$ kasa, CROSS, 5x, islem basi 10$ teminat (50$ pozisyon), komisyon %0.1 | kaldirilmis coinler dahil',
         'S1 = 4S HEPSI UYUMLU + BTC uyumlu (stop SAR ort, hedef +20, 4 gun) | S2 = haftalik LRC100 takip (%30 dusus + G HEPSI UYUMLU, cikis kesisme fiyati, stop yok)',
         'tasfiye kontrolu en kotu durum: her gun tum acik pozisyonlar gunun en dusuk fiyatinda. "en dusuk kasa" bu en kotu durumdaki kasa.', '']
    T3a = [x for x in T3 if x['sis'] == 'S3a']; T3b = [x for x in T3 if x['sis'] == 'S3b']
    sm = np.array([x['stop_mes'] for x in T3b]) if T3b else np.array([np.nan])
    S.append(f'S3 = gunluk LONG + HEPSI UYUMLU (BTC filtresi yok) | S3a cikis: hedef +20, stop SAR ort, 10 gun | S3b cikis: +%30 sonra 4S TSI+SAR (stop SAR ort)')
    S.append(f'S3 stop mesafesi (giristeki G SAR ort): medyan %{np.nanmedian(sm):.1f}, en uzak %{np.nanmin(sm):.1f}, %15ten uzak olan %{(sm < -15).mean()*100:.0f}')
    S.append('')
    S1b = [x for x in T1 + T3b]
    filt = [x for x in S1b if x.get('stop_mes', -100) >= -10]
    S.append(f"S1+S3b sinyal {len(S1b)}, stop %10'dan yakin olan {len(filt)}")
    for bas_ad, bas in (('2024 sonrasi', int(pd.Timestamp('2024-01-01').timestamp() * 1000)), ('2025 sonrasi', int(pd.Timestamp('2025-01-01').timestamp() * 1000))):
        S.append(f'===== {bas_ad} =====')
        for N in (6, 8):
            for ad, T, kw in (('A mevcut (10$ sabit)', S1b, {}), ('B stop <%10 olanlar, 10$', filt, {}),
                              ('C riske gore %3 (en fazla 30$)', S1b, dict(mod='risk', risk=3.0)),
                              ('C2 riske gore %5 (en fazla 30$)', S1b, dict(mod='risk', risk=5.0))):
                r = simule(T, N, bas, **kw)
                if r is None:
                    continue
                lq = f"TASFIYE {r['liq'][0]:%d.%m.%Y}" if r['liq'] else 'tasfiye yok'
                S.append(f"  N={N} {ad:<32}: kasa 100$ -> {r['son']:6.1f}$ | islem {r['n']:>3}, kazanan %{r['kaz']:.0f} | en buyuk dusus %{r['maxdd']:.0f} | en dusuk kasa {r['mineq']:.1f}$ | {lq}")
    txt = '\n'.join(S)
    open('portfoy2_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
