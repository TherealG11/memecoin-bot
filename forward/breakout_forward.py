#!/usr/bin/env python3
"""Vorwärtstest im Paper-Modus: Ausbruch über das 7-Tage-Hoch bei 13 grossen Coins.

Es wird kein echtes Geld bewegt und kein Börsenkonto benutzt. Das Skript liest nur
öffentliche Binance-Stundenkurse und rechnet die Regel lückenlos seit dem Start nach.
Regel, Coins, Grössen und Start wurden vor dem Start festgelegt (Backtest:
research/longshort/dd15.py, Bericht reports/long_short_grosse_coins_2026-11-22.md).

Regel, pro Coin, an jedem Stundenschluss:
  Kauf      wenn keine Position, der Schluss über dem höchsten Hoch der letzten 168 Stunden
            liegt und über dem 50-Tage-Durchschnitt (1200 Stunden)
  Verkauf   genau 168 Stunden nach dem Kauf, zum Stundenschluss (kein Stop)
  Grösse    200 $ Paper-Geld, je Coin ein Anteil von 1/13. Davon wird FAKTOR * min(1, 50 % /
            Jahresschwankung der letzten 30 Tage) eingesetzt, der Rest bleibt in USDT.
            FAKTOR 0,74 war im Backtest die Grösse, bei der der grösste Rückschlag
            2020 bis 2022 genau 15 % betrug.
Kosten: 0,08 % je Kauf oder Verkauf (Gebühr plus Slippage), Funding 0,01 % je 8 Stunden
auf den eingesetzten Betrag.
"""
import argparse, csv, datetime as dt, json, math, os, time, urllib.request

API = "https://data-api.binance.vision/api/v3/klines"
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT",
         "AVAXUSDT", "LINKUSDT", "LTCUSDT", "DOTUSDT", "TRXUSDT", "BCHUSDT"]
START_TS = 1795392000            # 23.11.2026 00:00 UTC
CAPITAL = 200.0
FAKTOR = 0.74
TARGET_VOL = 0.5
LOOKBACK = 168
SMA = 1200
VOLWIN = 720
HOLD = 168
COST = 0.0008
FUND_H = 0.0001 / 8
H = 3600


def fetch_hourly(symbol, hours=SMA + 200):
    start = (START_TS - hours * H) * 1000
    rows = []
    while True:
        url = f"{API}?symbol={symbol}&interval=1h&limit=1000&startTime={start}"
        for attempt in range(6):
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    page = json.load(r)
                break
            except Exception:
                time.sleep(3 + 3 * attempt)
        else:
            raise RuntimeError(f"Kurse für {symbol} nicht ladbar")
        rows += page
        if len(page) < 1000:
            break
        start = page[-1][0] + 1
    now_ms = time.time() * 1000
    # nur abgeschlossene Stunden; Zeitstempel = Ende der Stunde
    return [(int(x[6]) // 1000 + 1, float(x[2]), float(x[4])) for x in rows if x[6] < now_ms]


def ann_vol(closes, i):
    if i < VOLWIN:
        return None
    r = [closes[j] / closes[j - 1] - 1 for j in range(i - VOLWIN + 1, i + 1)]
    m = sum(r) / len(r)
    return math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1)) * math.sqrt(24 * 365)


def replay(candles, start_ts=START_TS, stake=CAPITAL / len(COINS)):
    """candles: Liste (Ende der Stunde, Hoch, Schluss) aufsteigend.
    Ergebnis: Gewinn in $, offene Position (oder None), Trades."""
    ts = [c[0] for c in candles]
    hi = [c[1] for c in candles]
    cl = [c[2] for c in candles]
    pnl, pos, trades = 0.0, None, []
    for i in range(len(ts)):
        if ts[i] < start_ts:
            continue
        if pos is not None:
            pnl -= pos["usd"] * FUND_H
            if i - pos["i"] >= HOLD:
                g = pos["usd"] * (cl[i] / pos["px"] - 1) - pos["usd"] * COST
                pnl += g
                trades.append((ts[i], "verkauf", cl[i], pos["usd"], g))
                pos = None
        if pos is None and i >= max(LOOKBACK, SMA):
            sma = sum(cl[i - SMA + 1:i + 1]) / SMA
            v = ann_vol(cl, i)
            if v and cl[i] > max(hi[i - LOOKBACK:i]) and cl[i] > sma:
                usd = stake * FAKTOR * min(1.0, TARGET_VOL / v)
                pnl -= usd * COST
                pos = {"i": i, "px": cl[i], "usd": usd, "t": ts[i]}
                trades.append((ts[i], "kauf", cl[i], usd, -usd * COST))
    if pos is not None:
        pos["offen"] = pos["usd"] * (cl[-1] / pos["px"] - 1)
    return pnl, pos, trades


def fmt(t):
    return dt.datetime.fromtimestamp(t - 1, dt.timezone.utc).strftime("%d.%m. %H:%M")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", required=True)
    a = ap.parse_args()
    os.makedirs(a.state_dir, exist_ok=True)
    data = {s: fetch_hourly(s) for s in COINS}
    last = min(c[-1][0] for c in data.values())
    res = {s: replay(data[s]) for s in COINS}
    with open(os.path.join(a.state_dir, "breakout_trades.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["zeit_utc", "coin", "aktion", "kurs_usd", "betrag_usd", "ergebnis_usd"])
        for s in COINS:
            for t, side, px, usd, g in res[s][2]:
                w.writerow([fmt(t), s.replace("USDT", ""), side, f"{px:.6g}", f"{usd:.2f}", f"{g:+.2f}"])
    closed = sum(r[0] for r in res.values())
    open_ = sum(r[1]["offen"] for r in res.values() if r[1])
    inv = sum(r[1]["usd"] for r in res.values() if r[1])
    n = sum(1 for r in res.values() for t in r[2] if t[1] == "verkauf")
    held = ", ".join(f"{s.replace('USDT', '')} ({res[s][1]['usd']:.0f} $)" for s in COINS if res[s][1]) or "nichts"
    stand = dt.datetime.fromtimestamp(last - 1, dt.timezone.utc).strftime("%d.%m.%Y %H:%M")
    hours = max(0, (last - START_TS) // H)
    lines = ["# Vorwärtstest Ausbruch 7 Tage, grosse Coins (Paper, kein echtes Geld)", "",
             f"Stand: {stand} UTC. Start: 23.11.2026 00:00 UTC. {hours} Stunden gelaufen.", "",
             f"Startkapital {CAPITAL:.0f} $. Wert jetzt: {CAPITAL + closed + open_:.2f} $ "
             f"({(closed + open_) / CAPITAL:+.2%}).", "",
             f"- abgeschlossene Trades: {n}, Ergebnis {closed:+.2f} $ (nach Kosten)",
             f"- offen: {held}, eingesetzt {inv:.0f} $, Buchgewinn {open_:+.2f} $", "",
             "Ein Urteil ist erst nach mehreren Monaten sinnvoll. Im Backtest waren 2025 und 2026 leicht im Minus.", ""]
    with open(os.path.join(a.state_dir, "BREAKOUT_STATUS.md"), "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
