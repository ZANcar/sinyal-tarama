# ARASTIRMA VERI (emir YOK): arsiv 2026-11-30 sonrasini tamamlar. Her sembol icin 1d ve 4h mumlari (startTime=2026-11-30 UTC) -> dec_veri.csv.gz
import requests, gzip, csv, concurrent.futures as cf, time
HOSTS = ['https://data-api.binance.vision', 'https://api.binance.com', 'https://api1.binance.com', 'https://api2.binance.com']
START = 1796083200000  # 2026-11-30 00:00 UTC (ms)
syms = [s.strip() for s in open('arsiv_semboller.txt', encoding='utf-8') if s.strip()]
def cek(args):
    sym, iv = args
    for _ in range(3):
        for host in HOSTS:
            try:
                r = requests.get(host + '/api/v3/klines', params={'symbol': sym, 'interval': iv, 'startTime': START, 'limit': 1000}, timeout=60)
            except Exception:
                continue
            if r.status_code == 200:
                return [[sym, iv, k[0], k[1], k[2], k[3], k[4], k[5]] for k in r.json()]
            if r.status_code == 400:  # gecersiz/delist sembol
                return []
        time.sleep(1)
    return []
isler = [(s, iv) for s in syms for iv in ['1d', '4h']]
n = 0
with gzip.open('dec_veri.csv.gz', 'wt', newline='') as f, cf.ThreadPoolExecutor(8) as ex:
    w = csv.writer(f); w.writerow(['sym', 'aralik', 'acilis_ms', 'open', 'high', 'low', 'close', 'volume'])
    for rows in ex.map(cek, isler):
        w.writerows(rows); n += len(rows)
print('sembol', len(syms), 'satir', n)
