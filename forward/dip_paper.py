#!/usr/bin/env python3
"""Vorwärtstest im Paper-Modus: Rücksetzer bei etablierten Solana-Coins kaufen.

Es wird kein echtes Geld bewegt und keine Wallet benutzt. Das Skript liest nur
öffentliche Kurse (GeckoTerminal), führt ein Papier-Depot und schreibt den Stand
in einen State-Ordner. Regel (wie im Backtest):
  Kauf, wenn ein Coin in 4 Stunden mindestens 25 % gefallen ist.
  Verkauf bei +15 % (Ziel), -20 % (Stop) oder nach 24 Stunden.
"""
import argparse, csv, datetime as dt, json, os, time, urllib.error, urllib.request

API = "https://api.geckoterminal.com/api/v2/networks/solana"
PARAMS = dict(drop=0.25, window_h=4, tp=0.15, sl=0.20, max_hold_h=24, cost=0.02,
              stake_usd=10.0, max_open=10, min_reserve_usd=50000, history_h=30)


def get(url, tries=15):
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


def fetch_prices(pools):
    """{pool: (preis_usd, liquiditaet_usd)} über den Sammel-Endpunkt (30 Pools pro Abruf)."""
    out = {}
    pools = list(pools)
    for i in range(0, len(pools), 30):
        d = get(f"{API}/pools/multi/" + ",".join(pools[i:i + 30]))
        for p in (d or {}).get("data", []):
            a = p["attributes"]
            try:
                out[a["address"]] = (float(a["base_token_price_usd"]), float(a.get("reserve_in_usd") or 0))
            except (TypeError, ValueError):
                continue
    return out


def fetch_candles(pool, limit=6):
    d = get(f"{API}/pools/{pool}/ohlcv/hour?aggregate=1&limit={limit}&currency=usd&token=base")
    return sorted(((d or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))


def ref_price(hist, now, window_h):
    """Eigener gespeicherter Kurs von vor window_h Stunden (Toleranz 3,5 bis 5 Stunden bei 4 h)."""
    target = now - window_h * 3600
    cands = [(abs(ts - target), px) for ts, px in hist if -3600 <= ts - target <= 1800]
    return min(cands)[1] if cands else None


def step(state, prices, now, params=PARAMS, candles=None):
    """Reine Logik ohne Netz. Verändert state und gibt die Ereignisse zurück."""
    p = params
    events = []
    candles = candles or {}
    # 1) offene Positionen prüfen
    for pool, pos in list(state["open"].items()):
        stop, target = pos["entry"] * (1 - p["sl"]), pos["entry"] * (1 + p["tp"])
        exit_px = reason = None
        for k in candles.get(pool, []):
            ts, o, h, l = k[0], k[1], k[2], k[3]
            if ts < pos["entry_ts"] or ts <= pos.get("last_candle_ts", 0):
                continue
            if l <= stop:
                exit_px, reason = min(o, stop), "stop"
                break
            if h >= target:
                exit_px, reason = target, "ziel"
                break
            if ts + 3600 <= now:
                pos["last_candle_ts"] = ts
        px = prices.get(pool, (None, None))[0]
        if exit_px is None and px is not None:
            if px <= stop:
                exit_px, reason = px, "stop"
            elif px >= target:
                exit_px, reason = px, "ziel"
            elif now - pos["entry_ts"] >= p["max_hold_h"] * 3600:
                exit_px, reason = px, "zeit"
        if exit_px is not None:
            pnl = exit_px / pos["entry"] - 1 - p["cost"]
            trade = dict(pos, pool=pool, exit=exit_px, exit_ts=now, reason=reason, pnl_pct=round(100 * pnl, 2))
            state["closed"].append(trade)
            del state["open"][pool]
            events.append(("verkauf", trade))
    # 2) neue Einstiege
    cands = []
    for pool, (px, reserve) in prices.items():
        if pool in state["open"] or reserve < p["min_reserve_usd"] or px <= 0:
            continue
        ref = ref_price(state["hist"].get(pool, []), now, p["window_h"])
        if ref and px <= ref * (1 - p["drop"]):
            cands.append((reserve, pool, px, ref))
    closed_now = {t["pool"] for kind, t in events if kind == "verkauf"}
    for reserve, pool, px, ref in sorted(cands, reverse=True):
        if len(state["open"]) >= p["max_open"] or pool in closed_now:
            continue
        pos = dict(entry=px, entry_ts=now, ref=ref, drop_pct=round(100 * (px / ref - 1), 1), reserve=round(reserve))
        state["open"][pool] = pos
        events.append(("kauf", dict(pos, pool=pool)))
    # 3) Kursverlauf fortschreiben
    cut = now - p["history_h"] * 3600
    for pool, (px, _) in prices.items():
        h = state["hist"].setdefault(pool, [])
        h.append([now, px])
        state["hist"][pool] = [x for x in h if x[0] >= cut]
    state["runs"] = state.get("runs", 0) + 1
    state["last_run"] = now
    return events


def fmt(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%d.%m. %H:%M")


def write_status(path, state, universe, params=PARAMS):
    cl = state["closed"]
    wins = [t for t in cl if t["pnl_pct"] > 0]
    tot = sum(t["pnl_pct"] for t in cl)
    name = lambda pool: universe.get(pool, {}).get("name", pool[:8])
    L = ["# Vorwärtstest Rücksetzer (Paper, kein echtes Geld)", "",
         f"Stand: {fmt(state['last_run'])} UTC, Läufe: {state['runs']}, gestartet: {fmt(state['started'])} UTC", "",
         f"Regel: Kauf bei -{int(params['drop']*100)} % in {params['window_h']} h, Verkauf bei +{int(params['tp']*100)} %, "
         f"-{int(params['sl']*100)} % oder nach {params['max_hold_h']} h. Kosten {int(params['cost']*100)} % pro Trade eingerechnet.", "",
         "| Kennzahl | Wert |", "|---|---|",
         f"| Abgeschlossene Trades | {len(cl)} |",
         f"| Gewinner | {len(wins)} ({100*len(wins)/len(cl):.0f} %) |" if cl else "| Gewinner | – |",
         f"| Ergebnis pro Trade (Schnitt) | {tot/len(cl):+.2f} % |" if cl else "| Ergebnis pro Trade (Schnitt) | – |",
         f"| Summe bei {params['stake_usd']:.0f} $ Einsatz pro Trade | {tot/100*params['stake_usd']:+.2f} $ |",
         f"| Offene Positionen | {len(state['open'])} |", "",
         "## Offene Positionen", "", "| Coin | Kauf | Rückgang beim Kauf |", "|---|---|---|"]
    L += [f"| {name(pool)} | {fmt(pos['entry_ts'])} | {pos['drop_pct']} % |" for pool, pos in state["open"].items()] or ["| – | – | – |"]
    L += ["", "## Letzte 20 Trades", "", "| Coin | Kauf | Verkauf | Grund | Ergebnis |", "|---|---|---|---|---|"]
    L += [f"| {name(t['pool'])} | {fmt(t['entry_ts'])} | {fmt(t['exit_ts'])} | {t['reason']} | {t['pnl_pct']:+.2f} % |" for t in cl[-20:][::-1]] or ["| – | – | – | – | – |"]
    open(path, "w").write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default=os.path.join(os.path.dirname(__file__), "universe.json"))
    ap.add_argument("--state-dir", default=os.path.join(os.path.dirname(__file__), "state"))
    a = ap.parse_args()
    universe = json.load(open(a.universe))
    os.makedirs(a.state_dir, exist_ok=True)
    sp = os.path.join(a.state_dir, "state.json")
    now = time.time()
    state = json.load(open(sp)) if os.path.exists(sp) else dict(hist={}, open={}, closed=[], runs=0, started=now)
    prices = fetch_prices(universe)
    if not prices:
        raise SystemExit("Keine Kurse erhalten, Lauf übersprungen.")
    candles = {pool: fetch_candles(pool) for pool in state["open"]}
    events = step(state, prices, now, PARAMS, candles)
    json.dump(state, open(sp, "w"))
    tp = os.path.join(a.state_dir, "trades.csv")
    new = not os.path.exists(tp)
    with open(tp, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["coin", "pool", "kauf_utc", "verkauf_utc", "kaufkurs", "verkaufskurs", "grund", "ergebnis_pct"])
        for kind, t in events:
            if kind == "verkauf":
                w.writerow([universe.get(t["pool"], {}).get("name", ""), t["pool"], fmt(t["entry_ts"]), fmt(t["exit_ts"]), t["entry"], t["exit"], t["reason"], t["pnl_pct"]])
    write_status(os.path.join(a.state_dir, "STATUS.md"), state, universe)
    print(f"Kurse: {len(prices)}, Ereignisse: {[(k, universe.get(t['pool'], {}).get('name')) for k, t in events]}, offen: {len(state['open'])}, geschlossen: {len(state['closed'])}")


if __name__ == "__main__":
    main()
