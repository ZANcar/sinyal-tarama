# ARASTIRMA (emir YOK): Binance arsivi, delist olanlar dahil. USDT spot tum semboller; 1d (2017-08..) ve 4h (2023-01..) aylik zip -> csv.gz
import requests, re, io, zipfile, gzip, csv, concurrent.futures as cf, time
BASE = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
def listele():
    syms, marker = [], ''
    while True:
        r = requests.get(BASE, params={'delimiter': '/', 'prefix': 'data/spot/monthly/klines/', 'marker': marker}, timeout=60)
        syms += re.findall(r'<CommonPrefixes><Prefix>data/spot/monthly/klines/([^/<]+)/</Prefix>', r.text)
        m = re.search(r'<NextMarker>([^<]+)</NextMarker>', r.text)
        if not m: break
        marker = m.group(1)
    return sorted(set(s for s in syms if s.endswith('USDT')))
def aylar(bas_y, bas_m):
    out = []
    y, m = bas_y, bas_m
    while (y, m) <= (2026, 11):
        out.append(f'{y:04d}-{m:02d}'); m += 1
        if m == 13: y, m = y + 1, 1
    return out
def indir(args):
    sym, iv, ay = args
    url = f'{BASE}/data/spot/monthly/klines/{sym}/{iv}/{sym}-{iv}-{ay}.zip'
    for _ in range(3):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 404: return []
            if r.status_code != 200: time.sleep(1); continue
            z = zipfile.ZipFile(io.BytesIO(r.content))
            rows = list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))))
            return [[sym, iv] + row[:6] for row in rows if row and row[0].isdigit()]
        except Exception:
            time.sleep(1)
    return []
syms = listele()
print('USDT sembol sayisi', len(syms))
open('arsiv_semboller.txt', 'w').write('\n'.join(syms))
isler = [(s, '1d', a) for s in syms for a in aylar(2017, 8)] + [(s, '4h', a) for s in syms for a in aylar(2023, 1)]
print('istek', len(isler))
with gzip.open('arsiv_mum.csv.gz', 'wt', newline='') as f, cf.ThreadPoolExecutor(16) as ex:
    w = csv.writer(f); w.writerow(['sym', 'aralik', 'acilis_ms', 'open', 'high', 'low', 'close', 'volume'])
    n = 0
    for rows in ex.map(indir, isler, chunksize=64):
        for row in rows: w.writerow(row)
        n += 1
        if n % 5000 == 0: print('ilerleme', n, flush=True)
print('bitti')
