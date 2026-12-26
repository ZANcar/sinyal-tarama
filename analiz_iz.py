# -*- coding: utf-8 -*-
# TEK SEFERLIK ANALIZ (taramayi ETKILEMEZ, emir GONDERMEZ)
# Soru (kullanici, CYBER / RARE): Buyuk hareketlerden ONCE fiyatta bir iz var mi?
# Pompa: 4S mum t kapanisindan sonraki 6 mum (1 gun) icinde en yuksek >= +%30.  "baslangic" = onceki 6 mumda pompa yoktu.
# Her 4S mum icin (sadece o ana kadar bilinen veriyle) ozellikler hesaplanir; P(pompa baslangici | ozellik) / taban = KAT.
import time
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st
import analiz_filtre as af
import analiz_mesafe as am
import analiz_piyasa as ap

ESIK = 0.30
U = 6


def ozellik(sym, df):
    o, h, l, c, qv, tm = (df[x].values.astype(float) for x in ('open', 'high', 'low', 'close', 'qv', 'time'))
    n = len(c)
    if n < 400:
        return None
    fut = pd.Series(h[::-1]).rolling(U, min_periods=U).max().values[::-1]          # h[t..t+U-1]
    ileri = np.full(n, np.nan)
    ileri[:-1] = fut[1:]                                                          # h[t+1..t+U]
    pompa = ileri / c - 1 >= ESIK
    bas = pompa & ~pd.Series(pompa).shift(1).rolling(U, min_periods=1).max().fillna(0).astype(bool).values
    s = lambda a: pd.Series(a)
    qs = s(qv)
    vol6 = qs.rolling(6).mean() / qs.shift(6).rolling(60).median()
    vol1 = qs / qs.shift(1).rolling(60).median()
    rng12 = (s(h).rolling(12).max() - s(l).rolling(12).min()) / s(c)
    sik = rng12 / rng12.shift(12).rolling(120).median()
    ret12 = s(c) / s(c).shift(12) - 1
    ret60 = s(c) / s(c).shift(60) - 1
    dd = s(c) / s(h).rolling(180).max() - 1
    hi, lo, up, dn = st.lrc(h, l, 300)
    mes = c / np.maximum(hi, lo) - 1
    son_kes = np.full(n, 999.0)
    k = -1
    upset = set(int(x) for x in up)
    for i in range(n):
        if i in upset:
            k = i
        if k >= 0:
            son_kes[i] = i - k
    mid = (hi + lo) / 2
    egim = (mid - s(mid).shift(6).values) / mid
    tv = am.tsi_deger(c)
    f = af.filtreler(df)
    D = pd.DataFrame(dict(sym=sym, zaman=pd.to_datetime(tm, unit='ms'), bas=bas, pompa=pompa,
                          vol6=vol6, vol1=vol1, sik=sik, ret12=ret12, ret60=ret60, dd=dd, mes=mes,
                          mavi_ust=hi > lo, son_kes=son_kes, egim=egim, tsi=tv, tsi_yesil=f['tsi'] & f['tsi_ok'],
                          sar_ust=c > np.nan_to_num(f['ort'], nan=np.inf)))
    D = D.iloc[320:n - U - 1]
    return D[~(D.pompa & ~D.bas)]          # pompa devam ederken (baslangic olmayan) mumlari cikar


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    print('coin:', len(syms))
    _, bd = 'BTCUSDT', st.klines(host, 'BTCUSDT', '4h', af.BARS['4h'])
    btc = ap.btc_baglam(bd, '4h')
    parts = []
    with ThreadPoolExecutor(st.THREADS) as ex:
        for s, df in ex.map(lambda s: (s, st.klines(host, s, '4h', af.BARS['4h'])), syms):
            if df is None or not a1.gecerli(s, df):
                continue
            try:
                d = ozellik(s, df)
                if d is not None:
                    parts.append(d)
            except Exception as er:
                print('hata', s, er)
    D = pd.concat(parts, ignore_index=True).merge(btc, on='zaman', how='left')
    D['btc_uyum'] = D.btc_uyum.fillna(False).astype(bool)
    taban = D.bas.mean()
    P = D[D.bas]
    orta = D.zaman.quantile(0.5)
    S = [f'POMPA ONCESI IZ ANALIZI | 4S | pompa = sonraki 1 gunde +%{ESIK*100:.0f} | kaldirilmis coinler dahil',
         f'mum: {len(D):,} | pompa baslangici: {len(P):,} ({P.sym.nunique()} coin) | TABAN olasilik: her mumda %{taban*100:.3f} (yaklasik {1/taban:.0f} mumda 1)',
         'KAT = P(pompa | ozellik) / taban. 1 = etkisiz, 3 = uc kat. "pompalarin %X" = pompalarin kacinda bu ozellik vardi. donem1/2 = ayni KAT iki yarida.', '']

    def sat(ad, m):
        x = D[m]
        if len(x) < 200:
            return f'  {ad:<44} mum {len(x):>8,} (cok az)'
        a, b = x[x.zaman < orta], x[x.zaman >= orta]
        ka = a.bas.mean() / D[D.zaman < orta].bas.mean() if len(a) else np.nan
        kb = b.bas.mean() / D[D.zaman >= orta].bas.mean() if len(b) else np.nan
        return (f'  {ad:<44} mum {len(x):>8,} | pompa {int(x.bas.sum()):>4} | P %{x.bas.mean()*100:.3f} | KAT {x.bas.mean()/taban:5.2f} | '
                f'pompalarin %{x.bas.sum()/len(P)*100:4.0f} | donem1/2 KAT {ka:.2f} / {kb:.2f}')

    for kol, ad in (('vol6', 'son 1 gun hacim / onceki 10 gun medyan'), ('vol1', 'son mum hacim / medyan'),
                    ('sik', 'son 2 gun fiyat araligi / normal (kucuk = sikisma)'), ('ret12', 'son 2 gun getiri'),
                    ('ret60', 'son 10 gun getiri'), ('dd', '30 gunluk tepeden uzaklik'), ('mes', 'LRC300 ust banda uzaklik'),
                    ('egim', 'LRC orta hat 1 gunluk egim'), ('tsi', 'TSI degeri')):
        S.append(f'-- {ad} ({kol}), dilimler --')
        q = D[kol].quantile([0, .1, .25, .5, .75, .9, 1]).values
        for i in range(len(q) - 1):
            m = (D[kol] >= q[i]) & ((D[kol] < q[i + 1]) if i < len(q) - 2 else (D[kol] <= q[i + 1]))
            S.append(sat(f'{q[i]:+.3f} .. {q[i+1]:+.3f}', m))
    S.append('-- tekil kosullar --')
    for ad, m in [('mavi ustte', D.mavi_ust), ('turuncu kesisme son 12 mumda', D.son_kes <= 12),
                  ('turuncu kesisme son 6 mumda', D.son_kes <= 6), ('TSI yesil', D.tsi_yesil), ('SAR ort ustu', D.sar_ust),
                  ('BTC uyumlu', D.btc_uyum)]:
        S.append(sat(ad, m))
    S.append('-- birlesik (CYBER gibi: kesisme sonrasi sikisma) --')
    for ad, m in [('sikisma (sik < 0.6)', D.sik < 0.6),
                  ('sikisma + hacim artisi (vol6 > 1.5)', (D.sik < 0.6) & (D.vol6 > 1.5)),
                  ('kesisme son 12 mum + sikisma', (D.son_kes <= 12) & (D.sik < 0.6)),
                  ('kesisme son 12 mum + hacim artisi', (D.son_kes <= 12) & (D.vol6 > 1.5)),
                  ('kesisme son 12 + sikisma + hacim', (D.son_kes <= 12) & (D.sik < 0.6) & (D.vol6 > 1.5)),
                  ('hacim patlamasi (vol1 > 3)', D.vol1 > 3), ('hacim patlamasi + sikisma', (D.vol1 > 3) & (D.sik < 0.6)),
                  ('30g tepeden -%50 + hacim artisi', (D.dd < -0.5) & (D.vol6 > 1.5))]:
        S.append(sat(ad, m))
    txt = '\n'.join(S)
    open('iz_ozet.txt', 'w').write(txt)
    print('\n=====OZET=====\n' + txt + '\n=====SON=====')


if __name__ == '__main__':
    main()
