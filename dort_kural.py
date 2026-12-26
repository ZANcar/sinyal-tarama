#!/usr/bin/env python3
"""
4 kural testi (Roan'ın gönderisindeki kurallar, kullanıcının sistemlerinden bağımsız)

Kurallar (yazıldığı gibi):
 1) 1 dakikalık mum, önceki 15 dakikanın en yükseğinin üstünde (long) /
    en düşüğünün altında (short) kapanır
 2) O mumun hacmi, önceki 30 dakikanın ortalama hacminin en az 2.5 katı
 3) BTC işlemin tersine gitmiyor (tanım: --btc seçeneği)
 4) Stop girişten %1.5 uzakta
Kaldıraç 20x, her işlemde tüm bakiye (bileşik), tek seferde tek pozisyon.
Coinler: AVAX, LINK, SUI USDT-M perpetual. Ücret: taker %0.05 giriş + %0.05 çıkış.
Funding dahil DEĞİL.

Kullanım:
  python3 backtest_4kural.py --exit tp:2.2
  python3 backtest_4kural.py --exit trail
  python3 backtest_4kural.py --exit opposite
Veri: data.binance.vision 1m futures klines (önbellek: ./veri/)
"""
import argparse, io, os, sys, zipfile, datetime as dt, urllib.request
import numpy as np, pandas as pd

COINS = ["AVAXUSDT", "LINKUSDT", "SUIUSDT"]
BTC = "BTCUSDT"
BASE = "https://data.binance.vision/data/futures/um"
CACHE = "veri"

LEV = 20.0
STOP = 0.015
FEE = 0.0005
START_EQ = 42.18


# ---------------- veri ----------------
def _get(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read()
    except Exception:
        return None


def _parse_zip(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    txt = z.read(z.namelist()[0]).decode()
    df = pd.read_csv(io.StringIO(txt), header=None)
    if not str(df.iloc[0, 0]).isdigit():      # yeni dosyalarda başlık var
        df = df.iloc[1:]
    df = df.iloc[:, :6].astype(float)
    df.columns = ["t", "o", "h", "l", "c", "v"]
    return df


def _months():
    today = dt.date.today()
    y, m, out = 2019, 9, []
    while (y, m) < (today.year, today.month):
        out.append((y, m)); m += 1
        if m == 13: y, m = y + 1, 1
    return out


def load_symbol(sym):
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(CACHE, exist_ok=True)
    today = dt.date.today()
    urls = [f"{BASE}/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m:02d}.zip" for y, m in _months()]
    d = dt.date(today.year, today.month, 1)
    while d < today:
        urls.append(f"{BASE}/daily/klines/{sym}/1m/{sym}-1m-{d.isoformat()}.zip"); d += dt.timedelta(days=1)
    with ThreadPoolExecutor(8) as ex:
        raws = list(ex.map(_get, urls))
    frames = [_parse_zip(r) for r in raws if r]
    if not frames:
        sys.exit(f"{sym}: vadeli veri indirilemedi")
    df = pd.concat(frames).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    if df["t"].iloc[-1] > 1e14:
        df["t"] = df["t"] // 1000
    return df


def _old_load_symbol(sym):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{sym}_1m.csv.gz")
    if os.path.exists(path):
        return pd.read_csv(path)
    frames = []
    today = dt.date.today()
    y, m = 2019, 9
    while (y, m) < (today.year, today.month):
        raw = _get(f"{BASE}/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m:02d}.zip")
        if raw:
            frames.append(_parse_zip(raw))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    d = dt.date(today.year, today.month, 1)
    while d < today:                           # içinde bulunulan ay: günlük dosyalar
        raw = _get(f"{BASE}/daily/klines/{sym}/1m/{sym}-1m-{d.isoformat()}.zip")
        if raw:
            frames.append(_parse_zip(raw))
        d += dt.timedelta(days=1)
    if not frames:
        sys.exit(f"{sym}: veri indirilemedi")
    df = pd.concat(frames).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    if df["t"].iloc[-1] > 1e14:                # mikro saniye ise milisaniyeye çevir
        df["t"] = df["t"] // 1000
    df.to_csv(path, index=False)
    return df


# ---------------- sinyal ----------------
def signals(df, btc, btc_mode):
    hh = df["h"].rolling(15).max().shift(1)
    ll = df["l"].rolling(15).min().shift(1)
    va = df["v"].rolling(30).mean().shift(1)
    vol_ok = df["v"] >= 2.5 * va
    b = btc.set_index("t")["c"]
    bc = b.reindex(df["t"]).to_numpy()
    lag = 15 if btc_mode == "15m" else 1   # 15m: BTC'nin aynı son 15 dakikası, 1m: aynı mum
    b_prev = b.reindex(df["t"] - lag * 60_000).to_numpy()
    bret = bc / b_prev - 1
    long_ = (df["c"] > hh) & vol_ok & (bret >= 0)
    short = (df["c"] < ll) & vol_ok & (bret <= 0)
    sig = np.zeros(len(df), dtype=np.int8)
    sig[long_.to_numpy()] = 1
    sig[short.to_numpy()] = -1
    return sig, (df["v"] / va).to_numpy()


# ---------------- çıkış ----------------
def find_exit(o, h, l, c, sig, i0, side, entry, mode, tp):
    """i0: giriş mumu indeksi (giriş o[i0] açılışında). Döner: (çıkış indeksi, çıkış fiyatı, neden)"""
    n = len(c)
    stop = entry * (1 - side * STOP)
    if mode == "tp":
        target = entry * (1 + side * tp)
        step = 4096
        j = i0
        while j < n:
            k = min(n, j + step)
            if side == 1:
                hit_s = l[j:k] <= stop
                hit_t = h[j:k] >= target
            else:
                hit_s = h[j:k] >= stop
                hit_t = l[j:k] <= target
            any_ = hit_s | hit_t
            if any_.any():
                r = j + int(np.argmax(any_))
                if hit_s[r - j]:                       # aynı mumda ikisi de varsa: stop
                    px = o[r] if (side == 1 and o[r] < stop) or (side == -1 and o[r] > stop) else stop
                    return r, px, "stop"
                px = o[r] if (side == 1 and o[r] > target) or (side == -1 and o[r] < target) else target
                return r, px, "tp"
            j = k
        return n - 1, c[-1], "acik"
    if mode == "trail":
        best = entry
        for r in range(i0, n):
            s = best * (1 - side * STOP)              # önce önceki seviyeyle stop kontrolü
            if (side == 1 and l[r] <= s) or (side == -1 and h[r] >= s):
                px = o[r] if (side == 1 and o[r] < s) or (side == -1 and o[r] > s) else s
                return r, px, "iz-stop"
            best = max(best, h[r]) if side == 1 else min(best, l[r])
        return n - 1, c[-1], "acik"
    if mode == "opposite":
        for r in range(i0, n):
            if (side == 1 and l[r] <= stop) or (side == -1 and h[r] >= stop):
                px = o[r] if (side == 1 and o[r] < stop) or (side == -1 and o[r] > stop) else stop
                return r, px, "stop"
            if sig[r] == -side and r + 1 < n:
                return r + 1, o[r + 1], "ters-sinyal"
        return n - 1, c[-1], "acik"
    raise ValueError(mode)


# ---------------- simülasyon ----------------
def run(data, exit_mode, tp, entry_mode):
    # tüm coinlerin sinyallerini zaman sırasına koy
    events = []
    for sym, (df, sig, vr) in data.items():
        idx = np.nonzero(sig)[0]
        for i in idx:
            events.append((df["t"].iat[i], sym, i))
    events.sort()
    eq = START_EQ
    free_at = -1  # ms; bu zamandan önce yeni işlem yok
    trades = []
    busted = None
    busts = []
    for t, sym, i in events:
        if t < free_at:
            continue
        df, sig, vr = data[sym]
        o, h, l, c = (df[k].to_numpy() for k in "ohlc")
        tt = df["t"].to_numpy()
        side = int(sig[i])
        if entry_mode == "close":
            i0, entry = i + 1, c[i]
        else:
            if i + 1 >= len(c):
                continue
            i0, entry = i + 1, o[i + 1]
        if i0 >= len(c):
            continue
        r, px, why = find_exit(o, h, l, c, sig, i0, side, entry, exit_mode, tp)
        notional = eq * LEV
        qty = notional / entry
        gross = qty * (px - entry) * side
        fees = FEE * qty * entry + FEE * qty * px
        pnl = max(gross - fees, -eq)                  # bakiyeden fazla kaybedilemez (likidasyon)
        eq_before = eq
        eq += pnl
        trades.append(dict(
            giris_zamani=pd.to_datetime(tt[i0] if entry_mode != "close" else tt[i], unit="ms"),
            cikis_zamani=pd.to_datetime(tt[r], unit="ms"), coin=sym,
            yon="LONG" if side == 1 else "SHORT", giris=entry, cikis=px, neden=why,
            hacim_kat=round(float(vr[i]), 2), adet=qty, ucret=fees, pnl=pnl,
            bakiye_once=eq_before, bakiye_sonra=eq))
        free_at = tt[r] + 60_000
        if eq < 1.0:
            busts.append((trades[-1]["cikis_zamani"], len(trades)))
            if busted is None:
                busted = trades[-1]["cikis_zamani"]
            eq = START_EQ
            trades[-1]["sifirlandi"] = True
    return pd.DataFrame(trades), eq, busts


def report(tr, eq, busts, title):
    print(f"\n===== {title} =====")
    if tr.empty:
        print("İşlem yok"); return
    if "sifirlandi" not in tr: tr["sifirlandi"] = False
    tr["sifirlandi"] = tr["sifirlandi"].fillna(False).astype(bool)
    pos = (tr.pnl > 0) & (tr.neden != "acik")
    neg = (tr.pnl <= 0) & (tr.neden != "acik")
    und = tr.neden == "acik"
    print(f"Dönem       : {tr.giris_zamani.iloc[0]} → {tr.cikis_zamani.iloc[-1]}")
    print(f"İşlem       : {len(tr)}   Artı: {pos.sum()}   Eksi: {neg.sum()}   Kararsız (açık): {und.sum()}")
    print(f"Kazanma oranı: {pos.sum() / max(1, pos.sum() + neg.sum()):.1%}")
    print(f"Ortalama işlem (teminata göre): {(tr.pnl / tr.bakiye_once).mean():+.1%}")
    print(f"Başlangıç   : ${START_EQ:,.2f}   Son bakiye: ${eq:,.2f}")
    print(f"Hesap sıfırlanma sayısı: {len(busts)}  (her sıfırlanmada yeniden ${START_EQ} ile devam edildi)")
    print(f"Toplam yatırılan: ${START_EQ * (1 + len(busts)):,.2f}   Net K/Z: ${eq - START_EQ * (1 + len(busts)):,.2f}")
    for b in busts[:20]:
        print(f"   sıfırlandı: {b[0]}  ({b[1]}. işlem)")
    print(f"Ödenen ücret: ${tr.ucret.sum():,.2f}")
    tr["yil"] = tr.giris_zamani.dt.year
    tr["sonuc"] = np.where(tr.pnl > 0, "artı", "eksi")
    print("\nYıllara göre (işlem / artı / eksi / ortalama teminat getirisi):")
    g = tr.groupby("yil").apply(lambda x: pd.Series(dict(islem=len(x), arti=int((x.pnl > 0).sum()), eksi=int((x.pnl <= 0).sum()), ort=f"{(x.pnl / x.bakiye_once).mean():+.1%}")))
    print(g.to_string())
    by = tr.groupby("coin").agg(islem=("pnl", "size"), artı=("pnl", lambda s: (s > 0).sum()))
    print(by.to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exit", default="tp:2.2", help="tp:YÜZDE | trail | opposite")
    ap.add_argument("--btc", default="15m", choices=["15m", "1m"])
    ap.add_argument("--entry", default="next_open", choices=["next_open", "close"])
    ap.add_argument("--from", dest="frm", default=None, help="YYYY-MM-DD (opsiyonel)")
    ap.add_argument("--csvdir", default=None, help="indirme yerine SYM_1m.csv dosyaları")
    a = ap.parse_args()
    mode, tp = (a.exit.split(":")[0], float(a.exit.split(":")[1]) / 100) if a.exit.startswith("tp") else (a.exit, None)

    def load(sym):
        if a.csvdir:
            return pd.read_csv(os.path.join(a.csvdir, f"{sym}_1m.csv"))
        return load_symbol(sym)

    btc = load(BTC)
    data = {}
    for s in COINS:
        df = load(s)
        if a.frm:
            df = df[df.t >= pd.Timestamp(a.frm).value // 1_000_000].reset_index(drop=True)
        sig, vr = signals(df, btc, a.btc)
        data[s] = (df, sig, vr)
        print(f"{s}: {len(df):,} mum, {int((sig != 0).sum()):,} sinyal")
    tr, eq, busts = run(data, mode, tp, a.entry)
    report(tr, eq, busts, f"Çıkış={a.exit}  BTC={a.btc}  Giriş={a.entry}  20x bileşik")
    out = "dort_kural_islemler.csv.gz"
    tr.to_csv(out, index=False)
    print(f"\nTüm işlemler: {out}")
    # gönderideki işlemi kontrol et: 12.12.2026 04:46 UTC AVAX long
    if not tr.empty:
        m = tr[(tr.coin == "AVAXUSDT") & (tr.giris_zamani >= "2026-12-12 04:40") & (tr.giris_zamani <= "2026-12-12 04:55")]
        print("\n12.12.2026 04:40–04:55 UTC AVAX işlemi:", "YOK" if m.empty else "")
        if not m.empty:
            print(m.to_string(index=False))


if __name__ == "__main__":
    main()
