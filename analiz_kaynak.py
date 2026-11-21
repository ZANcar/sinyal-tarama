# TEK SEFERLIK: alternatif veri kaynaklarinin ne kadar eski HAFTALIK veri verdigini dene (GitHub sunucusundan erisim + en eski tarih)
import time, requests, pandas as pd
COINS = ['BTC', 'ETH', 'ADA', 'MATIC', 'FTM', 'SAND', 'MANA', 'AXS', 'DOGE', 'SHIB', 'PEPE', 'CHZ', 'ENJ', 'SOL', 'THETA', 'ONE', 'LUNA', 'HBAR']
T0 = 1325376000          # 2012-01-01
NOW = int(time.time())
def d(ts): return pd.to_datetime(ts, unit='s').strftime('%m.%Y')
def kucoin(c):
    r = requests.get('https://api.kucoin.com/api/v1/market/candles', params=dict(type='1week', symbol=f'{c}-USDT', startAt=T0, endAt=NOW), timeout=20).json()
    x = r.get('data') or []
    return (d(int(x[-1][0])), len(x)) if x else None
def okx(c):
    # history-candles geriye dogru sayfa: en eskiyi bulmak icin sayfala
    after, en, n = '', None, 0
    for _ in range(30):
        r = requests.get('https://www.okx.com/api/v5/market/history-candles', params=dict(instId=f'{c}-USDT', bar='1W', limit=100, **({'after': after} if after else {})), timeout=20).json()
        x = r.get('data') or []
        if not x: break
        n += len(x); en = int(x[-1][0]) // 1000; after = x[-1][0]
        if len(x) < 100: break
    return (d(en), n) if en else None
def gate(c):
    r = requests.get('https://api.gateio.ws/api/v4/spot/candlesticks', params=dict(currency_pair=f'{c}_USDT', interval='7d', **{'from': T0}, to=NOW), timeout=20).json()
    if isinstance(r, list) and r: return (d(int(r[0][0])), len(r))
    r = requests.get('https://api.gateio.ws/api/v4/spot/candlesticks', params=dict(currency_pair=f'{c}_USDT', interval='7d', limit=1000), timeout=20).json()
    return (d(int(r[0][0])) + ' (limit)', len(r)) if isinstance(r, list) and r else (str(r)[:60] if r else None)
def bitfinex(c):
    r = requests.get(f'https://api-pub.bitfinex.com/v2/candles/trade:7D:t{c}USD/hist', params=dict(start=T0 * 1000, sort=1, limit=10000), timeout=20).json()
    return (d(int(r[0][0]) // 1000), len(r)) if isinstance(r, list) and r and isinstance(r[0], list) else None
def poloniex(c):
    r = requests.get(f'https://api.poloniex.com/markets/{c}_USDT/candles', params=dict(interval='WEEK_1', startTime=T0 * 1000, limit=500), timeout=20).json()
    return (d(int(r[0][12]) // 1000), len(r)) if isinstance(r, list) and r and isinstance(r[0], list) else (str(r)[:60] if r else None)
def mexc(c):
    r = requests.get('https://api.mexc.com/api/v3/klines', params=dict(symbol=f'{c}USDT', interval='1M', startTime=T0 * 1000, limit=1000), timeout=20).json()
    return (d(int(r[0][0]) // 1000), len(r)) if isinstance(r, list) and r else (str(r)[:60] if r else None)
def cryptocompare(c):
    r = requests.get('https://min-api.cryptocompare.com/data/v2/histoday', params=dict(fsym=c, tsym='USD', allData='true'), timeout=30).json()
    x = (r.get('Data') or {}).get('Data') or []
    x = [k for k in x if k.get('close')]
    return (d(x[0]['time']), len(x)) if x else (r.get('Message', '')[:60] or None)
def binance(c):
    r = requests.get('https://data-api.binance.vision/api/v3/klines', params=dict(symbol=f'{c}USDT', interval='1w', startTime=T0 * 1000, limit=1000), timeout=20).json()
    return (d(int(r[0][0]) // 1000), len(r)) if isinstance(r, list) and r else None
K = dict(binance=binance, kucoin=kucoin, okx=okx, gate=gate, mexc=mexc, bitfinex=bitfinex, poloniex=poloniex, cryptocompare=cryptocompare)
print('=====OZET=====')
print('en eski haftalik/aylik mum (ay.yil) ve mum sayisi; - = yok / hata')
print('coin    ' + ''.join(f'{k:<22}' for k in K))
for c in COINS:
    row = []
    for k, f in K.items():
        try:
            v = f(c)
            row.append(f'{v[0]} ({v[1]})' if isinstance(v, tuple) else ('-' if not v else str(v)[:20]))
        except Exception as e:
            row.append('HATA ' + type(e).__name__)
        time.sleep(0.15)
    print(f'{c:<8}' + ''.join(f'{x:<22}' for x in row))
print('=====SON=====')
