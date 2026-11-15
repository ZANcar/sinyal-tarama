# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru: LONG kosulu olusan ama HEPSI UYUMLU OLMAYAN (TSI / ust TSI / SAR ort'tan en az biri eksik) kesismelerde SHORT islem.
# Ayrica: hangi filtre eksik, kac filtre eksik, ayni anda coklu kesisme (son 30 mumda 3+) var mi.
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_short as ash

H = ash.H


def analiz(sym, d):
    ev, taban = [], []
    for tf in ('4h', '1d'):
        df, ust = d.get(tf), d.get(af.UST[tf])
        if df is None or len(df) < af.LN + 60:
            continue
        o, h, l, c = (df[x].values for x in ('open', 'high', 'low', 'close'))
        ct, tm = df['close_time'].values, df['time'].values
        n, uf = len(c), H[tf]
        f = af.filtreler(df)
        uf_ = (ust['close_time'].values, *af.tsi_up(ust['close'].values)) if ust is not None and len(ust) > 30 else None
        hi, lo, up, dn = st.lrc(h, l, af.LN)
        allc = np.sort(np.concatenate([up, dn]))
        for idx, i in enumerate(allc):
            i = int(i)
            if i < af.LN + st.SLOPE_K:
                continue
            nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
            k_ev, yon = None, None
            for k in range(i, nxt):
                s = st.sinif(hi, lo, c, k)
                if s:
                    k_ev, yon = k, s
                    break
            if k_ev is None or k_ev - i > af.TAKIP[tf] or yon != 'LONG':
                continue
            k = k_ev
            if k + uf > n - 1:
                continue
            a = bool(f['tsi_ok'][k] and f['tsi'][k])
            b = False
            if uf_ is not None:
                p = np.searchsorted(uf_[0], ct[k], side='right') - 1
                b = bool(p >= 0 and uf_[2][p] and uf_[1][p])
            sar = bool(f['ort'][k] == f['ort'][k] and c[k] > f['ort'][k])
            coklu = int(((allc >= i - ash.COKLU_PENCERE[tf]) & (allc <= i)).sum()) >= 3
            stop3 = float(np.max(h[max(k - 2, 0):k + 1])) * 1.005
            r = dict(sym=sym, tf=tf, zaman=pd.to_datetime(tm[k], unit='ms'), tsi=a, tsi_ust=b, sar=sar,
                     eksik=3 - int(a) - int(b) - int(sar), coklu=coklu)
            r.update(ash.sonuc(o, h, l, c, k, uf, stop3))
            ev.append(r)
        for bb in range(af.LN + 10, n - uf - 1, 6 if tf == '4h' else 1):
            taban.append((tf, (1 - c[bb + uf] / c[bb]) * 100 - ash.KOM))
    return ev, taban


def ozet(df, tb):
    tb = pd.DataFrame(tb, columns=['tf', 'rs'])
    S = ['UYUMSUZ LONG SINYALLERINDE SHORT (LONG kosulu var ama HEPSI UYUMLU degil) | kaldirilmis coinler dahil',
         'SHORT sonuc FIYAT %, komisyon %0.1 dahil. S2 = stop +%10 / hedef -%20, S3 = stop son 3 mum tepesi / hedef -%20, S4 = sadece sure']
    tfad = {'4h': '4S', '1d': 'G'}
    for tf in ('4h', '1d'):
        x0 = df[df.tf == tf]
        if not len(x0):
            continue
        orta = x0.zaman.quantile(0.5)
        S.append('')
        S.append(f'===== {tfad[tf]} ({ash.HAD[tf]}) | RASTGELE SHORT sadece sure: ort %{tb[tb.tf == tf].rs.mean():+.2f} | bolme {orta:%d.%m.%Y} =====')
        hep = (x0.eksik == 0)
        gruplar = [
            ('HEPSI UYUMLU (karsilastirma, bunlar LONG kazaniyordu)', x0[hep]),
            ('UYUMSUZ (en az 1 eksik)', x0[~hep]),
            ('  1 eksik', x0[x0.eksik == 1]),
            ('  2 eksik', x0[x0.eksik == 2]),
            ('  3 eksik (hicbiri yok)', x0[x0.eksik == 3]),
            ('  TSI (kendi) kirmizi', x0[~x0.tsi]),
            ('  ust TSI kirmizi', x0[~x0.tsi_ust]),
            ('  fiyat SAR ort altinda', x0[~x0.sar]),
            ('  ust TSI kirmizi VE TSI kirmizi', x0[~x0.tsi_ust & ~x0.tsi]),
            ('UYUMSUZ + coklu kesisme', x0[~hep & x0.coklu]),
            ('coklu kesisme (uyumdan bagimsiz)', x0[x0.coklu]),
        ]
        for ad, x in gruplar:
            S.append(ash.satir(ad, x, orta).replace('stop+5/hedef-10', 'S1 stop+5/hedef-10')
                     .replace('stop+10/hedef-20', 'S2 stop+10/hedef-20')
                     .replace('stop son 3 mum tepesi/SAR, hedef-20', 'S3 stop son3 tepe/hedef-20')
                     .replace('sadece sure', 'S4 sadece sure'))
    S.append('')
    import analiz_kesisme as a1
    S.append(f'Donem: {df.zaman.min():%d.%m.%Y} - {df.zaman.max():%d.%m.%Y}, coin: {df.sym.nunique()} (kaldirilmis: {df[df.sym.isin(a1.KALDIRILAN)].sym.nunique()})')
    return '\n'.join(S)


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    def load(s):
        return s, {tf: st.klines(host, s, tf, af.BARS[tf]) for tf in ('4h', '1d', '1w')}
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
    df.to_csv('uyumsuz_analiz.csv', index=False)
    txt = ozet(df, tb)
    open('uyumsuz_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
