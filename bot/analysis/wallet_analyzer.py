"""Analysiert die öffentliche On-Chain-Historie einer Solana-Wallet (z. B. motioncat, theo).

Datenquelle: Helius Enhanced Transactions API (kostenloser Key auf helius.dev).
Ergebnis: wie früh die Wallet einsteigt (Market Cap), wie groß die Einsätze sind,
wie oft sie nachkauft / gestaffelt verkauft, wie lange sie hält, Trefferquote und PnL
– plus Vorschläge für die Bot-Parameter.

Hinweis: Market Cap wird aus dem Ausführungspreis × 1 Mrd. Supply geschätzt
(stimmt für pump.fun- und ähnliche Launchpad-Tokens, nicht für alle Tokens)."""
from __future__ import annotations

import json
import statistics as st
import time
from collections import defaultdict

import httpx

WSOL = "So11111111111111111111111111111111111111112"
STABLES = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
SUPPLY = 1_000_000_000


def fetch_swaps(address: str, api_key: str, max_tx: int = 5000) -> list[dict]:
    url = f"https://api.helius.xyz/v0/addresses/{address}/transactions"
    out, before = [], None
    with httpx.Client(timeout=30) as c:
        while len(out) < max_tx:
            params = {"api-key": api_key, "limit": 100}
            if before:
                params["before"] = before
            r = c.get(url, params=params)
            if r.status_code == 429:
                time.sleep(2)
                continue
            r.raise_for_status()
            page = r.json()
            if not page:
                break
            out.extend(page)
            before = page[-1]["signature"]
            print(f"  {len(out)} Transaktionen geladen …", end="\r")
    print()
    return out


def to_fills(address: str, txs: list[dict]) -> list[dict]:
    """Wandelt Roh-Transaktionen in Käufe/Verkäufe (Token gegen SOL) um."""
    fills = []
    for tx in txs:
        if tx.get("transactionError"):
            continue
        sol = 0.0
        # Bevorzugt echte Kontostandsänderungen (tokenBalanceChanges). Die Transfer-Liste zählt
        # SOL doppelt, wenn der Swap über ein kurzlebiges WSOL-Konto läuft: einmal als
        # nativeBalanceChange und noch einmal als WSOL-Transfer.
        tokens = defaultdict(float)
        have_balances = False
        for a in tx.get("accountData", []):
            if a.get("account") == address:
                sol += a.get("nativeBalanceChange", 0) / 1e9
            for c in a.get("tokenBalanceChanges") or []:
                if c.get("userAccount") != address:
                    continue
                raw = c.get("rawTokenAmount") or {}
                have_balances = True
                tokens[c.get("mint")] += int(raw.get("tokenAmount") or 0) / 10 ** int(raw.get("decimals") or 0)
        if not have_balances:
            for t in tx.get("tokenTransfers", []):
                amt = float(t.get("tokenAmount") or 0)
                m = t.get("mint")
                if t.get("toUserAccount") == address:
                    tokens[m] += amt
                if t.get("fromUserAccount") == address:
                    tokens[m] -= amt
        sol += tokens.pop(WSOL, 0.0)
        for s in STABLES:
            tokens.pop(s, None)
        moved = {m: v for m, v in tokens.items() if abs(v) > 0}
        if len(moved) != 1:
            continue
        mint, qty = next(iter(moved.items()))
        if qty > 0 and sol < 0:
            side = "buy"
        elif qty < 0 and sol > 0:
            side = "sell"
        else:
            continue
        sol_abs, q = abs(sol), abs(qty)
        fills.append({"ts": tx["timestamp"], "mint": mint, "side": side, "sol": sol_abs, "tokens": q,
                      "mcap_sol": sol_abs / q * SUPPLY, "sig": tx["signature"]})
    return sorted(fills, key=lambda f: f["ts"])


def per_token(fills: list[dict]) -> list[dict]:
    g = defaultdict(list)
    for f in fills:
        g[f["mint"]].append(f)
    rows = []
    for mint, fs in g.items():
        buys = [f for f in fs if f["side"] == "buy"]
        sells = [f for f in fs if f["side"] == "sell"]
        if not buys:
            continue
        sol_in, sol_out = sum(f["sol"] for f in buys), sum(f["sol"] for f in sells)
        tok_in, tok_out = sum(f["tokens"] for f in buys), sum(f["tokens"] for f in sells)
        rows.append({
            "mint": mint,
            "buys": len(buys), "sells": len(sells),
            "sol_in": sol_in, "sol_out": sol_out, "pnl_sol": sol_out - sol_in,
            "first_entry_mcap_sol": buys[0]["mcap_sol"],
            "avg_entry_mcap_sol": sol_in / tok_in * SUPPLY,
            "avg_exit_mcap_sol": (sol_out / tok_out * SUPPLY) if tok_out else None,
            "hold_s": (sells[-1]["ts"] - buys[0]["ts"]) if sells else None,
            "closed": tok_out >= tok_in * 0.95,
            "first_ts": buys[0]["ts"],
        })
    return rows


def _q(vals, p):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    return vals[min(len(vals) - 1, int(p * len(vals)))]


def summarize(address: str, fills: list[dict], rows: list[dict], sol_usd: float) -> dict:
    closed = [r for r in rows if r["closed"]]
    wins = [r for r in closed if r["pnl_sol"] > 0]
    days = max(1.0, (fills[-1]["ts"] - fills[0]["ts"]) / 86400) if fills else 1.0
    gains = [(r["avg_exit_mcap_sol"] / r["avg_entry_mcap_sol"] - 1) * 100 for r in closed if r["avg_exit_mcap_sol"]]
    entry_usd = [r["first_entry_mcap_sol"] * sol_usd for r in rows]
    buckets = {"< $10K": 0, "$10K–100K": 0, "$100K–1M": 0, "> $1M": 0}
    for v in entry_usd:
        k = "< $10K" if v < 1e4 else "$10K–100K" if v < 1e5 else "$100K–1M" if v < 1e6 else "> $1M"
        buckets[k] += 1
    hold = [r["hold_s"] for r in closed]
    # Entwicklung über die Zeit: hat die Wallet anfangs verloren und sich dann verbessert?
    import datetime as dt
    monthly = {}
    for r in closed:
        m = dt.datetime.fromtimestamp(r["first_ts"], dt.timezone.utc).strftime("%Y-%m")
        b = monthly.setdefault(m, {"trades": 0, "pnl_sol": 0.0, "wins": 0})
        b["trades"] += 1
        b["pnl_sol"] = round(b["pnl_sol"] + r["pnl_sol"], 3)
        b["wins"] += r["pnl_sol"] > 0
    return {
        "wallet": address,
        "zeitraum_tage": round(days, 1),
        "swaps": len(fills),
        "tokens_gehandelt": len(rows),
        "trades_pro_tag": round(len(fills) / days, 1),
        "trefferquote_pct": round(100 * len(wins) / len(closed), 1) if closed else None,
        "realisierter_pnl_sol": round(sum(r["pnl_sol"] for r in closed), 2),
        "pnl_ohne_top5_sol": round(sum(sorted(r["pnl_sol"] for r in closed)[:-5]), 2) if len(closed) > 5 else None,
        "einsatz_sol_median": _q([r["sol_in"] for r in rows], 0.5),
        "einsatz_sol_p90": _q([r["sol_in"] for r in rows], 0.9),
        "einstieg_mcap_usd_median": _q(entry_usd, 0.5),
        "einstieg_mcap_verteilung": buckets,
        "kaeufe_pro_token_median": _q([r["buys"] for r in rows], 0.5),
        "verkaeufe_pro_token_median": _q([r["sells"] for r in rows], 0.5),
        "haltedauer_min_median": round(_q(hold, 0.5) / 60, 1) if hold else None,
        "haltedauer_min_p90": round(_q(hold, 0.9) / 60, 1) if hold else None,
        "gewinn_pct_median": _q(gains, 0.5),
        "gewinn_pct_p25": _q(gains, 0.25),
        "gewinn_pct_p75": _q(gains, 0.75),
        "verlauf_pro_monat": dict(sorted(monthly.items())),
    }


def suggest_params(s: dict, sol_usd: float) -> dict:
    """Leitet grobe Bot-Parameter aus dem Verhalten der Wallet ab (Ausgangspunkt, nicht Wahrheit)."""
    sug = {}
    if s["einstieg_mcap_usd_median"]:
        mc = s["einstieg_mcap_usd_median"] / sol_usd
        sug["strategie"] = "sniper" if s["einstieg_mcap_usd_median"] < 1e5 else "momentum"
        sug["max_entry_mcap_sol"] = round(mc * 1.5, 1)
    if s["gewinn_pct_p25"] is not None and s["gewinn_pct_p75"] is not None:
        sug["take_profits"] = [
            {"gain_pct": round(max(3, s["gewinn_pct_p25"]), 1), "sell_pct": 34},
            {"gain_pct": round(max(5, s["gewinn_pct_median"]), 1), "sell_pct": 33},
            {"gain_pct": round(max(8, s["gewinn_pct_p75"]), 1), "sell_pct": 100},
        ]
    if s["haltedauer_min_p90"]:
        sug["max_hold_minutes"] = round(s["haltedauer_min_p90"])
    return sug


def analyze(address: str, api_key: str | None, sol_usd: float = 160.0, max_tx: int = 50000,
            out_dir: str = "reports") -> dict:
    import os
    os.makedirs(out_dir, exist_ok=True)
    print(f"Lade Historie von {address} …")
    if api_key:
        txs = fetch_swaps(address, api_key, max_tx)
    else:
        from bot.analysis.rpc_fetch import fetch_signatures, fetch_transactions
        sigs = fetch_signatures(address, max_tx)
        print(f"  {len(sigs)} Signaturen, {sum(1 for x in sigs if x.get('err'))} davon fehlgeschlagen")
        txs = fetch_transactions(address, sigs)
    fills = to_fills(address, txs)
    rows = per_token(fills)
    s = summarize(address, fills, rows, sol_usd)
    s["transaktionen_geladen"] = len(txs)
    s["fehlgeschlagene_tx_anteil_pct"] = round(100 * sum(1 for t in txs if t.get("transactionError")) / max(1, len(txs)), 1)
    s["parameter_vorschlag"] = suggest_params(s, sol_usd)
    with open(f"{out_dir}/{address[:8]}_summary.json", "w") as f:
        json.dump(s, f, indent=2, ensure_ascii=False)
    with open(f"{out_dir}/{address[:8]}_tokens.json", "w") as f:
        json.dump(rows, f, indent=1)
    return s
