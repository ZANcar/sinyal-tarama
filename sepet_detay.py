# TEK SEFERLIK (analiz dali, emir YOK): kullanicinin gonderdigi sepetteki coinlerin CoinGecko ayrintilari.
import requests, time, pandas as pd, json
IDS='evaa-protocol folks aevo-exchange based-one kyber-network-crystal chainopera-ai vana impossible-cloud-network-token zencash enjincoin paris-saint-germain-fan-token bubblemaps wazirx space-id stellar dash atletico-madrid prometeus saga-2 biconomy momentum-3 infinex-2 mubarak thena avantis dogecoin bitlayer-bitvm'.split()
def get(url, **p):
    for _ in range(5):
        r = requests.get(url, params=p, timeout=30)
        if r.status_code == 200: return r.json()
        print('durum', r.status_code, url, flush=True); time.sleep(25)
    return None
for q in ('RECT', 'XCX'):
    j = get('https://api.coingecko.com/api/v3/search', query=q)
    print('ARA', q, [(c['id'], c['symbol'], c.get('market_cap_rank')) for c in (j or {}).get('coins', [])[:6]])
    time.sleep(6)
ara = []
for q in ('RECT', 'XCX'):
    j = get('https://api.coingecko.com/api/v3/search', query=q) or {}
    ara += [c['id'] for c in j.get('coins', []) if c['symbol'].upper() == q][:2]
    time.sleep(6)
m = get('https://api.coingecko.com/api/v3/coins/markets', vs_currency='usd', ids=','.join(IDS + ara), per_page=250)
rows = []
for c in m or []:
    time.sleep(7)
    ch = get(f"https://api.coingecko.com/api/v3/coins/{c['id']}/market_chart", vs_currency='usd', days=365)
    pr = pd.DataFrame((ch or {}).get('prices', []), columns=['t', 'p'])
    ilk = None
    d = get(f"https://api.coingecko.com/api/v3/coins/{c['id']}", localization='false', tickers='false', market_data='false', community_data='false', developer_data='false')
    if d: ilk = d.get('genesis_date')
    rows.append(dict(id=c['id'], sembol=c['symbol'].upper(), fiyat=c['current_price'], mcap=c['market_cap'], fdv=c.get('fully_diluted_valuation'),
                     dolasim=c.get('circulating_supply'), toplam=c.get('total_supply'), maks=c.get('max_supply'), ath=c['ath'], ath_t=c['ath_date'][:10],
                     atl=c['atl'], atl_t=c['atl_date'][:10], genesis=ilk, kategori=','.join((d or {}).get('categories') or [])[:80],
                     min1y=pr.p.min() if len(pr) else None, max1y=pr.p.max() if len(pr) else None, ilk_veri=pd.to_datetime(pr.t.min(), unit='ms').date() if len(pr) else None))
    print('ok', c['id'], flush=True)
D = pd.DataFrame(rows)
print('=====SEPET=====')
print(D.to_json(orient='records'))
print('=====SON=====')
