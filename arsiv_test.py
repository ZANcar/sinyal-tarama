# ARASTIRMA (emir YOK): Binance arsivinde (delist olanlar dahil) USDT spot sembolleri ve ornek indirme testi
import requests, re
base = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
sym_list = []
marker = ''
for _ in range(50):
    r = requests.get(base, params={'delimiter': '/', 'prefix': 'data/spot/monthly/klines/', 'marker': marker, 'max-keys': 1000}, timeout=60)
    print('listing', r.status_code, len(r.text))
    if r.status_code != 200: break
    keys = re.findall(r'<CommonPrefixes><Prefix>data/spot/monthly/klines/([^/<]+)/</Prefix>', r.text)
    sym_list += keys
    if '<IsTruncated>true</IsTruncated>' not in r.text: break
    marker = keys[-1] if keys else marker
    if not keys: break
usdt = sorted(set(s for s in sym_list if s.endswith('USDT')))
print('toplam sembol', len(sym_list), 'USDT', len(usdt))
open('arsiv_usdt_semboller.txt', 'w').write('\n'.join(usdt))
for test in ['FTTUSDT', 'LUNAUSDT']:
    for iv in ['1w', '4h']:
        url = f'{base}/data/spot/monthly/klines/{test}/{iv}/{test}-{iv}-2022-05.zip'
        r = requests.get(url, timeout=60)
        print(test, iv, r.status_code, len(r.content))
