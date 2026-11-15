# -*- coding: utf-8 -*-
# TEK SEFERLIK SHORT ANALIZI (taramayi ETKILEMEZ, emir GONDERMEZ, Telegram'a mesaj GONDERMEZ)
# Uludag'in kesisme turlerinden SHORT adaylari:
#  A) 2. tur "en tehlikeli": LRC asagi giderken YESIL kesisme, belirgin duzeltme olmadan hizli yukselis, sonra TURUNCU
#     -> turuncu kesismede SHORT
#  B) 3. tur "coklu kesisme": kisa surede 3+ kesisme -> 3. kesismede SHORT
#  C) BERA kurgusu: igne LRC UST KANAL cizgisine degiyor/yaklasiyor + SAR ustten yana atiyor -> SHORT
# Karsilastirma: 1. tur "ideal" (yesil, arada duzeltme, LRC yukari donmus, turuncu) -> LONG sonucu da verilir.
# LRC300 (high/low), kanal = orta bant +- ortalama mutlak sapma (Pine ta.dev), SAR'lar AK SAR/ZNCR ayarlariyla.
import os, time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_yana as ay

LN = 300
BARS = {'4h': 4000, '1d': 1000, '1w': 400}
UST = {'4h': '1d', '1d': '1w'}
H = {'4h': 24, '1d': 10}
HAD = {'4h': '4 gun', '1d': '10 gun'}
COKLU_PENCERE = {'4h': 30, '1d': 30}      # son 30 mumda
KOM = 0.1


def dev(x, n):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    w = sw(np.asarray(x, float), n)
    out[n - 1:] = np.abs(w - w.mean(axis=1, keepdims=True)).mean(axis=1)
    return out


def sonuc(o, h, l, c, k, uf, stop3):
    """k mumunun kapanisinda giris; uf mum icindeki hareketler ve SHORT islem simulasyonlari"""
    g = c[k]
    seg_h, seg_l = h[k + 1:k + uf + 1], l[k + 1:k + uf + 1]
    r = dict(dn10=bool((seg_l <= g * 0.9).any()), dn20=bool((seg_l <= g * 0.8).any()),
             up10=bool((seg_h >= g * 1.1).any()), up20=bool((seg_h >= g * 1.2).any()),
             ret=(c[k + uf] / g - 1) * 100)
    def sim(stop, hedef):
        for j in range(k + 1, k + uf + 1):
            if stop is not None and h[j] >= stop:
                return (1 - max(stop, o[j]) / g) * 100 - KOM
            if hedef is not None and l[j] <= hedef:
                return (1 - hedef / g) * 100 - KOM
        return (1 - c[k + uf] / g) * 100 - KOM
    r['S1'] = sim(g * 1.05, g * 0.90)
    r['S2'] = sim(g * 1.10, g * 0.80)
    r['S3'] = sim(stop3, g * 0.80) if stop3 and stop3 > g else np.nan
    r['S4'] = sim(None, None)
    return r


def analiz(sym, d):
    ev, taban = [], []
    for tf in ('4h', '1d'):
        df, ust = d.get(tf), d.get(UST[tf])
        if df is None or len(df) < LN + 60:
            continue
        o, h, l, c = (df[x].values for x in ('open', 'high', 'low', 'close'))
        ct, tm = df['close_time'].values, df['time'].values
        n, uf = len(c), H[tf]
        hi, lo, up, dn = st.lrc(h, l, LN)
        uc = hi + dev(h, LN)
        f = af.filtreler(df)
        ust_ = (ust['close_time'].values, *af.tsi_up(ust['close'].values)) if ust is not None and len(ust) > 30 else None

        def hepsi_short(k):
            a = f['tsi_ok'][k] and not f['tsi'][k]
            b = False
            if ust_ is not None:
                p = np.searchsorted(ust_[0], ct[k], side='right') - 1
                b = bool(p >= 0 and ust_[2][p] and not ust_[1][p])
            s = f['ort'][k] == f['ort'][k] and c[k] < f['ort'][k]
            return bool(a and b and s)

        def ekle(tur, k, stop3, extra=None):
            if k + uf > n - 1 or k < LN + 10:
                return
            r = dict(sym=sym, tf=tf, tur=tur, zaman=pd.to_datetime(tm[k], unit='ms'), hepsi=hepsi_short(k))
            r.update(sonuc(o, h, l, c, k, uf, stop3))
            if extra:
                r.update(extra)
            ev.append(r)

        kes = sorted([(int(i), 'T') for i in up] + [(int(i), 'Y') for i in dn])
        kes = [x for x in kes if x[0] >= LN + st.SLOPE_K]
        # ---- A) 2. tur ve 1. tur: turuncu kesisme, oncesindeki kesisme yesil
        for q in range(1, len(kes)):
            (g, tg), (t, tt) = kes[q - 1], kes[q]
            if tt != 'T' or tg != 'Y':
                continue
            egim_g = hi[g] - hi[g - st.SLOPE_K]
            egim_t = hi[t] - hi[t - st.SLOPE_K]
            seg = h[g:t + 1]; segl = l[g:t + 1]
            tepe = np.maximum.accumulate(seg)
            geri = float(np.max((tepe - segl) / tepe))            # yesil->turuncu arasi en buyuk geri cekilme
            yuk = c[t] / c[g] - 1
            stop3 = float(np.max(h[max(t - 2, 0):t + 1])) * 1.005
            if egim_g < 0 and yuk >= 0.05:
                for esik in (0.10, 0.15, 0.20):
                    if geri < esik:
                        ekle(f'A) 2.tur: LRC asagiyken yesil, geri cekilme <%{esik*100:.0f}, yukselis >=%5 (SHORT)', t, stop3, dict(mum_arasi=t - g, yuk=yuk * 100))
            if egim_g < 0:
                ekle('A0) yesil LRC asagiyken, sonraki turuncu (filtre yok) (SHORT)', t, stop3, dict(mum_arasi=t - g, yuk=yuk * 100, geri=geri * 100))
            if geri >= 0.10 and egim_t > 0:
                ekle('1.tur ideal (LONG beklenir)', t, stop3, dict(mum_arasi=t - g, yuk=yuk * 100))
        if os.environ.get('SADECE_A'):
            continue
        # ---- B) coklu kesisme: son 30 mumda 3+ kesisme (her kumede ilk kez 3'e ulasilan kesisme)
        idx = np.array([x[0] for x in kes])
        onceki_say = 0
        for q, (i, _) in enumerate(kes):
            say = int(((idx >= i - COKLU_PENCERE[tf]) & (idx <= i)).sum())
            if say >= 3 and onceki_say < 3:
                ekle('B) coklu kesisme (SHORT)', i, float(np.max(h[max(i - 2, 0):i + 1])) * 1.005, dict(say=say))
            onceki_say = say
        # ---- C) igne LRC ust kanala + SAR ustten yana atiyor (5 SAR'dan herhangi biri; ayni muma tek olay)
        olay = set()
        for ad, (a, b, m) in ay.SARLAR.items():
            res, aday, alt, don = ay.sar_durum(h, l, c, a, b, m)
            for t in range(LN + 10, n - uf - 1):
                if alt[t] or don[t]:
                    continue                                 # SAR ustte olmali ve bu mumda donmemis olmali (yana gerceklesti)
                if not ay.esit(res[t], res[t - 1]) or ay.esit(res[t - 1], res[t - 2]):
                    continue                                 # yeni baslayan ustten yana atma
                tepe = np.max(h[t - 3:t + 1])
                if uc[t] == uc[t] and tepe >= uc[t] * 0.99:
                    olay.add((t, res[t]))
        for t in sorted({x[0] for x in olay}):
            sar = min(x[1] for x in olay if x[0] == t)
            ekle('C) ust kanal igne + ustten yana (SHORT)', t, sar * 1.005)
        # ---- taban
        for b in range(LN + 10, n - uf - 1, 6 if tf == '4h' else 1):
            g = c[b]
            taban.append((tf, bool((l[b + 1:b + uf + 1] <= g * 0.9).any()), bool((l[b + 1:b + uf + 1] <= g * 0.8).any()),
                          bool((h[b + 1:b + uf + 1] >= g * 1.1).any()), bool((h[b + 1:b + uf + 1] >= g * 1.2).any()),
                          (1 - c[b + uf] / g) * 100 - KOM))
    return ev, taban


def yz(x):
    return f'%{x * 100:.0f}' if x == x else '-'


def satir(ad, x, orta):
    if not len(x):
        return f'  {ad}: olay yok'
    out = [f'  {ad}: n={len(x)} ({x.zaman.dt.date.nunique()} gun) | %10 dusus {yz(x.dn10.mean())}, %20 dusus {yz(x.dn20.mean())}, '
           f'%10 yukselis {yz(x.up10.mean())}, %20 yukselis {yz(x.up20.mean())} | sure sonu medyan %{x.ret.median():+.1f}']
    for s, sad in (('S1', 'stop+5/hedef-10'), ('S2', 'stop+10/hedef-20'), ('S3', 'stop son 3 mum tepesi/SAR, hedef-20'), ('S4', 'sadece sure')):
        g = x[s].dropna()
        if not len(g):
            continue
        kaz, kay = g[g > 0].sum(), -g[g < 0].sum()
        pf = kaz / kay if kay > 0 else float('inf')
        a, b = x[x.zaman < orta][s].dropna(), x[x.zaman >= orta][s].dropna()
        out.append(f'      SHORT {sad:<34} ort %{g.mean():+.2f} | PF {pf:.2f} | kazanan {yz((g > 0).mean())} | en kotu %{g.min():.1f} | '
                   f'1.yari %{a.mean() if len(a) else float("nan"):+.2f}, 2.yari %{b.mean() if len(b) else float("nan"):+.2f}')
    return '\n'.join(out)


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['tf', 'dn10', 'dn20', 'up10', 'up20', 'rs'])
    S = ['SHORT ANALIZI (giris: olay mumunun kapanisi; SHORT islem sonucu FIYAT %, komisyon %0.1 dahil)',
         'Not: "1.tur ideal" satiri karsilastirma icindir; orada %10/%20 YUKSELIS oranina bakin.']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        x0 = df[df.tf == tf]
        if not len(x0):
            continue
        t = tb[tb.tf == tf]
        orta = x0.zaman.quantile(0.5)
        S.append('')
        S.append(f'===== {tfad[tf]}, {HAD[tf]} icinde | TABAN: %10 dusus {yz(t.dn10.mean())}, %20 dusus {yz(t.dn20.mean())}, '
                 f'%10 yukselis {yz(t.up10.mean())}, %20 yukselis {yz(t.up20.mean())} | bolme {orta:%d.%m.%Y} =====')
        S.append(f'  RASTGELE SHORT (her mumda ac, sure sonunda kapat): ort %{t.rs.mean():+.2f}, kazanan {yz((t.rs > 0).mean())}  <- sinyallerin "sadece sure" sonucu bununla karsilastirilmali')
        for tur in sorted(x0.tur.unique()):
            x = x0[x0.tur == tur]
            S.append(satir(tur, x, orta))
            if 'SHORT' in tur:
                S.append(satir('   + HEPSI UYUMLU SHORT (TSI kirmizi, ust TSI kirmizi, fiyat SAR ort altinda)', x[x.hepsi], orta))
    S.append('')
    import analiz_kesisme as a1
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()} '
             f'(bunlardan kaldirilmis: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()}, olay: {int(df.sym.isin(a1.KALDIRILAN).sum())})')
    return '\n'.join(S)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, BARS[tf]) for tf in ('4h', '1d', '1w')}
    ev, tb, t0 = [], [], time.time()
    with ThreadPoolExecutor(st.THREADS) as ex:
        for k, (s, d) in enumerate(ex.map(load, syms), 1):
            if not a1.gecerli(s, d.get('4h')):
                continue
            try:
                e, t = analiz(s, d)
                ev += e; tb += t
            except Exception as er:
                print('hata', s, er)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    df = pd.DataFrame(ev)
    df.to_csv('short_analiz.csv', index=False)
    txt = ozet(df, tb)
    open('short_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
