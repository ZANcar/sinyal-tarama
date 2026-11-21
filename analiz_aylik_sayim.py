# TEK SEFERLIK: her ay kac coinde AYLIK LRC10 turuncu / yesil kesisme oldu? (piyasa geneli dip isareti mi)
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
import sinyal_tarama as st


def main():
    import analiz_kesisme as a1
    host = st.pick_host()
    syms = a1.coin_listesi(host)
    with ThreadPoolExecutor(st.THREADS) as ex:
        data = dict(ex.map(lambda s: (s, st.klines(host, s, '1M', 120)), syms))
    rows = []
    for s, df in data.items():
        if df is None or len(df) < 14:
            continue
        h, l, c = df.high.values, df.low.values, df.close.values
        hi, lo, up, dn = st.lrc(h, l, 10)
        ay = pd.to_datetime(df.time.values, unit='ms').to_period('M')
        upi, dni = set(int(i) for i in up), set(int(i) for i in dn)
        for i in range(10, len(c)):
            r12 = (c[i + 12] / c[i] - 1) * 100 if i + 12 < len(c) else np.nan
            rows.append(dict(sym=s, ay=ay[i], tur=i in upi, yes=i in dni, r12=r12))
    D = pd.DataFrame(rows)
    b = data['BTCUSDT']
    bay = pd.to_datetime(b.time.values, unit='ms').to_period('M')
    bc = pd.Series(b.close.values, index=bay)
    G = D.groupby('ay').agg(coin=('sym', 'count'), tur=('tur', 'sum'), yes=('yes', 'sum'), alt12=('r12', 'median'))
    G['tur_pct'] = G.tur / G.coin * 100
    G['btc'] = bc.reindex(G.index).values
    G['btc12'] = (bc.shift(-12).reindex(G.index).values / G.btc - 1) * 100
    S = ['AYLIK LRC10 KESISME SAYIMI (her ay kac coinde) | turuncu = mavi kirmiziyi yukari kesti | 12 ay sonrasi: BTC getirisi ve altcoin medyan getirisi',
         f'{"ay":<8} {"coin":>4} {"turuncu":>8} {"%":>5} {"yesil":>6} | {"BTC":>8} {"BTC 12ay":>9} {"alt 12ay":>9}']
    for a, r in G.iterrows():
        bar = '#' * int(round(r.tur_pct / 2))
        S.append(f'{str(a):<8} {int(r.coin):>4} {int(r.tur):>8} {r.tur_pct:>5.0f} {int(r.yes):>6} | {r.btc:>8.0f} {r.btc12:>+8.0f}% {r.alt12:>+8.0f}% {bar}')
    v = G.dropna(subset=['btc12'])
    v = v[v.coin >= 30]
    if len(v) > 5:
        hi_ = v[v.tur_pct >= v.tur_pct.quantile(0.8)]
        lo_ = v[v.tur_pct < v.tur_pct.quantile(0.8)]
        S.append('')
        S.append(f'(en az 30 coinli aylar) turuncu orani en yuksek %20 aylar ({len(hi_)} ay): sonraki 12 ay BTC medyan %{hi_.btc12.median():+.0f}, altcoin medyan %{hi_.alt12.median():+.0f}')
        S.append(f'                         diger aylar ({len(lo_)} ay): sonraki 12 ay BTC medyan %{lo_.btc12.median():+.0f}, altcoin medyan %{lo_.alt12.median():+.0f}')
        S.append(f'korelasyon (turuncu % ile BTC 12 ay): {v.tur_pct.corr(v.btc12):+.2f}, (altcoin 12 ay): {v.tur_pct.corr(v.alt12):+.2f}')
    print('\n=====OZET=====\n' + '\n'.join(S) + '\n=====SON=====')


if __name__ == '__main__':
    main()
