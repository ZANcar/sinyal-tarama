# -*- coding: utf-8 -*-
# GUNLUK SINYAL TARAYICI (sadece okur, emir GONDERMEZ, hesaba baglanmaz)
# Senin elle her gun yaptigin taramayi otomatik yapar: 4S / 1G / 1H'de YENI olusan
#   - LRC kesisme (YESIL = crossunder, TURUNCU = crossover; LRC 300, haftalikta 75 ve 100 (30.11.2026: 150 -> 75, kullanici onayi))
#   - SAR birlesme (AK SAR kodundaki: Parabolic = Moderate = Fast)
# Parametreler AK SAR'dan AYNEN: Parabolic 0.02/0.02/0.2, Moderate 0.01/0.02/0.2, Fast 0.01/0.03/0.2, LRC 300.
# Her sinyalin yanina Uludag'in baktigi kosullar BILGI olarak yazilir (onceki dusus, bant yonu, coklu kesisme,
# BTC/ETH eslik, hacim). Bunlar SIRALAMA/TAHMIN degildir: tarama verilerimiz bu kosullarin ileriyi ongordugunu kanitlamadi.
# Telegram: Kaggle > Add-ons > Secrets icine TG_TOKEN ve TG_CHAT eklersen mesaj gonderir. Yoksa sadece ekrana yazar (kuru calisma).
import os, time, datetime
import numpy as np
import pandas as pd
import requests
from concurrent.futures import ThreadPoolExecutor

try:
    from numba import njit
except Exception:
    def njit(*a, **k):
        if a and callable(a[0]):
            return a[0]
        return lambda f: f

# ===================== AYARLAR =====================
WINDOW_HOURS = 4             # son kac saatte kapanan mumlardaki sinyaller (4 saatte bir calisir: 4)
TFS = ['4h', '1d', '1w']
BARS = {'4h': 1500, '1d': 1000, '1w': 400}
LENS = {'4h': [300], '1d': [300], '1w': [75, 100]}   # 30.11.2026 kullanici onayi: E kurali testi LONG LRC75 +50.1 (+%9.1), LRC100 +37.1 (+%9.8), LRC150 +9.4 (+%3.6, taban +%3.4)
PRIOR_W = {'4h': 1000, '1d': 730, '1w': 208}
TF_MS = {'4h': 4 * 3600 * 1000, '1d': 86400 * 1000, '1w': 7 * 86400 * 1000}
TF_NAME = {'4h': '4 SAAT', '1d': 'GUNLUK', '1w': 'HAFTALIK'}
SLOPE_K, MULTI_LOOK, CO_BARS, QUIET = 5, 150, 10, 20
# LRC kesisme sinifi (renk onemsiz): LONG / SHORT = kesisme aninda kosullar saglaniyor (asagida). TAKIP = kosullar yok;
# kesisme bu kadar mum icindeyse izlenir, kosullar SONRADAN ILK KEZ saglandigi pencerede 'TAKIP->LONG/SHORT' olarak bildirilir (bir kez).
TAKIP_BARS = {'4h': 30, '1d': 10, '1w': 4}
STATE = 'son_calisma.txt'   # son basarili taramanin zamani (ms); sonraki calisma o andan beri kapanan TUM mumlara bakar
MAX_WINDOW_H = 30          # cok uzun kesintide en fazla bu kadar saat geriye bakilir
DAILY = False              # UTC gununun ilk calismasi: 'calisiyorum' mesaji + gecmis olcum
NOW_CUT = None             # bu zamandan sonra kapanan mumlar bu calismada gorulmez (bir sonrakine kalir)
DEBUG_OUT = []
DEBUG_SYMS = []   # teshis: bu coinlerin son kesisme zaman cizelgesi yazdirilir (sinyalleri etkilemez)
UYGUN_YON_K = 2   # LONG/SHORT icin: iki bant da son K mumda ayni yonde mi
# LONG = bantlar son K mumda yukari + mavi>kirmizi + kapanis bantlarin ustunde | SHORT = bantlar asagi + mavi<kirmizi + kapanis bantlarin altinda (kesisme rengi onemsiz)
HOR = {'4h': [6, 18, 42], '1d': [1, 3, 7]}      # olcum ufuklari (mum): 4S -> 1/3/7 gun, 1G -> 1/3/7 gun
HOR_LAB = {'4h': ['1g', '3g', '7g'], '1d': ['1g', '3g', '7g']}
HOSTS = ['https://data-api.binance.vision', 'https://api.binance.com', 'https://api1.binance.com', 'https://api2.binance.com']
THREADS = 6
MODE = 'GUNCEL'     # 'GUNCEL' = Binance'in o anki islem goren USDT coinleri (spot + varsa vadeli), 'ESKI_LISTE' = eski 590 coinlik liste
USE_FUTURES = False  # False = sadece spot XXXUSDT coinleri taranir (vadeli .P sozlesmeler taranmaz, fapi'ye hic baglanilmaz)
FAPI_HOSTS = ['https://fapi.binance.com', 'https://fapi1.binance.com', 'https://fapi2.binance.com', 'https://fapi3.binance.com']
FAPI = FAPI_HOSTS[0]
STABLE = {'USDC', 'FDUSD', 'TUSD', 'USDP', 'DAI', 'EUR', 'AEUR', 'USDE', 'BUSD', 'PAXG', 'XUSD', 'USD1', 'RLUSD', 'EURI', 'USDT'}
EXCLUDE_NONCRYPTO = True    # hisse/ETF tokenlari ve endeksler taranmaz (cikarilanlar ciktida listelenir)
EXTRA_EXCL = {'BTCDOM', 'BFUSD', 'WBETH', 'BNSOL', 'USDS', 'WBTC', 'XAUT'}   # WBETH/BNSOL: stake edilmis ETH/SOL turevleri; USDS: stablecoin; WBTC: paketlenmis BTC; XAUT: altin tokeni (kullanici onayi 23.11.2026)
KEEP = {'SHIB', 'DGB', 'ALL', 'PREDICT', 'QNTB', 'PENGB', 'STXB', 'WENB'}          # B ile bitse de gercek kripto olanlar (zorla taranir)
UNIVERSE = [
    '0GUSDT', '1000000MOGUSDT', '1000BONKUSDT', '1000CATUSDT', '1000CHEEMSUSDT', '1000FLOKIUSDT',
    '1000LUNCUSDT', '1000PEPEUSDT', '1000RATSUSDT', '1000SATSUSDT', '1000SHIBUSDT', '1000XECUSDT',
    '1INCHUSDT', '1MBABYDOGEUSDT', '2ZUSDT', '4USDT', 'AAVEUSDT', 'ACEUSDT', 'ACHUSDT', 'ACTUSDT', 'ACUUSDT',
    'ADAUSDT', 'AEROUSDT', 'AEVOUSDT', 'AGLDUSDT', 'AGPUUSDT', 'AGTUSDT', 'AIAUSDT', 'AIGENSYNUSDT',
    'AINUSDT', 'AIOTUSDT', 'AIOUSDT', 'AIXBTUSDT', 'AKEUSDT', 'AKTUSDT', 'ALCHUSDT', 'ALGOUSDT', 'ALICEUSDT',
    'ALLOUSDT', 'ALLUSDT', 'ALPINEUSDT', 'ALTUSDT', 'ANIMEUSDT', 'ANKRUSDT', 'APEUSDT', 'API3USDT', 'APRUSDT',
    'APTUSDT', 'ARBUSDT', 'ARCUSDT', 'ARIAUSDT', 'ARKMUSDT', 'ARKUSDT', 'ARPAUSDT', 'ARUSDT', 'ARXUSDT',
    'ASRUSDT', 'ASTERUSDT', 'ASTRUSDT', 'ATHUSDT', 'ATOMUSDT', 'ATUSDT', 'AUCTIONUSDT', 'AUSDT', 'AVAAIUSDT',
    'AVAUSDT', 'AVAXUSDT', 'AVNTUSDT', 'AWEUSDT', 'AXLUSDT', 'AXSUSDT', 'AXTIUSDT', 'AZTECUSDT', 'B2USDT',
    'BABYUSDT', 'BANANAS31USDT', 'BANANAUSDT', 'BANDUSDT', 'BANKUSDT', 'BANUSDT', 'BARDUSDT', 'BASEDUSDT',
    'BASUSDT', 'BATUSDT', 'BBUSDT', 'BBXUSDT', 'BCHUSDT', 'BEAMXUSDT', 'BEATUSDT', 'BELUSDT', 'BERAUSDT',
    'BEUSDT', 'BICOUSDT', 'BIGTIMEUSDT', 'BILLUSDT', 'BIOUSDT', 'BIRBUSDT', 'BITOUSDT', 'BLESSUSDT',
    'BLUAIUSDT', 'BLURUSDT', 'BMTUSDT', 'BNBUSDT', 'BNCUSDT', 'BNTUSDT', 'BOMEUSDT', 'BOTUSDT', 'BRETTUSDT',
    'BREVUSDT', 'BROCCOLI714USDT', 'BROCCOLIF3BUSDT', 'BRUSDT', 'BSBUSDT', 'BSPUSDT', 'BSVUSDT', 'BTCUSDT',
    'BTRUSDT', 'BTWUSDT', 'BULLAUSDT', 'BUSDT', 'BXUSDT', 'BZUSDT', 'C98USDT', 'CAKEUSDT', 'CAPUSDT',
    'CARVUSDT', 'CATIUSDT', 'CATUSDT', 'CBRSUSDT', 'CCUSDT', 'CELOUSDT', 'CELRUSDT', 'CETUSUSDT', 'CFGUSDT',
    'CFXUSDT', 'CGPTUSDT', 'CHILLGUYUSDT', 'CHIPUSDT', 'CHRUSDT', 'CHZUSDT', 'CKBUSDT', 'CLANKERUSDT',
    'CLOUSDT', 'COAIUSDT', 'COLLECTUSDT', 'COMPUSDT', 'COOKIEUSDT', 'COTIUSDT', 'COWUSDT', 'CRDOUSDT',
    'CROSSUSDT', 'CRVUSDT', 'CTKUSDT', 'CTRUSDT', 'CTSIUSDT', 'CTUSDT', 'CUSDT', 'CVCUSDT', 'CVXUSDT',
    'CXMTUSDT', 'CYBERUSDT', 'CYPHUSDT', 'CYSUSDT', 'DASHUSDT', 'DATAIPUSDT', 'DEEPUSDT', 'DEXEUSDT',
    'DIAUSDT', 'DISUSDT', 'DODOXUSDT', 'DOGEUSDT', 'DOGSUSDT', 'DOLOUSDT', 'DOODUSDT', 'DOSUSDT', 'DOTUSDT',
    'DRAMUSDT', 'DRIFTUSDT', 'DUSKUSDT', 'DYDXUSDT', 'DYMUSDT', 'EDENUSDT', 'EDGEUSDT', 'EDUUSDT', 'EGLDUSDT',
    'EIDOUSDT', 'EIGENUSDT', 'ELSAUSDT', 'ENAUSDT', 'ENJUSDT', 'ENSOUSDT', 'ENSUSDT', 'EQTUSDT', 'ERAUSDT',
    'ESPORTSUSDT', 'ESPUSDT', 'ETCUSDT', 'ETHFIUSDT', 'ETHUSDT', 'ETHWUSDT', 'EULUSDT', 'EVAAUSDT',
    'FARTCOINUSDT', 'FETUSDT', 'FFUSDT', 'FHEUSDT', 'FIDAUSDT', 'FIGHTUSDT', 'FILUSDT', 'FLEXUSDT',
    'FLOCKUSDT', 'FLOWUSDT', 'FLUIDUSDT', 'FLUXUSDT', 'FOGOUSDT', 'FOLKSUSDT', 'FORMUSDT', 'FRAXUSDT',
    'FUSDT', 'GALAUSDT', 'GASUSDT', 'GENIUSUSDT', 'GIGADEVUSDT', 'GIGGLEUSDT', 'GLMUSDT', 'GMEUSDT',
    'GMTUSDT', 'GMXUSDT', 'GOATUSDT', 'GPSUSDT', 'GRAMUSDT', 'GRASSUSDT', 'GRIFFAINUSDT', 'GRTUSDT',
    'GRVTUSDT', 'GTCUSDT', 'GUAUSDT', 'GUNUSDT', 'GUSDT', 'GWEIUSDT', 'HAEDALUSDT', 'HANAUSDT', 'HANMIUSDT',
    'HBARUSDT', 'HDUSDT', 'HEIUSDT', 'HEMIUSDT', 'HIVEUSDT', 'HMSTRUSDT', 'HOLOUSDT', 'HOMEUSDT', 'HOTUSDT',
    'HUMAUSDT', 'HUSDT', 'HYPERUSDT', 'HYPEUSDT', 'ICNTUSDT', 'ICPUSDT', 'IDOLUSDT', 'IDUSDT', 'ILVUSDT',
    'IMXUSDT', 'INITUSDT', 'INJUSDT', 'INTWUSDT', 'INUSDT', 'INXUSDT', 'IOSTUSDT', 'IOTAUSDT', 'IOTXUSDT',
    'IOUSDT', 'IRYSUSDT', 'JASMYUSDT', 'JCTUSDT', 'JELLYJELLYUSDT', 'JOEUSDT', 'JSTUSDT', 'JTOUSDT',
    'JUPUSDT', 'KAIAUSDT', 'KAITOUSDT', 'KASUSDT', 'KATUSDT', 'KAVAUSDT', 'KERNELUSDT', 'KGENUSDT',
    'KITEUSDT', 'KMNOUSDT', 'KNCUSDT', 'KOMAUSDT', 'KOUSDT', 'KSMUSDT', 'KSTRUSDT', 'LABUSDT', 'LAUSDT',
    'LAYERUSDT', 'LDOUSDT', 'LIGHTUSDT', 'LINEAUSDT', 'LINKUSDT', 'LISTAUSDT', 'LITEUSDT', 'LITUSDT',
    'LPTUSDT', 'LQTYUSDT', 'LSKUSDT', 'LTCUSDT', 'LUMIAUSDT', 'LUNA2USDT', 'LYNUSDT', 'LYTEUSDT', 'MAGICUSDT',
    'MAGMAUSDT', 'MANAUSDT', 'MANTAUSDT', 'MANTRAUSDT', 'MARSCOINUSDT', 'MASKUSDT', 'MAVIAUSDT', 'MAVUSDT',
    'MDTUSDT', 'MEGAUSDT', 'MELANIAUSDT', 'MEMEUSDT', 'MERLUSDT', 'METAUSDT', 'METISUSDT', 'METUSDT',
    'MEUSDT', 'MEWUSDT', 'MINAUSDT', 'MIRAUSDT', 'MMTUSDT', 'MOCAUSDT', 'MONUSDT', 'MOODENGUSDT',
    'MOONSHOTUSDT', 'MORPHOUSDT', 'MOVEUSDT', 'MOVRUSDT', 'MPUSDT', 'MTLUSDT', 'MUBARAKUSDT', 'MUSDT',
    'MUUSDT', 'MVLLUSDT', 'MYXUSDT', 'NAORISUSDT', 'NEARUSDT', 'NEIROUSDT', 'NEOUSDT', 'NETUSDT', 'NEWTUSDT',
    'NIGHTUSDT', 'NILUSDT', 'NMRUSDT', 'NOMUSDT', 'NOTUSDT', 'NOWUSDT', 'NXPCUSDT', 'OGNUSDT', 'OGUSDT',
    'ONDOUSDT', 'ONEUSDT', 'ONGUSDT', 'ONTUSDT', 'ONUSDT', 'OPENUSDT', 'OPGUSDT', 'OPNUSDT', 'OPUSDT',
    'ORCAUSDT', 'ORDERUSDT', 'ORDIUSDT', 'OURAUSDT', 'OUSDT', 'PARTIUSDT', 'PATHUSDT', 'PAXGUSDT', 'PAYPUSDT',
    'PENDLEUSDT', 'PENGUSDT', 'PENGUUSDT', 'PEOPLEUSDT', 'PHAROSUSDT', 'PHAUSDT', 'PIEVERSEUSDT',
    'PIPPINUSDT', 'PIXELUSDT', 'PLAYUSDT', 'PLUMEUSDT', 'PNUTUSDT', 'POLUSDT', 'POLYXUSDT', 'PONSUSDT',
    'POPCATUSDT', 'POPMARTUSDT', 'PORTALUSDT', 'POWERUSDT', 'POWRUSDT', 'PREDICTUSDT', 'PRLUSDT', 'PROMUSDT',
    'PROVEUSDT', 'PUMPUSDT', 'PUNDIXUSDT', 'PYTHUSDT', 'QNTUSDT', 'QNTXUSDT', 'QTUMUSDT', 'QUSDT', 'RAMUSDT',
    'RAREUSDT', 'RAVEUSDT', 'RAYSOLUSDT', 'RECALLUSDT', 'REDUSDT', 'RENDERUSDT', 'RESOLVUSDT', 'REUSDT',
    'REZUSDT', 'RIFUSDT', 'RIVERUSDT', 'RLCUSDT', 'ROBOUSDT', 'RONINUSDT', 'ROSEUSDT', 'RPLUSDT', 'RSRUSDT',
    'RUMUSDT', 'RUNEUSDT', 'RVNUSDT', 'SAFEUSDT', 'SAGAUSDT', 'SAHARAUSDT', 'SANDUSDT', 'SANTOSUSDT',
    'SAPIENUSDT', 'SCRUSDT', 'SECZUSDT', 'SEIUSDT', 'SENTUSDT', 'SFPUSDT', 'SHAZUSDT', 'SHELLUSDT',
    'SIGNUSDT', 'SIRENUSDT', 'SKDDUSDT', 'SKHYUSDT', 'SKLUSDT', 'SKRUSDT', 'SKUUUSDT', 'SKYAIUSDT', 'SKYUSDT',
    'SLPUSDT', 'SLXUSDT', 'SMRUSDT', 'SNXUSDT', 'SNXXUSDT', 'SOLUSDT', 'SOLVUSDT', 'SOMIUSDT', 'SONICUSDT',
    'SOONUSDT', 'SOPHUSDT', 'SPACEUSDT', 'SPELLUSDT', 'SPKUSDT', 'SPORTFUNUSDT', 'SPXUSDT', 'SQDUSDT',
    'SSVUSDT', 'STABLEUSDT', 'STARUSDT', 'STBLUSDT', 'STEEMUSDT', 'STMUSDT', 'STOUSDT', 'STRKUSDT', 'STXUSDT',
    'STXXUSDT', 'SUIUSDT', 'SUNUSDT', 'SUPERUSDT', 'SUSDT', 'SUSHIUSDT', 'SWARMSUSDT', 'SXTUSDT', 'SYNUSDT',
    'SYRUPUSDT', 'TACUSDT', 'TAGUSDT', 'TAIKOUSDT', 'TAKEUSDT', 'TAOUSDT', 'TAUSDT', 'TBTUSDT', 'TEAMUSDT',
    'TEMUSDT', 'TENCENTUSDT', 'TERUSDT', 'THETAUSDT', 'THEUSDT', 'TIAUSDT', 'TLMUSDT', 'TMFUSDT', 'TNSRUSDT',
    'TOSHIUSDT', 'TOWNSUSDT', 'TRADOORUSDT', 'TRBUSDT', 'TREEUSDT', 'TRIAUSDT', 'TRUMPUSDT', 'TRUSTUSDT',
    'TRUTHUSDT', 'TRXUSDT', 'TSTUSDT', 'TURBOUSDT', 'TURTLEUSDT', 'TUSDT', 'TUTUSDT', 'TWSTUSDT', 'TWTUSDT',
    'TZAUSDT', 'UAIUSDT', 'UBUSDT', 'UMAUSDT', 'UNITREEUSDT', 'UNIUSDT', 'USDEXUSDT', 'USELESSUSDT',
    'USTCUSDT', 'USUALUSDT', 'USUSDT', 'VANAUSDT', 'VELVETUSDT', 'VETUSDT', 'VIRTUALUSDT', 'VRTUSDT',
    'VSTUSDT', 'VTHOUSDT', 'VUSDT', 'VVVUSDT', 'WALUSDT', 'WAXPUSDT', 'WCTUSDT', 'WENUSDT', 'WETUSDT',
    'WIFUSDT', 'WLDUSDT', 'WLFIUSDT', 'WOOUSDT', 'WUSDT', 'XAIUSDT', 'XANUSDT', 'XAUTUSDT', 'XBIUSDT',
    'XLMUSDT', 'XMRUSDT', 'XNYUSDT', 'XPDUSDT', 'XPINUSDT', 'XPLUSDT', 'XRPUSDT', 'XTZUSDT', 'XVGUSDT',
    'XVSUSDT', 'YBUSDT', 'YFIUSDT', 'YGGUSDT', 'ZAMAUSDT', 'ZBTUSDT', 'ZCSHUSDT', 'ZECUSDT', 'ZENUSDT',
    'ZEREBROUSDT', 'ZESTUSDT', 'ZETAUSDT', 'ZHIPUUSDT', 'ZHONGJIUSDT', 'ZILUSDT', 'ZKCUSDT', 'ZKPUSDT',
    'ZKUSDT', 'ZMUSDT', 'ZORAUSDT', 'ZROUSDT', 'ZRXUSDT', 'ZSUSDT'
]
# ===================================================


@njit(cache=False)
def pine_sar(high, low, close, start, inc, mx):
    n = len(high)
    res = np.full(n, np.nan)
    result = np.nan
    maxmin = np.nan
    acc = np.nan
    below = False
    for i in range(1, n):
        first = False
        if i == 1:
            if close[1] > close[0]:
                below = True
                maxmin = high[1]
                result = low[0]
            else:
                below = False
                maxmin = low[1]
                result = high[0]
            first = True
            acc = start
        result = result + acc * (maxmin - result)
        if below:
            if result > low[i]:
                first = True
                below = False
                result = max(high[i], maxmin)
                maxmin = low[i]
                acc = start
        else:
            if result < high[i]:
                first = True
                below = True
                result = min(low[i], maxmin)
                maxmin = high[i]
                acc = start
        if not first:
            if below:
                if high[i] > maxmin:
                    maxmin = high[i]
                    acc = min(acc + inc, mx)
            else:
                if low[i] < maxmin:
                    maxmin = low[i]
                    acc = min(acc + inc, mx)
        if below:
            result = min(result, low[i - 1])
            if i > 1:
                result = min(result, low[i - 2])
        else:
            result = max(result, high[i - 1])
            if i > 1:
                result = max(result, high[i - 2])
        res[i] = result
    return res


def linreg_end(y, n):
    y = np.asarray(y, float)
    out = np.full(len(y), np.nan)
    if len(y) < n:
        return out
    x = np.arange(n, dtype=float)
    xm = x.mean()
    sxx = ((x - xm) ** 2).sum()
    sy = np.convolve(y, np.ones(n), 'valid')
    sxy = np.correlate(y, x, 'valid')
    ym = sy / n
    slope = (sxy - n * xm * ym) / sxx
    out[n - 1:] = ym + slope * (n - 1 - xm)
    return out


def lrc(high, low, n):
    hi, lo = linreg_end(high, n), linreg_end(low, n)
    d = hi - lo
    with np.errstate(invalid='ignore'):
        up = np.where((d[1:] > 0) & (d[:-1] <= 0))[0] + 1      # crossover  = TURUNCU
        dn = np.where((d[1:] < 0) & (d[:-1] >= 0))[0] + 1      # crossunder = YESIL
    return hi, lo, up, dn


# ---------------------- VERI ----------------------
def pick_host():
    for h in HOSTS:
        try:
            if requests.get(h + '/api/v3/ping', timeout=10).status_code == 200:
                return h
        except Exception as e:
            print('host', h, 'hata', type(e).__name__)
    return None


def get_json(host, path, params=None, tries=5):
    for k in range(tries):
        try:
            r = requests.get(host + path, params=params, timeout=20)
            if r.status_code == 200:
                return r.json()
            time.sleep(5 * (k + 1) if r.status_code in (418, 429) else 1)
        except Exception:
            time.sleep(1 + k)
    return None


def fapi_ok():
    """Vadeli adrese ulasmayi birkac kez ve alternatif adreslerle dener; ulasilani FAPI yapar. Teshis icin durum kodlarini yazar."""
    global FAPI
    log = {}
    for deneme in range(3):
        for h in FAPI_HOSTS:
            try:
                sc = requests.get(h + '/fapi/v1/ping', timeout=10).status_code
                log[h.split('//')[1]] = sc
                if sc == 200:
                    FAPI = h
                    return True
            except Exception as e:
                log[h.split('//')[1]] = type(e).__name__
        time.sleep(3)
    print('[fapi teshis] ' + str(log))
    return False


def klines(host, sym, tf, bars, fut=False):
    path = '/fapi/v1/klines' if fut else '/api/v3/klines'
    chunks, end = [], None
    now_ms = NOW_CUT or int(time.time() * 1000)
    while bars > 0:
        p = {'symbol': sym, 'interval': tf, 'limit': min(1000, bars)}
        if end:
            p['endTime'] = end
        k = get_json(host, path, p)
        if not k:
            break
        chunks.append(k)
        bars -= len(k)
        end = k[0][0] - 1
        if len(k) < p['limit']:
            break
    if not chunks:
        return None
    rows = [r for ch in reversed(chunks) for r in ch]
    df = pd.DataFrame(rows).iloc[:, :8]
    df.columns = ['time', 'open', 'high', 'low', 'close', 'vol', 'close_time', 'qv']
    df = df[df['close_time'] < now_ms]            # sadece KAPANMIS mumlar
    for c in ['open', 'high', 'low', 'close', 'qv']:
        df[c] = df[c].astype(float)
    return df.reset_index(drop=True)


# ---------------------- UYUM (ZNCR filtreleri; sadece BILGI etiketi) ----------------------
# LONG sinyallerinde: TSI (ayni zaman dilimi) yesil + TSI (bir ust zaman dilimi, son kapanmis mum) yesil
# + kapanis SAR ortalamasinin (Linear, PSAR, Lucid) ustunde -> "HEPSI UYUMLU".
# Gecmis analizde (Ara 2024 - Kas 2026) bu durum 4S ve G LONG'da %10 hareket olasiligini tabanin ustune cikardi;
# kanit degil, ipucu. Sinyal secimini/siralamasini DEGISTIRMEZ.
UST_TF = {'4h': '1d', '1d': '1w'}


def lucid_sar(h, l, ini=0.02, inc=0.02, mx=0.2):
    n = len(h)
    sar = np.full(n, np.nan)
    up_p = ep_p = sar_p = af_p = nt_p = None
    for i in range(n):
        up, nt, ep, s, af = True, False, h[i], l[i], ini
        if up_p is not None:
            ep = max(h[i], ep_p) if up_p else min(l[i], ep_p)
            if nt_p:
                af = ini
            else:
                af = min(mx, af_p + inc) if ep != ep_p else af_p
            s = sar_p + af * (ep - sar_p)
            if up_p:
                s = min(s, l[i - 1])
                if i >= 2:
                    s = min(s, l[i - 2])
                if s > l[i]:
                    up, nt, s, ep = False, True, max(h[i], ep_p), min(l[i], l[i - 1])
                else:
                    up, nt = True, False
            else:
                s = max(s, h[i - 1])
                if i >= 2:
                    s = max(s, h[i - 2])
                if s < h[i]:
                    up, nt, s, ep = True, True, min(l[i], ep_p), max(h[i], h[i - 1])
                else:
                    up, nt = False, False
        sar[i] = s
        up_p, ep_p, sar_p, af_p, nt_p = up, ep, s, af, nt
    return sar


def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def tsi_up(c):
    """TSI 9/3 + LinReg 10; renk = regresyon bu mum > onceki mum (ZNCR / Uludag paneli ile ayni)"""
    pc = np.diff(c, prepend=np.nan)
    pc[0] = 0.0
    num = _ema(_ema(pc, 9), 3)
    den = _ema(_ema(np.abs(pc), 9), 3)
    with np.errstate(invalid='ignore', divide='ignore'):
        tsi = np.where(den > 0, num / den, 0.0)
    lr = linreg_end(tsi, 10)
    up = np.zeros(len(c), bool)
    up[1:] = lr[1:] > lr[:-1]
    ok = np.zeros(len(c), bool)
    ok[1:] = ~np.isnan(lr[1:]) & ~np.isnan(lr[:-1])
    return up, ok


def uyum_etiketi(dfs, tf, idx):
    try:
        df = dfs[tf]
        h, l, c, ct = df['high'].values, df['low'].values, df['close'].values, df['close_time'].values
        ort = (pine_sar(h, l, c, 0.02, 0.01, 0.1) + pine_sar(h, l, c, 0.02, 0.02, 0.2) + lucid_sar(h, l)) / 3
        tu, tok = tsi_up(c)
        a = bool(tok[idx] and tu[idx])
        u = dfs.get(UST_TF.get(tf))
        b = None
        if u is not None and len(u) > 30:
            uu, uok = tsi_up(u['close'].values)
            p = np.searchsorted(u['close_time'].values, ct[idx], side='right') - 1
            b = bool(p >= 0 and uok[p] and uu[p])
        s = bool(c[idx] > ort[idx])
        if b is None:
            return ''
        eksik = [ad for ok, ad in ((a, 'TSI'), (b, 'ust TSI'), (s, 'SAR ort')) if not ok]
        return 'HEPSI UYUMLU' if not eksik else f'uyum {3 - len(eksik)}/3 (eksik: {", ".join(eksik)})'
    except Exception as e:
        print('uyum hata', tf, e)
        return ''


# ---------------------- SINYALLER ----------------------
def sinif(hi, lo, c, i):
    """Rengi hesaba katmaz; sadece bantlarin yonu/sirasi ve fiyatin konumu.
    LONG : iki bant son K mumda yukari + mavi(high) > kirmizi(low) + kapanis iki bandin da ustunde
    SHORT: iki bant son K mumda asagi  + mavi(high) < kirmizi(low) + kapanis iki bandin da altinda"""
    k = UYGUN_YON_K
    if i < k:
        return None
    if hi[i] > hi[i - k] and lo[i] > lo[i - k] and hi[i] > lo[i] and c[i] > max(hi[i], lo[i]):
        return 'LONG'
    if hi[i] < hi[i - k] and lo[i] < lo[i - k] and hi[i] < lo[i] and c[i] < min(hi[i], lo[i]):
        return 'SHORT'
    return None


def fiyat_konum(hi, lo, c, i):
    return 'fiyat bantlarin ustunde' if c[i] > max(hi[i], lo[i]) else ('fiyat bantlarin altinda' if c[i] < min(hi[i], lo[i]) else 'fiyat bantlarin arasinda')


BTC_UY = {}  # BTC 4S: kapanis zamani -> uyumlu mu (TSI yesil + kapanis SAR ort ustu); 4S LONG etiketinde bilgi
BT = []      # olcum: (tf, yon, ufuk, getiri) -> gecmiste kosullar saglandiktan sonra N mum sonraki getiri
BASE = {}    # taban: ayni coin/zaman diliminde herhangi bir mumdan sonraki getiri (karsilastirma icin)


def scan_coin(sym, dfs, co_times, now_ms):
    out = []
    for tf, df in dfs.items():
        if df is None or len(df) < 120:
            continue
        h, l, c, ct, qv = df['high'].values, df['low'].values, df['close'].values, df['close_time'].values, df['qv'].values
        n = len(c)
        fresh = lambda i: now_ms - ct[i] <= WINDOW_HOURS * 3600 * 1000
        med = lambda i: np.median(qv[max(0, i - 20):i]) if i > 0 else np.nan
        def base(i, tip, ad, extra):
            ph = h[max(0, i - PRIOR_W[tf]):i].max() if i > 0 else h[i]
            vr = qv[i] / med(i) if med(i) > 0 else np.nan
            r = dict(sym=sym, tf=tf, tip=tip, ad=ad, bars_ago=n - 1 - i, kapanis=c[i], simdi=c[-1],
                     degisim=(c[-1] / c[i] - 1) * 100, onceki_dusus=(1 - c[i] / ph) * 100, hacim_x=vr)
            r.update(extra)
            return r
        # SAR birlesme (KOD3)
        if n > 200:
            par, mod, fast = pine_sar(h, l, c, 0.02, 0.02, 0.2), pine_sar(h, l, c, 0.01, 0.02, 0.2), pine_sar(h, l, c, 0.01, 0.03, 0.2)
            tol = 1e-12 * np.abs(c)
            with np.errstate(invalid='ignore'):
                cond = np.isclose(par, mod, rtol=0, atol=tol) & np.isclose(par, fast, rtol=0, atol=tol)
            cond = np.nan_to_num(cond.astype(float)).astype(bool)
            for i in range(max(30, n - 80), n):
                if cond[i] and not cond[max(0, i - QUIET):i].any() and fresh(i):
                    out.append(base(i, 'SAR BIRLESME', '', dict(yon='', durum='', kosul_ago='', kosul_deg='')))
        # LRC kesisme (renk onemsiz; kosullar bantlarin yonu/sirasi/fiyat konumu)
        for ln in LENS[tf]:
            if n < ln + 60:
                continue
            hi, lo, up, dn = lrc(h, l, ln)
            allc = np.sort(np.concatenate([up, dn]))
            if tf in HOR:
                for hh in HOR[tf]:
                    if n > ln + 40 + hh:
                        BASE.setdefault((tf, hh), []).append((c[ln + 40 + hh:] / c[ln + 40:-hh] - 1)[::6])
            for idx, i in enumerate(allc):
                if i < ln + SLOPE_K:
                    continue
                nxt_cross = int(allc[idx + 1]) if idx + 1 < len(allc) else n
                s0 = sinif(hi, lo, c, i)
                k_ev, y_ev = (i, s0) if s0 else (None, None)
                if not s0:
                    for k in range(i + 1, nxt_cross):
                        s = sinif(hi, lo, c, k)
                        if s:
                            k_ev, y_ev = k, s
                            break
                # olcum (gecmis): kosulun ilk saglandigi mumdan sonraki getiriler
                if k_ev is not None and (k_ev - i) <= TAKIP_BARS[tf] and tf in HOR:
                    for hh in HOR[tf]:
                        if k_ev + hh <= n - 1:
                            BT.append((tf, y_ev, hh, c[k_ev + hh] / c[k_ev] - 1))
                isfresh = fresh(i)
                if not (isfresh or (n - 1 - i) <= TAKIP_BARS[tf]):
                    continue
                j = None
                if s0:
                    durum = s0
                elif k_ev is not None and fresh(k_ev):
                    durum, j = 'TAKIP->' + y_ev, k_ev          # kosul ILK KEZ bu pencerede saglandi
                else:
                    durum = 'TAKIP'
                if not isfresh and not durum.startswith('TAKIP->'):
                    continue
                out.append(base(i, 'LRC', f'LRC{ln}',
                                dict(yon=durum.replace('TAKIP->', ''), durum=durum,
                                     kosul_ago=(n - 1 - j) if j is not None else '',
                                     kosul_deg=((c[-1] / c[j] - 1) * 100) if j is not None else '',
                                     kosul_fiyat=c[j] if j is not None else '',
                                     mavi_simdi='mavi ustte' if hi[n - 1] > lo[n - 1] else 'mavi altta')))
    for r in out:
        if r['tip'] == 'LRC' and r['yon'] == 'LONG' and r['tf'] in UST_TF and r['durum'] in ('LONG', 'TAKIP->LONG'):
            n_ = len(dfs[r['tf']])
            idx = n_ - 1 - (r['kosul_ago'] if r['durum'] == 'TAKIP->LONG' else r['bars_ago'])
            r['uyum'] = uyum_etiketi(dfs, r['tf'], idx)
            if r['tf'] == '4h' and BTC_UY and sym != 'BTCUSDT':
                b = BTC_UY.get(int(dfs['4h']['close_time'].values[idx]))
                if b is not None:
                    r['uyum'] = (r['uyum'] + ' | ' if r['uyum'] else '') + ('BTC uyumlu' if b else 'BTC uyumsuz')
    return out


# ---------------------- KAGIT TAKIP (gercek emir YOK) ----------------------
# Kural (kullanici onayi 16.11.2026; analiz dalinda analiz_cikis2.py, E5):
#   GIRIS: gunluk LRC300 LONG kosulu (kesismeden sonra en fazla TAKIP_BARS['1d'] gun) + o gun HEPSI UYUMLU
#          (G TSI yesil + H TSI yesil + kapanis G SAR ort ustu) -> gunluk kapanistan, KALDIRACSIZ.
#   +%30'a kadar STOP: giristeki G SAR ort (fiyat oraya inerse cik).
#   +%30 goruldukten sonra 4S'e gec: 4S TSI kirmizi VE 4S kapanis 4S SAR ort altinda -> CIKIS.
#   En fazla 120 gun.
# Durum dosyasi yok: her calismada gecmisten yeniden hesaplanir; sadece bu pencerede olan olaylar bildirilir.
KT_MAXG = 120
KT_HEDEF = 1.30


def _sar_ort(h, l, c):
    return (pine_sar(h, l, c, 0.02, 0.01, 0.1) + pine_sar(h, l, c, 0.02, 0.02, 0.2) + lucid_sar(h, l)) / 3


def kagit_takip(sym, dfs, now_ms):
    """donus: (olaylar, acik_islemler)"""
    D, W, F = dfs.get('1d'), dfs.get('1w'), dfs.get('4h')
    if D is None or W is None or F is None or len(D) < 400 or len(W) < 30 or len(F) < 200:
        return [], []
    h, l, c, o, ct = (D[x].values for x in ('high', 'low', 'close', 'open', 'close_time'))
    n = len(c)
    ort = _sar_ort(h, l, c)
    tu, tok = tsi_up(c)
    wu, wok = tsi_up(W['close'].values)
    wct = W['close_time'].values
    fh, fl, fc, fct = (F[x].values for x in ('high', 'low', 'close', 'close_time'))
    fort = _sar_ort(fh, fl, fc)
    ftu, ftok = tsi_up(fc)
    hi, lo, up, dn = lrc(h, l, 300)
    allc = np.sort(np.concatenate([up, dn]))
    yeni = lambda t: now_ms - t <= WINDOW_HOURS * 3600 * 1000
    olay, acik = [], []
    bas = n - 1 - (KT_MAXG + TAKIP_BARS['1d'] + 5)
    for idx, i in enumerate(allc):
        i = int(i)
        if i < 300 + SLOPE_K or i < bas:
            continue
        nxt = int(allc[idx + 1]) if idx + 1 < len(allc) else n
        k = next((kk for kk in range(i, min(nxt, i + TAKIP_BARS['1d'] + 1)) if sinif(hi, lo, c, kk) == 'LONG'), None)
        if k is None or n - 1 - k > KT_MAXG:
            continue
        p = np.searchsorted(wct, ct[k], side='right') - 1
        if not (tok[k] and tu[k] and p >= 0 and wok[p] and wu[p] and ort[k] == ort[k] and c[k] > ort[k]):
            continue
        g = c[k]
        stop0 = ort[k]
        base = dict(sym=sym, giris_t=ct[k], giris=g, stop=stop0)
        if yeni(ct[k]):
            olay.append(dict(base, tip='GIRIS'))
        gordu = False
        cikis = None
        q0 = np.searchsorted(fct, ct[k], side='right')          # girisden sonraki ilk 4S mum
        son_g = min(k + KT_MAXG, n - 1)
        # gunluk mumlar + son gunluk kapanistan sonraki 4S mumlari, 4S cozunurlukte
        for q in range(q0, len(fct)):
            if fct[q] > ct[son_g] and son_g < n - 1:
                cikis = ('SURE', c[son_g], ct[son_g])
                break
            if not gordu:
                if fl[q] <= stop0:
                    cikis = ('STOP', stop0, fct[q])
                    break
                if fh[q] >= g * KT_HEDEF:
                    gordu = True
                    if yeni(fct[q]):
                        olay.append(dict(base, tip='+%30', t=fct[q], fiyat=g * KT_HEDEF))
                    continue
            else:
                if ftok[q] and not ftu[q] and fort[q] == fort[q] and fc[q] < fort[q]:
                    cikis = ('4S CIKIS', fc[q], fct[q])
                    break
        if cikis:
            if yeni(cikis[2]):
                olay.append(dict(base, tip='CIKIS', neden=cikis[0], fiyat=cikis[1], t=cikis[2], getiri=(cikis[1] / g - 1) * 100))
        else:
            acik.append(dict(base, simdi=fc[-1], getiri=(fc[-1] / g - 1) * 100, asama='4S takipte' if gordu else 'stop bekliyor',
                             gun=(now_ms - ct[k]) / 86400000))
    return olay, acik


def kt_satirlari(olay, acik, gunluk):
    L = []
    gun = lambda t: datetime.datetime.utcfromtimestamp(t / 1000).strftime('%d.%m')
    if olay:
        L.append(f'\n##### KAGIT TAKIP: GUNLUK HEPSI UYUMLU ({len(olay)}) - gercek emir YOK, kaldiracsiz #####')
        for r in sorted(olay, key=lambda r: (['GIRIS', '+%30', 'CIKIS'].index(r['tip']), r['sym'])):
            if r['tip'] == 'GIRIS':
                L.append(f"GIRIS {r['sym']} @{fp(r['giris'])} | stop (SAR ort) {fp(r['stop'])} ({(r['stop'] / r['giris'] - 1) * 100:+.1f}%) | +%30 hedefi {fp(r['giris'] * KT_HEDEF)}, sonra 4S takip" + kanal_ek(r['sym']))
            elif r['tip'] == '+%30':
                L.append(f"+%30 GORULDU {r['sym']} (giris {gun(r['giris_t'])} @{fp(r['giris'])}) | artik 4S takip: 4S TSI kirmizi + 4S kapanis SAR ort alti = CIKIS")
            else:
                L.append(f"CIKIS {r['sym']} ({r['neden']}) @{fp(r['fiyat'])} | giris {gun(r['giris_t'])} @{fp(r['giris'])} | sonuc {r['getiri']:+.1f}%")
    if gunluk and acik:
        L.append(f'\n--- KAGIT TAKIP: ACIK ISLEMLER ({len(acik)}) ---')
        for r in sorted(acik, key=lambda r: r['giris_t']):
            L.append(f"{r['sym'][:-4]} {gun(r['giris_t'])} @{fp(r['giris'])} -> {fp(r['simdi'])} ({r['getiri']:+.1f}%), {r['asama']}" + (f", stop {fp(r['stop'])}" if r['asama'] == 'stop bekliyor' else ''))
    return L


# ---------------------- KAGIT TAKIP: DIP (4S, gercek emir YOK) ----------------------
# kullanici onayi 20.11.2026 (analiz dalinda analiz_dip.py / analiz_dip2.py):
#   DIP DONUS  : 4S TSI (LinReg) kirmizidan yesile dondu, TSI degeri < -0.5 ve son 4 mumdaki en dusuk TSI < -0.8,
#                kapanis 4S SAR ort ustunde, son 3 mumda turuncu kesisme yok   (testte n=58, PF 2.18)
#   DIP KESISME: LRC300 turuncu kesisme mumu + son 4 mumdaki en dusuk TSI < -0.8 (testte n=7, cok az)
#   Kagit islem: giris mum kapanisi, stop -%10, hedef +%20, en fazla 24 mum (4 gun). Durum dosyasi yok.
DIP_STOP, DIP_HEDEF, DIP_MUM = 0.90, 1.20, 24


def dip_takip(sym, dfs, now_ms):
    F = dfs.get('4h')
    if F is None or len(F) < 360:
        return []
    o, h, l, c, ct = (F[x].values for x in ('open', 'high', 'low', 'close', 'close_time'))
    n = len(c)
    pc = np.diff(c, prepend=np.nan); pc[0] = 0.0
    num, den = _ema(_ema(pc, 9), 3), _ema(_ema(np.abs(pc), 9), 3)
    with np.errstate(invalid='ignore', divide='ignore'):
        tv = np.where(den > 0, num / den, 0.0)
    up_, ok_ = tsi_up(c)
    yes = up_ & ok_
    ort = _sar_ort(h, l, c)
    hi, lo, up, dn = lrc(h, l, 300)
    kes = np.zeros(n, bool)
    kes[up.astype(int)] = True
    yeni = lambda t: now_ms - t <= WINDOW_HOURS * 3600 * 1000
    out = []
    for i in range(max(310, n - DIP_MUM - 8), n):
        tmin = tv[max(i - 3, 0):i + 1].min()
        if tmin >= -0.8:
            continue
        if kes[i]:
            tip = 'DIP KESISME'
        elif yes[i] and not yes[i - 1] and tv[i] < -0.5 and ort[i] == ort[i] and c[i] > ort[i] and not kes[max(i - 3, 0):i].any():
            tip = 'DIP DONUS'
        else:
            continue
        g = c[i]
        base = dict(sym=sym, tip=tip, giris_t=ct[i], giris=g, tsi=tmin)
        if yeni(ct[i]):
            out.append(dict(base, olay='GIRIS'))
        for j in range(i + 1, min(i + DIP_MUM, n - 1) + 1):
            if l[j] <= g * DIP_STOP:
                sonuc = ('STOP', g * DIP_STOP)
            elif h[j] >= g * DIP_HEDEF:
                sonuc = ('HEDEF', g * DIP_HEDEF)
            elif j == i + DIP_MUM:
                sonuc = ('SURE', c[j])
            else:
                continue
            if yeni(ct[j]):
                out.append(dict(base, olay='CIKIS', neden=sonuc[0], fiyat=sonuc[1], getiri=(sonuc[1] / g - 1) * 100))
            break
    return out


def dip_satirlari(ev):
    if not ev:
        return []
    gun = lambda t: datetime.datetime.utcfromtimestamp(t / 1000).strftime('%d.%m %H:%M')
    L = [f'\n##### KAGIT TAKIP: DIP (4S) ({len(ev)}) - gercek emir YOK, stop -%10 / hedef +%20 / 4 gun #####']
    for r in sorted(ev, key=lambda r: (r['olay'] != 'GIRIS', r['tip'], r['sym'])):
        if r['olay'] == 'GIRIS':
            L.append(f"{r['tip']} GIRIS {r['sym']} @{fp(r['giris'])} | TSI dip {r['tsi']:.2f} | stop {fp(r['giris'] * DIP_STOP)}, hedef {fp(r['giris'] * DIP_HEDEF)}" + kanal_ek(r['sym']))
        else:
            L.append(f"{r['tip']} CIKIS {r['sym']} ({r['neden']}) @{fp(r['fiyat'])} | giris {gun(r['giris_t'])} UTC @{fp(r['giris'])} | sonuc {r['getiri']:+.1f}%")
    return L


# ---------------------- KAGIT TAKIP: OLAY KURALLARI (G / H, gercek emir YOK, kaldiracsiz) ----------------------
# kullanici onayi 21.11.2026. Kaynak: olay veri tabani (analiz dali olay_db.py), Binance butun coinler 2017-2026,
# iki donemde (2023 oncesi / sonrasi) ayri ayri tutarli, ayni filtre rastgele mumlarda belirgin zayif.
#   GUNLUK OLAY : G LRC 20/50/100/300 turuncu kesisme mumu + hacim (son 5 mum ort / onceki 60 mum medyani) < 0.7
#                 + BTC gunlukte UYUMSUZ (BTC G TSI kirmizi veya kapanis SAR ort alti) + kapanis G SAR ort'un en fazla %5 altinda
#                 (testte: once +%30 %64, once -%30 %31). LRC20 2023 sonrasi negatifti; kullanici istegiyle (21.11.2026) dahil.
#   HAFTALIK OLAY: H LRC 10/20/50/100 turuncu kesisme mumu + H TSI son 3 mumda yesile donmus + coin en az 64 haftalik
#                 + son 20 haftada en yuksek/en dusuk kapanis <= 2 (testte: once +%50 %76, once -%50 %19)
#   Kagit islem: giris kesisme mumu kapanisi; G: stop -%30 / hedef +%30 / 90 gun, H: stop -%50 / hedef +%50 / 52 hafta.
#   Ayni mumda stop ve hedef ikisi de gorulurse STOP sayilir. Durum dosyasi yok, her calismada yeniden hesaplanir.
OK_KURAL = {
    '1d': dict(lens=(20, 50, 100, 300), stop=0.70, hedef=1.30, maxm=90, ad='GUNLUK OLAY', bir='gun'),
    '1w': dict(lens=(10, 20, 50, 100), stop=0.50, hedef=1.50, maxm=52, ad='HAFTALIK OLAY', bir='hafta'),
}
BTC_TF_UY = {}   # tf -> (kapanis zamanlari, BTC o zaman diliminde uyumlu mu)


def olay_takip(sym, dfs, now_ms):
    """donus: (olaylar, acik_islemler)"""
    olay, acik = [], []
    yeni = lambda t: now_ms - t <= WINDOW_HOURS * 3600 * 1000
    for tf, K in OK_KURAL.items():
        D = dfs.get(tf)
        if D is None or len(D) < 80:
            continue
        h, l, c, qv, ct = (D[x].values.astype(float) if x != 'close_time' else D[x].values for x in ('high', 'low', 'close', 'qv', 'close_time'))
        n = len(c)
        S = pd.Series
        hacim = (S(qv).rolling(5).mean() / S(qv).shift(5).rolling(60, min_periods=20).median()).values
        sik = (S(c).rolling(20).max() / S(c).rolling(20).min()).values
        tu, tok = tsi_up(c)
        yes = tu & tok
        don = yes & ~np.r_[False, yes[:-1]]
        don3 = S(don).rolling(3, min_periods=1).max().fillna(0).astype(bool).values
        ort = _sar_ort(h, l, c)
        bas = n - 1 - (K['maxm'] + 2)
        aday = {}
        for ln in K['lens']:
            if n < ln + 10:
                continue
            _, _, up, _ = lrc(h, l, ln)
            for i in up:
                i = int(i)
                if i >= ln + SLOPE_K and i >= bas:
                    aday.setdefault(i, []).append(ln)
        for i, lns in sorted(aday.items()):
            if tf == '1d':
                B = BTC_TF_UY.get('1d')
                if B is None:
                    continue
                p = np.searchsorted(B[0], ct[i], side='right') - 1
                b_uy = bool(B[1][p]) if p >= 0 else False
                ok = hacim[i] == hacim[i] and hacim[i] < 0.7 and not b_uy and ort[i] == ort[i] and c[i] / ort[i] - 1 > -0.05
            else:
                ok = bool(don3[i]) and i >= 64 and sik[i] == sik[i] and sik[i] <= 2
            if not ok:
                continue
            g = c[i]
            base = dict(sym=sym, tf=tf, lns=lns, giris_t=ct[i], giris=g)
            if yeni(ct[i]):
                olay.append(dict(base, olay='GIRIS'))
            sonuc = None
            for j in range(i + 1, min(i + K['maxm'], n - 1) + 1):
                if l[j] <= g * K['stop']:
                    sonuc = ('STOP', g * K['stop'], ct[j])
                elif h[j] >= g * K['hedef']:
                    sonuc = ('HEDEF', g * K['hedef'], ct[j])
                elif j == i + K['maxm']:
                    sonuc = ('SURE', c[j], ct[j])
                if sonuc:
                    break
            if sonuc:
                if yeni(sonuc[2]):
                    olay.append(dict(base, olay='CIKIS', neden=sonuc[0], fiyat=sonuc[1], getiri=(sonuc[1] / g - 1) * 100))
            else:
                acik.append(dict(base, simdi=c[-1], getiri=(c[-1] / g - 1) * 100, gecen=n - 1 - i))
    return olay, acik


def ok_satirlari(olay, acik, gunluk):
    L = []
    gun = lambda t: datetime.datetime.utcfromtimestamp(t / 1000).strftime('%d.%m.%y')
    lrcs = lambda r: '/'.join(str(x) for x in r['lns'])
    for tf, K in OK_KURAL.items():
        ev = [r for r in olay if r['tf'] == tf]
        if ev:
            L.append(f"\n##### KAGIT TAKIP: {K['ad']} ({len(ev)}) - gercek emir YOK, kaldiracsiz, stop -%{round((1 - K['stop']) * 100)} / hedef +%{round((K['hedef'] - 1) * 100)} / {K['maxm']} {K['bir']} #####")
            for r in sorted(ev, key=lambda r: (r['olay'] != 'GIRIS', r['sym'])):
                if r['olay'] == 'GIRIS':
                    L.append(f"GIRIS {r['sym']} (LRC{lrcs(r)}) @{fp(r['giris'])} | stop {fp(r['giris'] * K['stop'])}, hedef {fp(r['giris'] * K['hedef'])}" + kanal_ek(r['sym']))
                else:
                    L.append(f"CIKIS {r['sym']} ({r['neden']}) @{fp(r['fiyat'])} | giris {gun(r['giris_t'])} @{fp(r['giris'])} | sonuc {r['getiri']:+.1f}%")
        ac = [r for r in acik if r['tf'] == tf]
        if gunluk and ac:
            L.append(f"\n--- {K['ad']}: ACIK ISLEMLER ({len(ac)}) ---")
            for r in sorted(ac, key=lambda r: r['giris_t']):
                L.append(f"{r['sym'][:-4]} {gun(r['giris_t'])} @{fp(r['giris'])} -> {fp(r['simdi'])} ({r['getiri']:+.1f}%), {r['gecen']}/{K['maxm']} {K['bir']}")
    return L


# ---------------------- BOGA ONCESI KESISME (haftalik, SPOT icin bilgi, gercek emir YOK) ----------------------
# kullanici onayi 22.11.2026. Kaynak: analiz (2019-2020 toplanma -> 2021 boga): haftalik orta/uzun LRC turuncu kesismeler
# toplanma bolgesini isaretledi; kesismede almak ara dususu azaltti (H LRC100: -%40 gorme %21, rastgele %44), ama 100x coini SECMEDI.
#   YENI KESISME: haftalik LRC 50/75/100/150/200/250/300 turuncu kesisme mumu bu pencerede kapandi.
#   TSI DONUSU  : son 26 haftada bu uzunluklardan turuncu kesismesi olan (ve sonrasinda ayni uzunlukta yesil kesisme olmayan)
#                 coinde haftalik TSI bu pencerede kirmizidan yesile dondu.
BO_LENS = (50, 75, 100, 150)   # 23.11.2026: 200/250/300 cikarildi (Uludag: haftalik/aylikta 200 alti; test: 200-300'un tek basina kesismeleri 52 haftada 0,36x, taban 0,66x)
BO_HAFTA = 26


def bo_takip(sym, dfs, now_ms):
    """donus: (olaylar, aktif_mi)"""
    W = dfs.get('1w')
    if W is None or len(W) < 60:
        return [], False
    h, l, c, ct = (W[x].values for x in ('high', 'low', 'close', 'close_time'))
    n = len(c)
    yeni = lambda t: now_ms - t <= WINDOW_HOURS * 3600 * 1000
    tu, tok = tsi_up(c)
    yes = tu & tok
    don = np.zeros(n, bool)
    don[1:] = yes[1:] & ~yes[:-1] & tok[:-1]
    aktif = {}     # ln -> son gecerli turuncu kesisme indeksi
    yeni_k = []
    for ln in BO_LENS:
        if n < ln + 10:
            continue
        _, _, up, dn = lrc(h, l, ln)
        up = [int(i) for i in up if i >= ln + SLOPE_K]
        if not up:
            continue
        i = up[-1]
        if n - 1 - i > BO_HAFTA or any(int(j) > i for j in dn):
            continue
        aktif[ln] = i
        if yeni(ct[i]):
            yeni_k.append(ln)
    if not aktif:
        return [], False
    dip2y = c[max(0, n - 104):].min()
    ilk = min(aktif.values())
    base = dict(sym=sym, lns=sorted(aktif), ilk_t=ct[ilk], ilk_f=c[ilk], simdi=c[-1], dip2y=c[-1] / dip2y)
    ev = []
    if yeni_k:
        ev.append(dict(base, olay='YENI', yeni_lns=sorted(yeni_k)))
    if don[n - 1] and yeni(ct[n - 1]):
        ev.append(dict(base, olay='TSI'))
    return ev, True


def bo_satirlari(ev, n_aktif, gunluk):
    L = []
    gun = lambda t: datetime.datetime.utcfromtimestamp(t / 1000).strftime('%d.%m.%y')
    if ev:
        L.append(f'\n##### BOGA ONCESI KESISME (haftalik, spot icin BILGI, emir YOK) ({len(ev)}) #####')
        for r in sorted(ev, key=lambda r: (r['olay'] != 'TSI', -len(r['lns']), r['sym'])):
            ls = '/'.join(str(x) for x in r['lns'])
            if r['olay'] == 'YENI':
                L.append(f"YENI {r['sym'][:-4]} H LRC{'/'.join(str(x) for x in r['yeni_lns'])} @{fp(r['simdi'])} | aktif LRC{ls} | 2 yil dibinin {r['dip2y']:.2f} kati" + kanal_ek(r['sym']))
            else:
                L.append(f"TSI YESIL {r['sym'][:-4]} @{fp(r['simdi'])} | kesisme {gun(r['ilk_t'])} @{fp(r['ilk_f'])} ({(r['simdi'] / r['ilk_f'] - 1) * 100:+.0f}%), LRC{ls} | 2 yil dibinin {r['dip2y']:.2f} kati" + kanal_ek(r['sym']))
    if gunluk:
        L.append(f'\nBoga oncesi kesisme listesi: son {BO_HAFTA} haftada H LRC50-150 turuncu kesismesi suren {n_aktif} coin.')
    return L


# ---------------------- ULUDAG HAFTALIK LRC KANALI + ILK SAR (BILGI, gercek emir YOK) ----------------------
# kullanici onayi 23.11.2026. Uludag'in LRC bandi: HAFTALIK kapanis, uzunluk 300, +-2 standart sapma dogrusal regresyon kanali
# (gostergedeki ayarlar 2, 2 ... 300, 300; ons altinda orta 4200 / alt 3257 = Uludag 4200 / 3250). 300 haftadan kisa
# gecmiste gosterge bant cizmiyor (SUI ornegi), burada da "veri yetersiz".
# Uludag yorumu: ustune cikan cok duser, altina dusen cok cikar, icinde oyalama. Mesajlara SADECE onun yorumu yazilir.
# Ilk SAR: her zaman diliminde 6 SAR'in (PSAR, Linear, Lucid, Triple Slow, Moderate, Fast; AK SAR ayarlari) o anki mumdaki
# degerlerinden fiyatin hemen altindaki (destek) ve hemen ustundeki (direnc). (y) = yana atiyor (SAR onceki mumla ayni).
# Birlesme: haftalik SAR cizgisi ile kanal cizgisinin (alt / medyan / ust) kesistigi mum (SAR yon degistirmeden).
KANAL_N, KANAL_K = 300, 2.0
KANAL = {}     # sym -> bilgi
KONUM_YORUM = {'UST': 'USTTE (Uludag: cok duser)', 'ALT': 'ALTTA (Uludag: cok cikar)', 'ICI': 'ICINDE (Uludag: oyalama)'}
SAR6 = (('PSAR', 0.02, 0.02, 0.2), ('Linear', 0.02, 0.01, 0.1), ('Lucid', None, None, None),
        ('TSlow', 0.01, 0.01, 0.2), ('Moderate', 0.01, 0.02, 0.2), ('Fast', 0.01, 0.03, 0.2))
SAR_TF = ('G', 'H', 'AY', '3A', '6A')


def lrc_kanal(c, n=KANAL_N, k=KANAL_K):
    c = np.asarray(c, float)
    L = len(c)
    mid, sd = np.full(L, np.nan), np.full(L, np.nan)
    if L >= n:
        sc = np.nanmean(c)
        y, t = c / sc, np.arange(L, dtype=float)
        cy, cty, cyy = (np.concatenate([[0.0], np.cumsum(v)]) for v in (y, t * y, y * y))
        i = np.arange(n - 1, L)
        s = i - n + 1
        Sy, Sty, Syy = cy[i + 1] - cy[s], cty[i + 1] - cty[s], cyy[i + 1] - cyy[s]
        Sxy, Sx, Sxx = Sty - s * Sy, n * (n - 1) / 2, (n - 1) * n * (2 * n - 1) / 6
        b = (n * Sxy - Sx * Sy) / (n * Sxx - Sx * Sx)
        a = (Sy - b * Sx) / n
        mid[i] = (a + b * (n - 1)) * sc
        sd[i] = np.sqrt(np.maximum(Syy - a * Sy - b * Sxy, 0) / n) * sc
    return mid, mid - k * sd, mid + k * sd


def _sar6(h, l, c):
    out = []
    for ad, a, b, m in SAR6:
        out.append((ad, lucid_sar(h, l) if a is None else pine_sar(h, l, c, a, b, m)))
    return out


def _grupla(M, k):
    t = pd.to_datetime(M['time'], unit='ms')
    key = (t.dt.year * 12 + t.dt.month - 1) // k
    return M.groupby(key.values).agg({'high': 'max', 'low': 'min', 'close': 'last'})


def ilk_sar(dfs):
    """her zaman dilimi icin (destek, destek_yana, direnc, direnc_yana); deger = su an olusan mumun SAR'i"""
    out = {}
    M = dfs.get('1M')
    kaynak = {'G': dfs.get('1d'), 'H': dfs.get('1w'), 'AY': M,
              '3A': _grupla(M, 3) if M is not None and len(M) >= 9 else None,
              '6A': _grupla(M, 6) if M is not None and len(M) >= 18 else None}
    for tf in SAR_TF:
        D = kaynak[tf]
        if D is None or len(D) < 3:
            continue
        h, l, c = (np.append(D[x].values.astype(float), D['close'].values[-1]) for x in ('high', 'low', 'close'))
        f = c[-1]
        alt, ust = None, None
        for ad, s in _sar6(h, l, c):
            v, y = s[-1], s[-1] == s[-2]
            if v != v:
                continue
            if v < f and (alt is None or v > alt[0]):
                alt = (v, y)
            if v > f and (ust is None or v < ust[0]):
                ust = (v, y)
        out[tf] = (alt, ust)
    return out


def kanal_takip(sym, dfs, now_ms):
    W = dfs.get('1w')
    bilgi = {'yetersiz': True, 'dfs': dfs}     # ilk SAR sadece mesajda gecen coinler icin hesaplanir (kanal_ek)
    KANAL[sym] = bilgi
    if W is None or len(W) < KANAL_N + 1:
        return []
    h, l, c, ct = (W[x].values.astype(float) if x != 'close_time' else W[x].values for x in ('high', 'low', 'close', 'close_time'))
    mid, lo, hi = lrc_kanal(c)
    konum = lambda i: 'UST' if c[i] > hi[i] else ('ALT' if c[i] < lo[i] else 'ICI')
    bilgi.update(yetersiz=False, konum=konum(-1), alt=lo[-1], orta=mid[-1], ust=hi[-1], egim=mid[-1] - mid[-2])
    if now_ms - ct[-1] > WINDOW_HOURS * 3600 * 1000:
        return []
    base = dict(sym=sym, fiyat=c[-1], alt=lo[-1], orta=mid[-1], ust=hi[-1])
    ev = []
    k0, k1 = konum(-2), konum(-1)
    if k1 == 'UST' and k0 != 'UST':
        ev.append(dict(base, olay='UST'))
    if k1 == 'ALT' and k0 != 'ALT':
        ev.append(dict(base, olay='ALT'))
    if (c[-2] - mid[-2]) * (c[-1] - mid[-1]) < 0:
        ev.append(dict(base, olay='MEDYAN', yon='yukari' if c[-1] > mid[-1] else 'asagi'))
    bir = []
    for ad, s in _sar6(h, l, c):
        if s[-1] != s[-1] or s[-2] != s[-2] or (s[-1] < c[-1]) != (s[-2] < c[-2]):
            continue          # SAR yon degistirdiyse (sicrama) birlesme sayilmaz
        for bn, b in (('alt bant', lo), ('medyan', mid), ('ust bant', hi)):
            if (s[-2] - b[-2]) * (s[-1] - b[-1]) <= 0:
                bir.append(f'{ad}-{bn}')
    if bir:
        ev.append(dict(base, olay='BIRLESME', ne=bir))
    return ev


def kanal_ek(sym):
    """sinyal satirlarina eklenen bilgi"""
    b = KANAL.get(sym)
    if not b:
        return ''
    s = ' | H-LRC kanal: ' + ('veri yetersiz (<300 hafta)' if b['yetersiz'] else
                              f"{KONUM_YORUM[b['konum']]} alt {fp(b['alt']) if b['alt'] > 0 else '0 alti'} / medyan {fp(b['orta'])} / ust {fp(b['ust'])}")
    if 'sar' not in b:
        try:
            b['sar'] = ilk_sar(b['dfs'])
        except Exception as e:
            print('ilk SAR hata', sym, e)
            b['sar'] = {}
    z = []
    for tf in SAR_TF:
        if tf not in b.get('sar', {}):
            continue
        a, u = b['sar'][tf]
        f = lambda x: '-' if x is None else fp(x[0]) + ('(y)' if x[1] else '')
        z.append(f'{tf} {f(a)}/{f(u)}')
    if z:
        s += '\n   ilk SAR destek/direnc: ' + ', '.join(z)
    return s


def kanal_satirlari(ev, gunluk):
    L = []
    if ev:
        L.append(f'\n##### ULUDAG HAFTALIK LRC KANALI (300, +-2) - BILGI, emir YOK ({len(ev)}) #####')
        ad = {'UST': 'BANT USTUNE CIKTI (Uludag: cok duser)', 'ALT': 'BANT ALTINA DUSTU (Uludag: cok cikar)'}
        for r in sorted(ev, key=lambda r: (['ALT', 'UST', 'BIRLESME', 'MEDYAN'].index(r['olay']), r['sym'])):
            if r['olay'] in ad:
                t = ad[r['olay']]
            elif r['olay'] == 'MEDYAN':
                t = f"MEDYANI {r['yon']} KESTI"
            else:
                t = 'SAR-KANAL BIRLESMESI: ' + ', '.join(r['ne'])
            L.append(f"{r['sym'][:-4]} {t} @{fp(r['fiyat'])} | alt {fp(r['alt']) if r['alt'] > 0 else '0 alti'} / medyan {fp(r['orta'])} / ust {fp(r['ust'])}")
    if gunluk:
        k = [b for b in KANAL.values() if not b['yetersiz']]
        if k:
            say = {x: sum(b['konum'] == x for b in k) for x in ('UST', 'ICI', 'ALT')}
            L.append(f"\nH-LRC kanal (300 haftasi olan {len(k)} coin): ustte {say['UST']}, icinde {say['ICI']}, altta {say['ALT']}"
                     + (': ' + ', '.join(sorted(s[:-4] for s, b in KANAL.items() if not b['yetersiz'] and b['konum'] == 'ALT')) if 0 < say['ALT'] <= 40 else ''))
    return L


# ---------------------- TURUNCU YAKIN: LRC298 (BILGI, kullanici onayi 23.11.2026) ----------------------
# Uludag: "298'de kesisme varsa buyuk ihtimalle 300'de de olur." 4S ve G'de LRC298 turuncu kesismesi oldu, LRC300 henuz kesismedi.
# Test (analiz lrc298.py, G, 2018-2026): 1066 olayin %88'inde 300 turuncu geldi, ortalama 2 mum sonra; arada fiyat ~1,00x.
YAKIN_TF = ('4h', '1d')


def yakin_takip(sym, dfs, now_ms):
    ev = []
    for tf in YAKIN_TF:
        df = dfs.get(tf)
        if df is None or len(df) < 320:
            continue
        h, l, ct, c = df['high'].values, df['low'].values, df['close_time'].values, df['close'].values
        H3, L3, _, _ = lrc(h, l, 300)
        _, _, u8, _ = lrc(h, l, 298)
        for i in u8[-3:]:
            i = int(i)
            if now_ms - ct[i] <= WINDOW_HOURS * 3600 * 1000 and H3[-1] - L3[-1] <= 0:
                ev.append(dict(sym=sym, tf=tf, fiyat=c[i], yukari=bool(H3[i] > H3[i - 1] and L3[i] > L3[i - 1])))
    return ev


def yakin_satirlari(ev):
    if not ev:
        return []
    L = [f"\n--- TURUNCU YAKIN: LRC298 turuncu kesisti, LRC300 henuz kesismedi ({len(ev)}) ---",
         "Uludag: 298'de kesisme varsa buyuk ihtimalle 300'de de olur. (Test G: %88, ortalama 2 mum sonra)"]
    for r in sorted(ev, key=lambda r: (YAKIN_TF.index(r['tf']), r['sym'])):
        L.append(f"[{TF_KISA[r['tf']]}] {r['sym']} @{fp(r['fiyat'])} | bantlar {'yukari' if r['yukari'] else 'yukari DEGIL'}" + kanal_ek(r['sym']))
    return L


# ---------------------- AYLIK KESISME (BILGI, spot icin, gercek emir YOK) ----------------------
# kullanici onayi 23.11.2026: "aylik, haftalik, gunluk, 4 saatlik hepsini tarayacagiz". Uludag: haftalik/aylik kesismede 200 alti.
# Uzunluklar 10/20/50/75 (Binance'te en fazla ~110 aylik mum; 75 = gunluk 300 -> haftalik 150 -> aylik oran).
# Test (analiz hafta_ay_lrc.py): AY LRC20 turuncu 12 ay ortanca her donemde tabandan iyi (2023-26 1,01x / taban 0,59x);
# 2019-2020 boga oncesi: AY LRC10 kesismesi olan coinlerin %23'u 100x gordu (tum coinler %15), az ornek. LRC50 zayif, 75 test edilemedi.
AY_LENS = (10, 20, 50, 75)
AY_AKTIF = 6     # bu kadar ay icindeki turuncu kesisme (sonrasinda ayni uzunlukta yesil yoksa) "aktif" sayilir


def ay_takip(sym, dfs, now_ms):
    M = dfs.get('1M')
    if M is None or len(M) < 15:
        return [], None
    h, l, c, ct = M['high'].values, M['low'].values, M['close'].values, M['close_time'].values
    n = len(c)
    aktif, yeni_k = {}, []
    for ln in AY_LENS:
        if n < ln + 3:
            continue
        _, _, up, dn = lrc(h, l, ln)
        up = [int(i) for i in up if i >= ln + 1]
        if not up:
            continue
        i = up[-1]
        if n - 1 - i >= AY_AKTIF or any(int(j) > i for j in dn):
            continue
        aktif[ln] = i
        if now_ms - ct[i] <= WINDOW_HOURS * 3600 * 1000:
            yeni_k.append(ln)
    if not aktif:
        return [], None
    ilk = min(aktif.values())
    r = dict(sym=sym, lns=sorted(aktif), ilk_t=ct[ilk], ilk_f=c[ilk], simdi=c[-1])
    return ([dict(r, yeni_lns=sorted(yeni_k))] if yeni_k else []), r


def ay_satirlari(ev, aktif, gunluk):
    L = []
    gun = lambda t: datetime.datetime.utcfromtimestamp(t / 1000).strftime('%m.%y')
    if ev:
        L.append(f"\n##### AYLIK KESISME (LRC{'/'.join(str(x) for x in AY_LENS)}, spot icin BILGI, emir YOK) ({len(ev)}) #####")
        for r in sorted(ev, key=lambda r: (-len(r['lns']), r['sym'])):
            L.append(f"YENI {r['sym'][:-4]} AY LRC{'/'.join(str(x) for x in r['yeni_lns'])} @{fp(r['simdi'])} | aktif LRC{'/'.join(str(x) for x in r['lns'])}" + kanal_ek(r['sym']))
    if gunluk and aktif:
        z = sorted(aktif, key=lambda r: (-len(r['lns']), r['sym']))
        L.append(f"\nAylik kesisme listesi (son {AY_AKTIF} ay, sonrasinda yesil yok): {len(z)} coin")
        L.append(', '.join(f"{r['sym'][:-4]}({'/'.join(str(x) for x in r['lns'])}, {gun(r['ilk_t'])} {(r['simdi'] / r['ilk_f'] - 1) * 100:+.0f}%)" for r in z[:80]))
    return L


TF_KISA = {'4h': '4S', '1d': '1G', '1w': '1H'}


def fp(x):
    # fiyat: ~4 anlamli hane, bilimsel gosterim yok
    x = float(x)
    if x <= 0 or x != x:
        return str(x)
    import math
    return f"{x:.{max(2, 3 - int(math.floor(math.log10(x))))}f}"


def fmt_p(r):
    s = f"[{TF_KISA[r['tf']]}] {r['sym']} {r['yon']}"
    if r['tf'] == '1w':
        s += f" ({r['ad']})"          # haftalikta LRC75 / LRC100 hangisi oldugu (grafikte 300 gorunur)
    kes = 'bu mum' if r['bars_ago'] == 0 else f"{r['bars_ago']} mum once"
    kes += f" @{fp(r['kapanis'])}"
    if r['durum'].startswith('TAKIP->'):
        kg = 'bu mum' if r['kosul_ago'] == 0 else f"{r['kosul_ago']} mum once"
        s += f" (takipten) | kesisme {kes} | kosul {kg} @{fp(r['kosul_fiyat'])} saglandi, o gunden beri {r['kosul_deg']:+.1f}%"
    else:
        s += f" | kesisme {kes}"
    s += f" | kesismeden beri {r['degisim']:+.1f}%"
    if r['hacim_x'] == r['hacim_x']:
        s += f" | hacim {r['hacim_x']:.1f}x"
    if r.get('uyum'):
        s += f" | {r['uyum']}"
    return s + kanal_ek(r['sym'])


def olcum_satirlari():
    L = []
    for tf in ('4h', '1d'):
        for yon in ('LONG', 'SHORT'):
            sg = 1 if yon == 'LONG' else -1
            parts, n0 = [], 0
            for hh, lab in zip(HOR[tf], HOR_LAB[tf]):
                rs = np.array([x[3] for x in BT if x[0] == tf and x[1] == yon and x[2] == hh]) * sg
                bl = BASE.get((tf, hh))
                if len(rs) == 0:
                    continue
                if not n0:
                    n0 = len(rs)
                bs = (np.concatenate(bl) * sg) if bl else np.array([np.nan])
                parts.append(f"{lab}: %{(rs > 0).mean()*100:.0f} dogru, med {np.median(rs)*100:+.1f}% (taban %{(bs > 0).mean()*100:.0f}, {np.nanmedian(bs)*100:+.1f}%)")
            if parts:
                L.append(f"{yon} {TF_KISA[tf]} n={n0}: " + ' | '.join(parts))
    return L


def build_message(sig, nsym, skipped):
    now = datetime.datetime.utcnow().strftime('%d.%m.%Y %H:%M UTC')
    L = [f'SINYAL TARAMA {now}', f'{nsym} coin tarandi (son {WINDOW_HOURS:.1f} saatte kapanan mumlar)']
    if skipped:
        L.append(f'veri alinamayan: {skipped} coin')
    lrc_s = [r for r in sig if r['tip'] == 'LRC']
    for yon, ad in (('LONG', 'LONG'), ('SHORT', 'SHORT')):
        s = [r for r in lrc_s if r['yon'] == yon and r['durum'] in (yon, 'TAKIP->' + yon)]
        L.append(f"\n##### {ad} ({len(s)}) #####")
        if s:
            for r in sorted(s, key=lambda r: (r['durum'] != yon, TFS.index(r['tf']), r['sym'])):
                L.append(fmt_p(r))
        else:
            L.append('yok')
    tk = [r for r in lrc_s if r['durum'] == 'TAKIP']
    if tk:
        L.append(f"\n--- TAKIP: yeni kesisme, kosul henuz yok ({len(tk)}) ---")
        for tf in TFS:
            z = sorted(f"{r['sym'][:-4]}({r['bars_ago']}m{', ' + r['ad'] if tf == '1w' else ''}) {fp(r['kapanis'])}" for r in tk if r['tf'] == tf)
            if z:
                L.append(f"{TF_KISA[tf]}: " + ', '.join(z))
    sar = [r for r in sig if r['tip'] == 'SAR BIRLESME']
    if sar:
        L.append(f"\n--- SAR BIRLESME ({len(sar)}) ---")
        for tf in TFS:
            z = sorted(f"{r['sym'][:-4]} {fp(r['kapanis'])}" for r in sar if r['tf'] == tf)
            if z:
                L.append(f"{TF_KISA[tf]} ({len(z)}): " + ', '.join(z))
    if not sig:
        L.append('\nYeni LRC/SAR sinyali yok.')
    ol = olcum_satirlari() if DAILY else []
    if ol:
        L.append('\n--- GECMIS OLCUM (kosullar saglaninca N gun sonra yon dogru muydu; taban = rastgele mum) ---')
        L += ol
        L.append('Not: olaylar ayni piyasa donemlerinde kumelenir, bagimsiz degil; delist olan coinler yok. Kanit degil, ipucu.')
    L.append('\nBilgi amacli; karar senin.')
    return '\n'.join(L)



def send_telegram(text):
    token, chat = os.environ.get('TG_TOKEN'), os.environ.get('TG_CHAT')
    if not token or not chat:
        try:
            from kaggle_secrets import UserSecretsClient
            us = UserSecretsClient()
            token, chat = us.get_secret('TG_TOKEN'), us.get_secret('TG_CHAT')
        except Exception:
            print('\n[Telegram anahtari yok: kuru calisma, mesaj gonderilmedi]')
            return False
    token, chat = str(token).strip(), str(chat).strip()
    print(f"[Telegram kontrol] TG_CHAT: {len(chat)} karakter, sadece rakam/eksi: {chat.lstrip('-').isdigit()} | TG_TOKEN: {len(token)} karakter, ':' var: {':' in token}")
    chunk, parts = '', []
    for line in text.split('\n'):
        if len(chunk) + len(line) + 1 > 3500:
            parts.append(chunk)
            chunk = ''
        chunk += line + '\n'
    parts.append(chunk)
    ok = True
    for p in parts:
        try:
            r = requests.post(f'https://api.telegram.org/bot{token}/sendMessage', data={'chat_id': chat, 'text': p}, timeout=20)
            ok = ok and r.status_code == 200
            if r.status_code != 200:
                print('Telegram hata', r.status_code, r.text[:200])
        except Exception as e:
            print('Telegram baglanti hatasi', type(e).__name__)
            ok = False
    print('Telegram gonderildi' if ok else 'Telegram gonderilemedi')
    return ok


def main():
    global WINDOW_HOURS, DAILY, NOW_CUT
    host = pick_host()
    if not host:
        print('HICBIR Binance adresine ulasilamadi.')
        return
    print('Adres:', host)
    info = get_json(host, '/api/v3/exchangeInfo')
    spot = set()
    if info:
        for x in info['symbols']:
            if x['status'] != 'TRADING' or x['quoteAsset'] != 'USDT' or not x.get('isSpotTradingAllowed'):
                continue
            b = x['baseAsset']
            if b in STABLE or b.endswith(('UP', 'DOWN', 'BULL', 'BEAR')):
                continue
            spot.add(x['symbol'])
    fut, nonc_fut = set(), set()
    fut_ok = fapi_ok() if USE_FUTURES else False
    if fut_ok:
        fi = get_json(FAPI, '/fapi/v1/exchangeInfo')
        if fi:
            for x in fi['symbols']:
                if x.get('contractType') == 'PERPETUAL' and x['quoteAsset'] == 'USDT' and x['status'] == 'TRADING':
                    fut.add(x['symbol'])
                    if x.get('underlyingType') not in (None, 'COIN'):
                        nonc_fut.add(x['symbol'])
    if MODE == 'GUNCEL':
        syms = sorted(spot | fut)
    else:
        syms = [s for s in UNIVERSE if s in spot]
    excl = []
    if EXCLUDE_NONCRYPTO:
        old_bases = {u[:-4] for u in UNIVERSE}
        def noncrypto(sym):
            b = sym[:-4]
            return b not in KEEP and (b in EXTRA_EXCL or sym in nonc_fut or (b.endswith('B') and len(b) >= 3 and b not in old_bases))
        excl = [s for s in syms if noncrypto(s)]
        syms = [s for s in syms if s not in set(excl)]
        print(f'Hisse/endeks/kripto-disi diye cikarilan: {len(excl)} -> ' + ', '.join(sorted(excl)))
    print('TARAMA_LISTESI (' + str(len(syms)) + '): ' + ','.join(sorted(syms)))
    fut_only = {s for s in syms if s not in spot and s in fut}
    yeni = sorted(set(syms) - set(UNIVERSE))
    print(f'Mod={MODE} | spot USDT: {len(spot)} | vadeli ({"kapali" if not USE_FUTURES else ("fapi ulasildi" if fut_ok else "fapi ULASILAMADI")}): {len(fut)} | taranacak: {len(syms)} (sadece vadelide olan: {len(fut_only)})')
    print(f'Eski listede olmayan YENI coin: {len(yeni)}' + (' -> ' + ', '.join(yeni[:40]) if yeni else ''))
    now_ms = int(time.time() * 1000)
    NOW_CUT = now_ms
    manuel = os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and os.environ.get('ZAMANLI') != 'true'   # elle basilan = her zaman mesaj; dis zamanlayici (zamanli=true) = normal zamanlanmis calisma
    son = None
    try:
        son = int(open(STATE).read().strip())
    except Exception:
        pass
    if son and not manuel:
        WINDOW_HOURS = min(MAX_WINDOW_H, max(0.05, (now_ms - son) / 3.6e6))
        print(f'Son tarama {datetime.datetime.utcfromtimestamp(son / 1000):%d.%m %H:%M} UTC; bu calisma o andan beri kapanan mumlara bakar ({WINDOW_HOURS:.1f} saat)')
    DAILY = manuel or son is None or datetime.datetime.utcfromtimestamp(son / 1000).date() != datetime.datetime.utcfromtimestamp(now_ms / 1000).date()

    def load(sym):
        d = {}
        isf = sym in fut_only
        for tf in TFS:
            d[tf] = klines(FAPI if isf else host, sym, tf, BARS[tf], fut=isf)
        d['1M'] = klines(FAPI if isf else host, sym, '1M', 150, fut=isf)   # ilk SAR: AY / 3A / 6A
        return sym, d

    co_times = {}
    for ref in ('BTCUSDT', 'ETHUSDT'):
        _, d = load(ref)
        if ref == 'BTCUSDT' and d.get('4h') is not None and len(d['4h']) > 400:
            try:
                b4 = d['4h']
                bh, bl, bc = b4['high'].values, b4['low'].values, b4['close'].values
                bo = _sar_ort(bh, bl, bc)
                bu, bok = tsi_up(bc)
                uy = bu & bok & (bo == bo) & (bc > np.nan_to_num(bo, nan=np.inf))
                BTC_UY.update({int(t): bool(u) for t, u in zip(b4['close_time'].values, uy)})
            except Exception as e:
                print('BTC uyum hata', e)
            for tf_ in ('1d', '1w'):
                try:
                    bd_ = d.get(tf_)
                    if bd_ is not None and len(bd_) > 60:
                        bh, bl, bc = bd_['high'].values, bd_['low'].values, bd_['close'].values
                        bo = _sar_ort(bh, bl, bc)
                        bu, bok = tsi_up(bc)
                        BTC_TF_UY[tf_] = (bd_['close_time'].values, bu & bok & (bo == bo) & (bc > np.nan_to_num(bo, nan=np.inf)))
                except Exception as e:
                    print('BTC', tf_, 'uyum hata', e)
        for tf in TFS:
            df = d.get(tf)
            if df is None:
                continue
            for ln in LENS[tf]:
                if len(df) < ln + 60:
                    continue
                _, _, up, dn = lrc(df['high'].values, df['low'].values, ln)
                t = df['time'].values[np.concatenate([up, dn]).astype(int)]
                co_times[(tf, ln)] = np.sort(np.concatenate([co_times.get((tf, ln), np.array([], dtype=np.int64)), t]))
    sig, skipped, t0 = [], 0, time.time()
    kt_olay, kt_acik = [], []
    dip_ev = []
    ok_olay, ok_acik = [], []
    bo_ev, bo_n = [], 0
    kn_ev = []
    yk_ev = []
    ay_ev, ay_ak = [], []
    with ThreadPoolExecutor(THREADS) as ex:
        for k, (sym, d) in enumerate(ex.map(load, syms), 1):
            if all(v is None for v in d.values()):
                skipped += 1
                continue
            sig += scan_coin(sym, d, co_times, now_ms)
            try:
                a_, b_ = kagit_takip(sym, d, now_ms)
                kt_olay += a_; kt_acik += b_
                dip_ev += dip_takip(sym, d, now_ms)
                a_, b_ = olay_takip(sym, d, now_ms)
                ok_olay += a_; ok_acik += b_
                a_, b_ = bo_takip(sym, d, now_ms)
                bo_ev += a_; bo_n += int(b_)
            except Exception as e:
                print('kagit takip hata', sym, e)
            try:
                kn_ev += kanal_takip(sym, d, now_ms)
                yk_ev += yakin_takip(sym, d, now_ms)
                a_, b_ = ay_takip(sym, d, now_ms)
                ay_ev += a_
                if b_:
                    ay_ak.append(b_)
            except Exception as e:
                print('kanal hata', sym, e)
            if k % 100 == 0:
                print(f'{k}/{len(syms)} coin, {time.time()-t0:.0f} sn')
    msg = build_message(sig, len(syms) - skipped, skipped)
    kt = kt_satirlari(kt_olay, kt_acik, DAILY) + dip_satirlari(dip_ev) + ok_satirlari(ok_olay, ok_acik, DAILY) + bo_satirlari(bo_ev, bo_n, DAILY) + yakin_satirlari(yk_ev) + ay_satirlari(ay_ev, ay_ak, DAILY) + kanal_satirlari(kn_ev, DAILY)
    if kt:
        msg = msg.replace('\nBilgi amacli; karar senin.', '\n'.join(kt) + '\n\nBilgi amacli; karar senin.')
    if DEBUG_OUT:
        msg += '\n\nTESHIS (kesisme zaman cizelgesi):\n' + '\n'.join(sorted(DEBUG_OUT))
    msg += f'\nTaranan liste: {MODE}, {len(syms)} coin, eski listede olmayan yeni coin: {len(yeni)}'
    if USE_FUTURES and not fut_ok:
        msg += '\nUYARI: vadeli adrese ulasilamadi, sadece spot coinler tarandi. Vadelide olup spotta olmayan coinler (yaklasik 170) bu seferlik EKSIK.'
    if not USE_FUTURES and DAILY:
        msg += '\nNot: vadelide olup spotta olmayan coinler (B2, TAKE gibi) taranmiyor, Binance vadeli adresi bu sunucudan acilmiyor.'
    print('\n' + msg)
    pd.DataFrame(sig).to_csv('sinyaller.csv', index=False)
    def kaydet():
        if not manuel:
            open(STATE, 'w').write(str(now_ms))
    if not sig and not kt_olay and not dip_ev and not ok_olay and not bo_ev and not kn_ev and not yk_ev and not ay_ev and not DAILY:
        print('Yeni sinyal yok, mesaj gonderilmedi (UTC gununun ilk calismasinda yine de "calisiyorum" mesaji gider).')
        kaydet()
        return
    if send_telegram(msg):
        kaydet()
    else:
        print('Telegram gonderilemedi: tarama zamani kaydedilmedi, bir sonraki calisma bu mumlara tekrar bakar.')


if __name__ == '__main__':
    main()
