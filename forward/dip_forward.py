#!/usr/bin/env python3
"""Vorwärtstest im Paper-Modus: Rücksetzer bei etablierten Solana-Coins kaufen.

Es wird kein echtes Geld bewegt und keine Wallet benutzt. Das Skript liest nur
öffentliche Stundenkurse (GeckoTerminal) und rechnet die Regel für alle Coins aus
universe.json lückenlos seit dem Startzeitpunkt nach. Die Coin-Liste wurde vor dem
Start festgelegt, deshalb ist das ein echter Vorwärtstest, egal wann das Skript läuft.

Regel (identisch zum Backtest):
  Signal: Stundenschluss mindestens 25 % unter dem Schluss von vor 4 Stunden.
  Kauf zur Eröffnung der nächsten Stunde.
  Verkauf bei +15 % (Ziel), -20 % (Stop) oder nach 24 Stunden.
"""
import argparse, csv, datetime as dt, json, os, time, urllib.error, urllib.request

API = "https://api.geckoterminal.com/api/v2/networks/solana"
START_TS = 1794564000            # 13.11.2026 10:00 UTC, erste volle Stunde nach Festlegen der Coin-Liste
PARAMS = dict(drop=0.25, bars=4, tp=0.15, sl=0.20, max_bars=24, cost=0.02, stake_usd=10.0)
H = 3600


def get(url, tries=20):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"accept": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = json.load(r)
            time.sleep(1.6)
            return data
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(4)
        except Exception:
            time.sleep(4)
    return None


def fetch_candles(pool, limit):
    d = get(f"{API}/pools/{pool}/ohlcv/hour?aggregate=1&limit={limit}&currency=usd&token=base")
    return sorted(((d or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))


def replay(c, start_ts, now, p=PARAMS):
    """Reine Logik. c = Stundenkerzen [ts, o, h, l, c, v] aufsteigend.
    Gibt (abgeschlossene Trades, offene Position oder None) zurück."""
    closed, open_pos = [], None
    done = lambda k: k[0] + H <= now            # Stunde ist abgeschlossen
    i = p["bars"]
    while i < len(c) - 1:
        sig = c[i]
        if not (sig[0] >= start_ts and done(sig) and sig[4] <= c[i - p["bars"]][4] * (1 - p["drop"])):
            i += 1
            continue
        e, e_ts = c[i + 1][1], c[i + 1][0]
        stop, target = e * (1 - p["sl"]), e * (1 + p["tp"])
        res = None
        last = min(i + 1 + p["max_bars"], len(c)) - 1
        for j in range(i + 1, last + 1):
            o, h, l, cl = c[j][1:5]
            if l <= stop:
                res = (min(o, stop), "stop", j)
                break
            if h >= target:
                res = (target, "ziel", j)
                break
        if res is None and last == i + p["max_bars"] and done(c[last]):
            res = (c[last][4], "zeit", last)
        if res is None:
            open_pos = dict(entry=e, entry_ts=e_ts, drop_pct=round(100 * (sig[4] / c[i - p["bars"]][4] - 1), 1), last=c[-1][4])
            break
        px, reason, j = res
        closed.append(dict(entry=e, entry_ts=e_ts, exit=px, exit_ts=c[j][0] + H if reason == "zeit" else c[j][0],
                           reason=reason, pnl_pct=round(100 * (px / e - 1 - p["cost"]), 2)))
        i = j + 1
    return closed, open_pos


def fmt(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%d.%m. %H:%M")


def write_status(path, now, closed, opened, n_pools, n_ok, p=PARAMS):
    wins = [t for t in closed if t["pnl_pct"] > 0]
    tot = sum(t["pnl_pct"] for t in closed)
    L = ["# Vorwärtstest Rücksetzer (Paper, kein echtes Geld)", "",
         f"Stand: {fmt(now)} UTC. Nachgerechnet aus Stundenkursen seit {fmt(START_TS)} UTC für {n_ok} von {n_pools} Coins.", "",
         f"Regel: Kauf, wenn ein Coin in {p['bars']} Stunden mindestens {int(p['drop']*100)} % gefallen ist. "
         f"Verkauf bei +{int(p['tp']*100)} %, -{int(p['sl']*100)} % oder nach {p['max_bars']} Stunden. "
         f"Kosten von {int(p['cost']*100)} % pro Trade sind eingerechnet.", "",
         "| Kennzahl | Wert |", "|---|---|",
         f"| Abgeschlossene Trades | {len(closed)} |",
         f"| Gewinner | {len(wins)} ({100*len(wins)/len(closed):.0f} %) |" if closed else "| Gewinner | – |",
         f"| Ergebnis pro Trade (Schnitt) | {tot/len(closed):+.2f} % |" if closed else "| Ergebnis pro Trade (Schnitt) | – |",
         f"| Summe bei {p['stake_usd']:.0f} $ Einsatz pro Trade | {tot/100*p['stake_usd']:+.2f} $ |",
         f"| Verschiedene Coins | {len({t['coin'] for t in closed})} |",
         f"| Offene Positionen | {len(opened)} |", "",
         "Aussagekräftig wird das erst ab etwa 30 bis 50 Trades aus vielen verschiedenen Coins.", "",
         "## Offene Positionen", "", "| Coin | Kauf (UTC) | Rückgang beim Signal | Stand seit Kauf |", "|---|---|---|---|"]
    L += [f"| {t['coin']} | {fmt(t['entry_ts'])} | {t['drop_pct']} % | {100*(t['last']/t['entry']-1):+.1f} % |" for t in opened] or ["| – | – | – | – |"]
    L += ["", "## Letzte 30 Trades", "", "| Coin | Kauf (UTC) | Verkauf (UTC) | Grund | Ergebnis |", "|---|---|---|---|---|"]
    L += [f"| {t['coin']} | {fmt(t['entry_ts'])} | {fmt(t['exit_ts'])} | {t['reason']} | {t['pnl_pct']:+.2f} % |" for t in closed[-30:][::-1]] or ["| – | – | – | – | – |"]
    open(path, "w").write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "universe.json"))
    ap.add_argument("--state-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "state"))
    a = ap.parse_args()
    universe = json.load(open(a.universe))
    os.makedirs(a.state_dir, exist_ok=True)
    now = time.time()
    limit = int(min(1000, max(40, (now - START_TS) / H + PARAMS["bars"] + 6)))
    closed, opened, ok = [], [], 0
    for pool, info in universe.items():
        c = fetch_candles(pool, limit)
        if not c:
            continue
        ok += 1
        cl, op = replay(c, START_TS, now)
        closed += [dict(t, coin=info["name"], pool=pool) for t in cl]
        if op:
            opened.append(dict(op, coin=info["name"], pool=pool))
    if ok < len(universe) * 0.8:
        raise SystemExit(f"Nur {ok} von {len(universe)} Coins erhalten, Stand wird nicht überschrieben.")
    closed.sort(key=lambda t: t["exit_ts"])
    with open(os.path.join(a.state_dir, "trades.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["coin", "pool", "kauf_utc", "verkauf_utc", "kaufkurs", "verkaufskurs", "grund", "ergebnis_pct"])
        for t in closed:
            w.writerow([t["coin"], t["pool"], fmt(t["entry_ts"]), fmt(t["exit_ts"]), t["entry"], t["exit"], t["reason"], t["pnl_pct"]])
    old = os.path.join(a.state_dir, "state.json")
    if os.path.exists(old):
        os.remove(old)
    write_status(os.path.join(a.state_dir, "STATUS.md"), now, closed, opened, len(universe), ok)
    print(f"Coins: {ok}/{len(universe)}, abgeschlossen: {len(closed)}, offen: {len(opened)}, Summe: {sum(t['pnl_pct'] for t in closed):+.1f} %")


if __name__ == "__main__":
    main()
