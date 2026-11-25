# AY SONU TAKIP (24.11 - 01.12.2026) - sadece BILGI, emir YOK, taramayi ETKILEMEZ.
# LSK'nin Agustos 2026 profili (aylik LRC20 cizgileri yapisik, aylik TSI yesil, fiyat dibe yakin,
# ay yukselisle kapanir ve en yakin aylik SAR'a mesafe ~%50-60'a iner) icin secilen coinleri gunluk izler.
# Cikti: ay_takip.txt (bugunun tablosu) + ay_takip_gecmis.csv (her gunun satirlari, karsilastirma icin)
import datetime, os, sys
import numpy as np, pandas as pd, requests
import st_main as st     # main dalindaki sinyal_tarama.py (workflow kopyalar)

BIN = ['ILV', 'BAND', 'IQ', 'FIDA', 'KNC', 'TKO', 'SSV', 'ID', 'AUDIO', 'BEL', 'HIVE', 'NEO', 'SPELL', 'MANTA', 'AGLD', 'GAS', '1INCH', 'ENJ']
GATE = ['VR', 'CAGA', 'FLR']
H = {'User-Agent': 'Mozilla/5.0'}


def bin_k(sym, iv, lim=1000):
    for host in st.HOSTS:
        try:
            r = requests.get(host + '/api/v3/klines', params=dict(symbol=sym + 'USDT', interval=iv, limit=lim), timeout=20, headers=H)
            if r.status_code == 200:
                d = pd.DataFrame(r.json()).iloc[:, :5]
                d.columns = ['t', 'open', 'high', 'low', 'close']
                d['t'] = pd.to_datetime(d.t, unit='ms')
                return d.set_index('t').astype(float)
        except Exception:
            pass
    return None


def gate_d(sym):
    try:
        r = requests.get('https://api.gateio.ws/api/v4/spot/candlesticks',
                         params=dict(currency_pair=sym + '_USDT', interval='1d', limit=1000), timeout=20, headers=H).json()
        d = pd.DataFrame([(int(x[0]), float(x[5]), float(x[3]), float(x[4]), float(x[2])) for x in r],
                         columns=['t', 'open', 'high', 'low', 'close'])
        d['t'] = pd.to_datetime(d.t, unit='s')
        return d.set_index('t').sort_index()
    except Exception as e:
        print('gate hata', sym, e)
        return None


AGG = {'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}


def ema(a, n):
    return pd.Series(a).ewm(span=n, adjust=False).mean().values


def tsi_yon(c):
    if len(c) < 25:
        return '?'
    pc = np.diff(c, prepend=c[0])
    with np.errstate(invalid='ignore', divide='ignore'):
        t = ema(ema(pc, 9), 3) / ema(ema(np.abs(pc), 9), 3)
    lr = pd.Series(t).rolling(10).apply(lambda v: np.polyval(np.polyfit(range(10), v, 1), 9), raw=True).values
    return 'Y' if lr[-1] > lr[-2] else 'K'


def sar_ust(D):
    h, l, c = (D[k].values.astype(float) for k in ('high', 'low', 'close'))
    S = np.array([s for _, s in st._sar6(h, l, c)])[:, -1]
    S = S[~np.isnan(S)]
    ust = S[S > c[-1]]
    return len(ust), len(S), (ust.min() / c[-1] - 1) if len(ust) else np.nan


def sar_iki(D):
    h, l, c = (D[k].values.astype(float) for k in ('high', 'low', 'close'))
    S = np.array([s for _, s in st._sar6(h, l, c)])[:, -1]
    S = S[~np.isnan(S)]
    u, a = S[S > c[-1]], S[S < c[-1]]
    return len(u), (u.min() / c[-1] - 1) if len(u) else np.nan, (a.max() / c[-1] - 1) if len(a) else np.nan, (u.min() if len(u) else np.nan), (a.max() if len(a) else np.nan)


def satir(coin, D, M, W, kaynak):
    h, l, c = (M[k].values.astype(float) for k in ('high', 'low', 'close'))
    hi, lo, up, dn = st.lrc(h, l, 20)
    gap = (hi[-1] - lo[-1]) / c[-1]
    kanal_alt = lo - pd.Series(l).rolling(20).std(ddof=0).values
    n_ust, n_tum, mes = sar_ust(M)
    wn, wt, wmes = sar_ust(W)
    son = lambda a: M.index[a[-1]].strftime('%m.%y') if len(a) else '-'
    gn, gu, ga, gus, gas = sar_iki(D)
    whi, wlo, wup, wdn = st.lrc(W.high.values.astype(float), W.low.values.astype(float), 100)
    h100 = ('TURUNCU' if whi[-1] > wlo[-1] else 'yesil') if len(W) > 101 else '-'
    acilis = M.open.values[-1]
    return dict(tarih=D.index[-1].strftime('%d.%m'), coin=coin, kaynak=kaynak, fiyat=c[-1],
                ay_degisim=c[-1] / acilis - 1, onceki_ay=c[-2] / M.open.values[-2] - 1,
                lrc20=('TURUNCU' if gap > 0 else 'yesil'), fark=gap, son_tur=son(up), son_yes=son(dn),
                mavi_egim=np.sign(hi[-1] - hi[-2]), kirmizi_egim=np.sign(lo[-1] - lo[-2]), mavi_hizli=(hi[-1] - hi[-2]) > (lo[-1] - lo[-2]),
                kanal_alt_egim=np.sign(kanal_alt[-1] - kanal_alt[-2]),
                tsi_ay=tsi_yon(c), tsi_h=tsi_yon(W.close.values), tsi_g=tsi_yon(D.close.values),
                ay_sar_ust=f'{n_ust}/{n_tum}', ay_sar_mes=mes, h_sar_ust=f'{wn}/{wt}', h_sar_mes=wmes,
                dibe=c[-1] / l.min() - 1, g_sar_ust=gn, g_sar_ust_mes=gu, g_sar_alt_mes=ga, g_sar_ust_fiyat=gus, g_sar_alt_fiyat=gas, h_lrc100=h100,
                lsk_sinyal=bool(c[-1] > acilis and not np.isnan(mes) and mes <= 0.6))


def main():
    L = []
    for coin in BIN:
        D, W, M = bin_k(coin, '1d'), bin_k(coin, '1w'), bin_k(coin, '1M')
        if D is None or M is None or len(M) < 23:
            print('veri yok', coin); continue
        L.append(satir(coin, D, M, W, 'binance'))
    for coin in GATE:
        D = gate_d(coin)
        if D is None or len(D) < 400:
            print('veri yok', coin); continue
        M = D.resample('MS').agg(AGG).dropna()
        W = D.resample('W-MON', label='left', closed='left').agg(AGG).dropna()
        if len(M) < 23:
            print('kisa', coin); continue
        L.append(satir(coin, D, M, W, 'gate'))
    R = pd.DataFrame(L)
    R['calisma'] = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M')
    eski = pd.read_csv('ay_takip_gecmis.csv') if os.path.exists('ay_takip_gecmis.csv') else pd.DataFrame()
    pd.concat([eski, R]).to_csv('ay_takip_gecmis.csv', index=False)
    R = R.sort_values(['lsk_sinyal', 'ay_sar_mes'], ascending=[False, True])
    yz = lambda v: '-' if v != v else f'{v * 100:+.0f}%'
    S = [f"AY SONU TAKIP | calisma {R.calisma.iloc[0]} UTC | son gunluk mum {R.tarih.iloc[0]} (acik olabilir)",
         "LSK sinyali = bu ay yukselisle gidiyor VE en yakin ustteki aylik SAR %60 icinde (LSK Agustos 2026: +%40 ay, SAR +%51)",
         "kolonlar: ay = Kasim mumu acilisa gore | LRC20 aylik (fark=cizgiler arasi/fiyat) | mavi/kirmizi egim + yukari - asagi | kanalAlt = alt kanal cizgisi yonu",
         "TSI ay/hafta/gun Y yesil K kirmizi | AY SAR: ustteki/toplam, en yakin ustteki mesafe | H SAR ayni haftalik", ""]
    for _, r in R.iterrows():
        S.append(f"{'>>' if r.lsk_sinyal else '  '} {r.coin:6s} {r.fiyat:<10.5g} ay {yz(r.ay_degisim):>5s} | LRC20 {r.lrc20:7s} {r.fark:+.2f} "
                 f"(tur {r.son_tur} yes {r.son_yes}) mavi {'+' if r.mavi_egim > 0 else '-'}{'H' if r.mavi_hizli else ''} kirmizi {'+' if r.kirmizi_egim > 0 else '-'} kanalAlt {'+' if r.kanal_alt_egim > 0 else '-'} | "
                 f"TSI ay {r.tsi_ay} h {r.tsi_h} g {r.tsi_g} | AY SAR {r.ay_sar_ust} {yz(r.ay_sar_mes)} | H SAR {r.h_sar_ust} {yz(r.h_sar_mes)} | G SAR ust {r.g_sar_ust}/6 ilk {r.g_sar_ust_fiyat:.5g} ({yz(r.g_sar_ust_mes)}) alt {r.g_sar_alt_fiyat:.5g} ({yz(r.g_sar_alt_mes)}) | H LRC100 {r.h_lrc100} | dibe {yz(r.dibe)} | {r.kaynak}")
    open('ay_takip.txt', 'w').write('\n'.join(S) + '\n')
    print('\n'.join(S))


if __name__ == '__main__':
    main()
