# TEK SEFERLIK VERI CEKME (analiz dali, emir YOK): VIX gecmisi (Cboe) + UVXY / SVXY gunluk (yfinance) -> veri dali
import io, requests, pandas as pd, yfinance as yf
r = requests.get('https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv',
                 timeout=120, headers={'User-Agent': 'Mozilla/5.0'})
print('cboe', r.status_code, len(r.text))
vix = pd.read_csv(io.StringIO(r.text))
vix.to_csv('vix_gecmis.csv', index=False)
print('vix son', vix.tail(2).to_string())
e = yf.download(['UVXY', 'SVXY', '^VIX'], period='max', interval='1d', auto_adjust=False, progress=False)
e = e.stack(level=1).reset_index().rename(columns={'Ticker': 'sym', 'Date': 'tarih'})
e.columns = [c.lower() if isinstance(c, str) else c for c in e.columns]
e.to_csv('uvxy_svxy_gunluk.csv', index=False)
print('etf satir', len(e), 'son', e.tail(3).to_string())
# 1 saatlik (son 730 gun, yfinance siniri) -> 4 saatlik testte kullanilir
h = yf.download(['UVXY', 'SVXY', '^VIX'], period='730d', interval='1h', auto_adjust=False, progress=False)
h = h.stack(level=1).reset_index().rename(columns={'Ticker': 'sym', 'Datetime': 'zaman'})
h.columns = [c.lower() if isinstance(c, str) else c for c in h.columns]
h.to_csv('etf_vix_1saat.csv', index=False)
print('1saat satir', len(h), 'son', h.tail(2).to_string())
