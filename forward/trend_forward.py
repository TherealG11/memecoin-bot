#!/usr/bin/env python3
"""Vorwärtstest im Paper-Modus: Trendfolge bei BTC, ETH, SOL und BNB.

Es wird kein echtes Geld bewegt und keine Wallet und kein Börsenkonto benutzt. Das
Skript liest nur öffentliche Binance-Tageskurse und rechnet die Regeln lückenlos seit
dem Startzeitpunkt nach. Regeln, Coins und Start wurden vor dem Start festgelegt, deshalb
ist das ein echter Vorwärtstest, egal wann das Skript läuft.

Regeln (identisch zum Backtest in research/trend/bt.py), jede mit 100 $ Paper-Geld,
zu gleichen Teilen auf die vier Coins verteilt (25 $ je Coin, ohne Umschichten):
  sma50   Coin halten, solange der Tagesschluss über dem 50-Tage-Durchschnitt liegt
  sma200  dasselbe mit dem 200-Tage-Durchschnitt
  donch   Kauf bei Schluss auf neuem 20-Tage-Hoch, Verkauf bei Schluss auf neuem 10-Tage-Tief
  halten  Vergleich: einfach kaufen und halten
Signal am Tagesschluss (00:00 UTC), Handel zum selben Schlusskurs, 0,15 % Kosten je Kauf
oder Verkauf. Am Starttag wird jede Regel in ihren Anfangszustand gebracht (das kostet
beim Kauf ebenfalls 0,15 %).
"""
import argparse, csv, datetime as dt, json, os, time, urllib.request

API = "https://data-api.binance.vision/api/v3/klines"
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
START_TS = 1794960000            # 18.11.2026 00:00 UTC, erster Tagesschluss nach der Freigabe am 17.11.
COST = 0.0015
STAKE = 25.0
RULES = ["sma50", "sma200", "donch", "halten"]
D = 86400


def fetch_daily(symbol, days=400):
    start = (START_TS - days * D) * 1000
    rows = []
    while True:
        url = f"{API}?symbol={symbol}&interval=1d&limit=1000&startTime={start}"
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
    # nur abgeschlossene Tage: Schlusszeit (Index 6) liegt in der Vergangenheit
    return [(int(x[6]) // 1000 + 1, float(x[4])) for x in rows if x[6] < now_ms]


def signal(rule, closes, i, prev):
    """Soll der Coin nach dem Schluss von Tag i gehalten werden?"""
    c = closes
    if rule == "halten":
        return True
    if rule == "sma50":
        return i >= 49 and c[i] > sum(c[i - 49:i + 1]) / 50
    if rule == "sma200":
        return i >= 199 and c[i] > sum(c[i - 199:i + 1]) / 200
    if rule == "donch":
        if i < 20:
            return prev
        if not prev and c[i] >= max(c[i - 20:i]):
            return True
        if prev and c[i] <= min(c[i - 10:i]):
            return False
        return prev
    raise ValueError(rule)


def replay(candles, rule, start_ts=START_TS):
    """candles: Liste (Schlusszeit, Schlusskurs) aufsteigend. Ergebnis: Endwert, Position, Trades."""
    ts = [t for t, _ in candles]
    closes = [c for _, c in candles]
    state = False        # Zustand der Regel, läuft auch vor dem Start mit (wichtig für donch)
    pos = False          # tatsächliche Paper-Position, startet in Cash
    cash, units = STAKE, 0.0
    trades = []
    for i, t in enumerate(ts):
        state = signal(rule, closes, i, state)
        if t < start_ts:
            continue
        if state and not pos:
            units = cash * (1 - COST) / closes[i]
            cash = 0.0
            trades.append((t, "kauf", closes[i]))
        elif pos and not state:
            cash = units * closes[i] * (1 - COST)
            units = 0.0
            trades.append((t, "verkauf", closes[i]))
        pos = state
    value = cash + units * (closes[-1] if closes else 0)
    return value, pos, trades


def fmt_day(t):
    return dt.datetime.fromtimestamp(t - 1, dt.timezone.utc).strftime("%d.%m.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", required=True)
    a = ap.parse_args()
    os.makedirs(a.state_dir, exist_ok=True)
    data = {s: fetch_daily(s) for s in COINS}
    last = min(c[-1][0] for c in data.values())
    days = max(0, (last - START_TS) // D + 1) if last >= START_TS else 0
    res = {r: {s: replay(data[s], r) for s in COINS} for r in RULES}
    rows = []
    for r in RULES:
        for s in COINS:
            for t, side, px in res[r][s][2]:
                rows.append((fmt_day(t), r, s.replace("USDT", ""), side, f"{px:.4f}"))
    with open(os.path.join(a.state_dir, "trend_trades.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tag_utc", "regel", "coin", "aktion", "kurs_usd"])
        w.writerows(rows)
    stand = dt.datetime.fromtimestamp(last - 1, dt.timezone.utc).strftime("%d.%m.%Y")
    lines = ["# Vorwärtstest Trendfolge (Paper, kein echtes Geld)", "",
             f"Stand: Tagesschluss {stand} (UTC). Start: Tagesschluss 17.11.2026. {days} abgeschlossene Tage.", "",
             "Jede Regel startet mit 100 $ Paper-Geld, 25 $ je Coin (BTC, ETH, SOL, BNB). "
             "Kosten von 0,15 % je Kauf oder Verkauf sind eingerechnet.", "",
             "| Regel | Wert | Ergebnis | Trades | gehalten |", "|---|---|---|---|---|"]
    names = {"sma50": "über 50-Tage-Durchschnitt", "sma200": "über 200-Tage-Durchschnitt",
             "donch": "Ausbruch 20/10 Tage", "halten": "einfach halten (Vergleich)"}
    for r in RULES:
        v = sum(res[r][s][0] for s in COINS)
        n = sum(len(res[r][s][2]) for s in COINS)
        held = ", ".join(s.replace("USDT", "") for s in COINS if res[r][s][1]) or "nichts (alles in USDT)"
        lines.append(f"| {names[r]} | {v:.2f} $ | {v - 100:+.2f} % | {n} | {held} |")
    lines += ["", "Ein Urteil ist erst nach mehreren Monaten sinnvoll. Die Regeln handeln nur wenige Male pro Jahr.", ""]
    with open(os.path.join(a.state_dir, "TREND_STATUS.md"), "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
