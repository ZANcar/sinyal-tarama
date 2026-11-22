# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# SORU: Portfoy simulasyonundaki kazanc (analiz_portfoy2.py, A mevcut 10$ sabit) GIRIS sinyalinden mi, CIKIS kuralindan mi geliyor?
# YONTEM: Ayni cikis kurallari, ayni portfoy ayarlari (100$, cross 5x, islem basi 10$, en fazla N pozisyon, komisyon %0.1).
#   GERCEK      : analiz_portfoy2.py'deki S1 (4S LONG + HEPSI UYUMLU + BTC uyumlu) ve S3b (G LONG + HEPSI UYUMLU) sinyalleri.
#   RASTGELE+F  : LRC kosulu YOK, ama ayni filtreyi saglayan rastgele mumlar (S1: 4S TSI yesil + G TSI yesil + 4S SAR ort ustu + BTC uyumlu,
#                 S3b: G TSI yesil + H TSI yesil + G SAR ort ustu). Her gercek islem icin AYNI AYDAN bir rastgele giris secilir.
#   RASTGELE    : hicbir filtre yok, ayni aydan rastgele mum.
#   Rastgele gruplar SEED kez tekrarlanir; gercek sonucun rastgele dagilimdaki yuzdelik sirasi yazilir.
# Okuma: gercek sonuc RASTGELE+F'nin icinde kaliyorsa kazanc LRC sinyalinden degil, filtre+cikis kuralindan geliyor demektir.
import os
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_piyasa as ap
import analiz_portfoy2 as p2

BAS = int(pd.Timestamp(os.environ.get('BAS', '2025-01-01')).timestamp() * 1000)
SEED = int(os.environ.get('SEED', '30'))
HAVUZ = 400          # ay basina tutulan rastgele aday sayisi (rezervuar)
N_POZ = (6, 8)
RNG = np.random.default_rng(12345)
# uzun gecmis icin mum sayilari (varsayilan: portfoy2 ile ayni)
af.BARS['4h'] = int(os.environ.get('BARS4H', af.BARS['4h']))
BARS1D = int(os.environ.get('BARS1D', '1600'))
BARS1W = int(os.environ.get('BARS1W', '400'))
DON = [('2018-01', '2019-01', '18 ayi'), ('2019-01', '2020-10', '19-20 toplanma'), ('2020-10', '2021-12', '20-21 boga'),
       ('2021-12', '2023-01', '22 ayi'), ('2023-01', '2024-04', '23-24 toparlanma'), ('2024-04', '2027-01', '24-26 alt ayi')]
DMS = [(int(pd.Timestamp(a).timestamp() * 1000), int(pd.Timestamp(b).timestamp() * 1000), ad) for a, b, ad in DON]


def ay(ms):
    t = pd.Timestamp(int(ms), unit='ms')
    return t.year * 100 + t.month


# ---------------- cikis kurallari (analiz_portfoy2.py ile birebir ayni mantik) ----------------
def cikis_s1(o, h, l, c, ct, k, stop):
    g, n = c[k], len(c)
    yol, cik = [], None
    for j in range(k + 1, min(k + 24, n - 1) + 1):
        yol.append((ct[j], l[j], c[j]))
        if l[j] <= stop:
            cik = (ct[j], min(stop, o[j])); break
        if h[j] >= g * 1.2:
            cik = (ct[j], g * 1.2); break
    if cik is None:
        cik = (yol[-1][0], yol[-1][2]) if yol else None
    if not cik:
        return None
    return dict(giris_t=ct[k], giris=g, cikis_t=cik[0], cikis=cik[1], yol=yol, stop_mes=(stop / g - 1) * 100)


def gunluk_yol(yol):
    """4S yolunu gunluk ozete indir (gun ici en dusuk, gunun son kapanisi). simule() gun bazinda okudugu icin sonuc degismez."""
    out, cur = [], None
    for t, lo, cl in yol:
        d = int(t) // 86400000
        if cur and cur[0] == d:
            cur = [d, t, min(cur[2], lo), cl]
        else:
            if cur:
                out.append((cur[1], cur[2], cur[3]))
            cur = [d, t, lo, cl]
    if cur:
        out.append((cur[1], cur[2], cur[3]))
    return out


def cikis_s3b(G, F, ff, k, stop):
    ct, c = G.close_time.values, G.close.values
    n = len(c)
    fct, fh, fl, fc = F.close_time.values, F.high.values, F.low.values, F.close.values
    g = c[k]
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
    if not cik:
        return None
    return dict(giris_t=ct[k], giris=g, cikis_t=cik[0], cikis=cik[1], yol=gunluk_yol(yol), stop_mes=(stop / g - 1) * 100)


# ---------------- rastgele aday havuzu (ay basina rezervuar) ----------------
class Havuz:
    def __init__(self):
        self.d, self.say = {}, {}

    def teklif(self, a, uret):
        """uret(): islemi hesaplar (sadece kabul edilirse cagrilir)"""
        m = self.say.get(a, 0) + 1
        self.say[a] = m
        L = self.d.setdefault(a, [])
        if len(L) < HAVUZ:
            x = uret()
            if x:
                L.append(x)
        else:
            j = RNG.integers(m)
            if j < HAVUZ:
                x = uret()
                if x:
                    L[j] = x


H = {k: Havuz() for k in ('S1_F', 'S1_R', 'S3b_F', 'S3b_R')}


def adaylar(sym, d, btc4):
    D, G, W = d['4h'], d['1d'], d['1w']
    # S1 adaylari: 4S, gunde 1 mum (rastgele kayma), sadece BAS sonrasi
    if D is not None and G is not None and len(D) >= af.LN + 60 and len(G) >= 40:
        o, h, l, c, ct = (D[x].values for x in ('open', 'high', 'low', 'close', 'close_time'))
        f = af.filtreler(D)
        gu, gok = af.tsi_up(G.close.values)
        gct = G.close_time.values
        n = len(c)
        for k in range(af.LN + int(RNG.integers(6)), n - 2, 6):
            if ct[k] < BAS or not (f['ort'][k] == f['ort'][k]):
                continue
            a, stop = ay(ct[k]), f['ort'][k]
            if c[k] > stop:   # SAR ort ustu degilse stop anlamsiz (girisin ustunde), filtresiz grupta da sart
                H['S1_R'].teklif(a, lambda k=k, stop=stop: cikis_s1(o, h, l, c, ct, k, stop))
                p = np.searchsorted(gct, ct[k], side='right') - 1
                if f['tsi_ok'][k] and f['tsi'][k] and p >= 0 and gok[p] and gu[p] and btc4.get(int(ct[k]), False):
                    H['S1_F'].teklif(a, lambda k=k, stop=stop: cikis_s1(o, h, l, c, ct, k, stop))
    # S3b adaylari: gunluk, 2 gunde 1 mum
    if G is not None and W is not None and D is not None and len(G) >= af.LN + 60 and len(W) >= 30 and len(D) > 400:
        c, ct = G.close.values, G.close_time.values
        f = af.filtreler(G)
        wu, wok = af.tsi_up(W.close.values)
        wct = W.close_time.values
        ff = af.filtreler(D)
        n = len(c)
        for k in range(af.LN + int(RNG.integers(2)), n - 2, 2):
            if ct[k] < BAS or D.close_time.values[0] > ct[k] or not (f['ort'][k] == f['ort'][k]) or c[k] <= f['ort'][k]:
                continue
            a, stop = ay(ct[k]), f['ort'][k]
            H['S3b_R'].teklif(a, lambda k=k, stop=stop: cikis_s3b(G, D, ff, k, stop))
            p = np.searchsorted(wct, ct[k], side='right') - 1
            if f['tsi_ok'][k] and f['tsi'][k] and p >= 0 and wok[p] and wu[p]:
                H['S3b_F'].teklif(a, lambda k=k, stop=stop: cikis_s3b(G, D, ff, k, stop))


# ---------------- olcum ----------------
def islem_ozet(T):
    r = np.array([x['cikis'] / x['giris'] - 1 for x in T]) * 100
    if not len(r):
        return dict(n=0, ort=np.nan, kaz=np.nan, pf=np.nan)
    k = -r[r < 0].sum()
    return dict(n=len(r), ort=r.mean(), kaz=(r > 0).mean() * 100, pf=(r[r > 0].sum() / k) if k > 0 else np.inf)


def ornekle(gercek, havuz):
    out = []
    for x in gercek:
        L = havuz.d.get(ay(x['giris_t']))
        if L:
            out.append(L[int(RNG.integers(len(L)))])
    return out


def yuzdelik(v, dag):
    dag = np.array([d for d in dag if d == d])
    return (dag < v).mean() * 100 if len(dag) else np.nan


def sistem(ad, gercek, havuzlar, S):
    gercek = [x for x in gercek if x['giris_t'] >= BAS]
    S.append(f'\n===== {ad} | gercek sinyal {len(gercek)} =====')
    if not gercek:
        S.append('  sinyal yok'); return
    og = islem_ozet(gercek)
    S.append(f"  ISLEM BASI (kaldiracsiz %, portfoy kisiti yok): GERCEK n={og['n']} ort {og['ort']:+.2f}% kazanan %{og['kaz']:.0f} PF {og['pf']:.2f}")
    for a0, b0, dad in DMS:
        g2 = [x for x in gercek if a0 <= x['giris_t'] < b0]
        if not g2:
            continue
        o2 = islem_ozet(g2)
        z = f"    DONEM {dad:<17} GERCEK n={o2['n']:<3} ort {o2['ort']:+6.2f}% kazanan %{o2['kaz']:3.0f}"
        for hk, hv in havuzlar:
            oo = np.array([islem_ozet(ornekle(g2, hv))['ort'] for _ in range(SEED)])
            z += f" | {hk} ort {np.nanmedian(oo):+6.2f}% (gercek %{yuzdelik(o2['ort'], oo):.0f}'inden iyi)"
        S.append(z)
    orn = {}
    for hk, hv in havuzlar:
        orn[hk] = [ornekle(gercek, hv) for _ in range(SEED)]
        oz = [islem_ozet(T) for T in orn[hk]]
        o = np.array([z['ort'] for z in oz]); kz = np.array([z['kaz'] for z in oz]); pf = np.array([z['pf'] for z in oz])
        S.append(f"    {hk:<12} ort medyan {np.nanmedian(o):+.2f}% [{np.nanpercentile(o,10):+.2f} / {np.nanpercentile(o,90):+.2f}] "
                 f"kazanan %{np.nanmedian(kz):.0f} PF {np.nanmedian(pf):.2f} | GERCEK ort, rastgelelerin %{yuzdelik(og['ort'], o):.0f}'inden iyi")
    for N in N_POZ:
        r = p2.simule(gercek, N, BAS)
        lq = f"TASFIYE {r['liq'][0]:%d.%m.%Y}" if r['liq'] else 'tasfiye yok'
        S.append(f"  PORTFOY N={N}: GERCEK 100$ -> {r['son']:.1f}$ | islem {r['n']} kazanan %{r['kaz']:.0f} | en buyuk dusus %{r['maxdd']:.0f} | {lq}")
        for hk, _ in havuzlar:
            sonlar, dds, lqs = [], [], 0
            for T in orn[hk]:
                q = p2.simule(T, N, BAS)
                if q is None:
                    continue
                sonlar.append(q['son']); dds.append(q['maxdd']); lqs += bool(q['liq'])
            sonlar = np.array(sonlar)
            if not len(sonlar):
                S.append(f'    {hk:<12} havuzda aday yok'); continue
            S.append(f"    {hk:<12} kasa medyan {np.median(sonlar):.1f}$ [{np.percentile(sonlar,10):.1f} / {np.percentile(sonlar,90):.1f}] "
                     f"| dusus medyan %{np.median(dds):.0f} | tasfiye {lqs}/{len(sonlar)} | GERCEK, rastgelelerin %{yuzdelik(r['son'], sonlar):.0f}'inden iyi")


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    def load(s):
        return s, {'4h': st.klines(host, s, '4h', af.BARS['4h']), '1d': st.klines(host, s, '1d', BARS1D), '1w': st.klines(host, s, '1w', BARS1W)}
    _, bd = load('BTCUSDT')
    b = ap.btc_baglam(bd['4h'], '4h')
    btc4 = dict(zip((bd['4h'].close_time.values).astype(np.int64), b.btc_uyum.values))
    T1, T3b = [], []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for i, (s, d) in enumerate(ex.map(load, syms), 1):
            if s == 'BTCUSDT' or not a1.gecerli(s, d.get('1d')):
                continue
            try:
                T1 += p2.s1(s, d, btc4)
                T3b += [x for x in p2.s3(s, d) if x['sis'] == 'S3b']
                adaylar(s, d, btc4)
            except Exception as er:
                print('hata', s, er, flush=True)
            if i % 50 == 0:
                print(f'{i}/{len(syms)} coin', flush=True)
    S = ['RASTGELE GIRIS KONTROLU | ' + pd.Timestamp(BAS, unit='ms').strftime('%d.%m.%Y') + f' sonrasi | rastgele tekrar {SEED} | 5x cross, 10$ teminat, komisyon %0.1',
         'S1 = 4S LONG + HEPSI UYUMLU + BTC uyumlu (stop 4S SAR ort, hedef +20, 4 gun)',
         'S3b = G LONG + HEPSI UYUMLU (+%30a kadar stop G SAR ort, sonra 4S TSI kirmizi + 4S SAR ort alti, en fazla 120 gun)',
         'RASTGELE+F = ayni filtre, LRC kosulu yok | RASTGELE = filtre yok (sadece kapanis SAR ort ustu, stop anlamli olsun diye) | her gercek isleme ayni aydan bir rastgele',
         '[a / b] = rastgele tekrarlarin %10 - %90 araligi',
         'havuz boyutu (ay sayisi, toplam aday): ' + ', '.join(f"{k} {len(v.d)} ay {sum(len(x) for x in v.d.values())}" for k, v in H.items())]
    sistem('S1 (4S)', T1, [('RASTGELE+F', H['S1_F']), ('RASTGELE', H['S1_R'])], S)
    sistem('S3b (G)', T3b, [('RASTGELE+F', H['S3b_F']), ('RASTGELE', H['S3b_R'])], S)
    # birlesik (portfoy2 'A mevcut' ile ayni: S1 + S3b ayni kasada); her gercek isleme kendi sisteminin havuzundan rastgele secilir
    S.append('\n===== S1 + S3b BIRLESIK (portfoy2 "A mevcut" ile ayni) =====')
    gercek = sorted([x for x in T1 + T3b if x['giris_t'] >= BAS], key=lambda x: x['giris_t'])
    for N in (N_POZ if gercek else ()):
        r = p2.simule(gercek, N, BAS)
        lq = f"TASFIYE {r['liq'][0]:%d.%m.%Y}" if r['liq'] else 'tasfiye yok'
        S.append(f"  PORTFOY N={N}: GERCEK 100$ -> {r['son']:.1f}$ | islem {r['n']} | en buyuk dusus %{r['maxdd']:.0f} | {lq}")
        for hk, a, b2 in (('RASTGELE+F', 'S1_F', 'S3b_F'), ('RASTGELE', 'S1_R', 'S3b_R')):
            sonlar, dds, lqs = [], [], 0
            for _ in range(SEED):
                T = ornekle([x for x in T1 if x['giris_t'] >= BAS], H[a]) + ornekle([x for x in T3b if x['giris_t'] >= BAS], H[b2])
                q = p2.simule(T, N, BAS)
                if q is None:
                    continue
                sonlar.append(q['son']); dds.append(q['maxdd']); lqs += bool(q['liq'])
            sonlar = np.array(sonlar)
            if not len(sonlar):
                S.append(f'    {hk:<12} havuzda aday yok'); continue
            S.append(f"    {hk:<12} kasa medyan {np.median(sonlar):.1f}$ [{np.percentile(sonlar,10):.1f} / {np.percentile(sonlar,90):.1f}] "
                     f"| dusus medyan %{np.median(dds):.0f} | tasfiye {lqs}/{len(sonlar)} | GERCEK, rastgelelerin %{yuzdelik(r['son'], sonlar):.0f}'inden iyi")
    S.append('\nNot: rastgele girisler gercek sinyallerle ayni aylarda; piyasa donemi etkisi iki tarafta da var. Kaldirilmis coinler dahil (gecerli() kurali).')
    txt = '\n'.join(S)
    open('rastgele_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
