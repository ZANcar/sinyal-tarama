# -*- coding: utf-8 -*-
# TEK SEFERLIK (analiz dali, emir YOK): Binance spotta OLMAYAN coinlerin (Alpha, sadece vadeli, diger borsalar) GUNLUK verisi.
# Hedef: CoinGecko ilk 3000 (piyasa_degeri.csv.gz) icinden gunluk.csv.gz'de olmayanlar.
# Kaynak sirasi: MEXC, Gate (en uzun gecmis secilir), yoksa KuCoin, Bitget, Binance Alpha; hicbiri yoksa CoinGecko (sadece kapanis, high=low=close).
# Farkli token korumasi: son kapanis / CoinGecko fiyati 0.5-2 araliginda olmali. Cikti: gunluk_ek.csv.gz (+ kaynak, cg_id)
import time, requests, pandas as pd, numpy as np, sys
from concurrent.futures import ThreadPoolExecutor
from veri_dok import kucoin
from analiz_2020 import gate

H = {'User-Agent': 'Mozilla/5.0'}


def _df(rows):
    if not rows:
        return None
    d = pd.DataFrame(rows, columns=['t', 'high', 'low', 'close'])
    d['tarih'] = pd.to_datetime(d.t, unit='ms').dt.normalize()
    d = d.drop_duplicates('tarih').set_index('tarih')[['high', 'low', 'close']].astype(float).sort_index()
    return d if len(d) else None


def mexc(base):
    out, end = [], None
    for _ in range(5):
        p = dict(symbol=f'{base}USDT', interval='1d', limit=1000)
        if end:
            p['endTime'] = end
        try:
            r = requests.get('https://api.mexc.com/api/v3/klines', params=p, timeout=20, headers=H).json()
        except Exception:
            break
        if not isinstance(r, list) or not r:
            break
        out = r + out
        end = int(r[0][0]) - 1
        if len(r) < 1000:
            break
    return _df([(int(x[0]), x[2], x[3], x[4]) for x in out])


def bitget(base):
    try:
        r = requests.get('https://api.bitget.com/api/v2/spot/market/candles',
                         params=dict(symbol=f'{base}USDT', granularity='1day', limit=1000), timeout=20, headers=H).json()
        x = r.get('data') or []
        return _df([(int(k[0]), k[2], k[3], k[4]) for k in x])
    except Exception:
        return None


ALPHA = {}


def alpha_liste():
    for url in ('https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/cex/alpha/all/token/list',):
        try:
            r = requests.get(url, timeout=30, headers=H).json()
            for t in r.get('data') or []:
                if t.get('symbol') and t.get('alphaId'):
                    ALPHA.setdefault(t['symbol'].upper(), t['alphaId'])
        except Exception as e:
            print('alpha liste hata', e)
    print('Alpha token:', len(ALPHA), flush=True)


def alpha(base):
    aid = ALPHA.get(base)
    if not aid:
        return None
    try:
        r = requests.get('https://www.binance.com/bapi/defi/v1/public/alpha-trade/klines',
                         params=dict(symbol=f'{aid}USDT', interval='1d', limit=1000), timeout=20, headers=H).json()
        x = r.get('data') or []
        return _df([(int(k[0]), k[2], k[3], k[4]) for k in x])
    except Exception:
        return None


def cg(cid):
    for den in range(4):
        try:
            r = requests.get(f'https://api.coingecko.com/api/v3/coins/{cid}/market_chart', params=dict(vs_currency='usd', days=365), timeout=30)
            if r.status_code == 200:
                p = pd.DataFrame(r.json().get('prices', []), columns=['t', 'c'])
                if not len(p):
                    return None
                p['tarih'] = pd.to_datetime(p.t, unit='ms').dt.normalize()
                g = p.groupby('tarih').c.last()
                return pd.DataFrame(dict(high=g, low=g, close=g))
            time.sleep(20)
        except Exception:
            time.sleep(20)
    return None


def uygun(d, fiyat):
    if d is None or len(d) < 5 or not fiyat or fiyat != fiyat:
        return False
    o = d.close.iloc[-1] / fiyat
    return 0.5 <= o <= 2


def tek(row):
    base, fiyat = row['sembol'], row['fiyat']
    adaylar = []
    for ad, f in (('mexc', mexc), ('gate', gate)):
        try:
            d = f(base)
        except Exception:
            d = None
        if uygun(d, fiyat):
            adaylar.append((len(d), ad, d))
    if not adaylar:
        for ad, f in (('kucoin', kucoin), ('bitget', bitget), ('alpha', alpha)):
            try:
                d = f(base)
            except Exception:
                d = None
            if uygun(d, fiyat):
                adaylar.append((len(d), ad, d))
                break
    if not adaylar:
        return base, None, None
    n, ad, d = max(adaylar, key=lambda x: x[0])
    return base, ad, d


def main():
    P = pd.read_csv('piyasa_degeri.csv.gz')
    G = pd.read_csv('gunluk.csv.gz', usecols=['sym'])
    var = {s[:-4] for s in G.sym.unique()}
    C = P[(P.kaynak == 'cg') & ~P.sembol.str.upper().isin(var)].copy()
    C['sembol'] = C.sembol.str.upper()
    C = C[C.sembol.str.fullmatch(r'[A-Z0-9]{2,15}')].drop_duplicates('sembol')
    print('hedef coin:', len(C), flush=True)
    alpha_liste()
    out, yok = [], []
    with ThreadPoolExecutor(8) as ex:
        for k, (base, ad, d) in enumerate(ex.map(tek, C.to_dict('records')), 1):
            if d is None:
                yok.append(base)
            else:
                out.append(d.assign(sym=base + 'USDT', kaynak=ad).reset_index())
            if k % 100 == 0:
                print(k, '/', len(C), 'bulunan', len(out), flush=True)
    print('borsa verisi bulunan:', len(out), '| bulunamayan:', len(yok), flush=True)
    # CoinGecko kapanis: bulunamayanlardan en buyuk 300 (yavas, sirayla)
    C2 = C[C.sembol.isin(yok)].sort_values('rank').head(300)
    for k, r in enumerate(C2.itertuples(), 1):
        d = cg(r.id)
        if uygun(d, r.fiyat):
            out.append(d.assign(sym=r.sembol + 'USDT', kaynak='cg_kapanis').reset_index())
        time.sleep(7)
        if k % 50 == 0:
            print('cg', k, flush=True)
    E = pd.concat(out, ignore_index=True)
    E.to_csv('gunluk_ek.csv.gz', index=False, compression='gzip')
    print(E.groupby('kaynak').sym.nunique().to_string())
    ev = E[E.sym == 'EVAAUSDT']
    print('EVAA:', len(ev), ev.kaynak.unique(), ev.tarih.min() if len(ev) else None)


if __name__ == '__main__':
    main()
