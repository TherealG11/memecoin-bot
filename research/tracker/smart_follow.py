"""Test: bringt ein "Smart-Money"-Signal wie bei GMGN / dydt.ai / Axiom einen Vorteil nach Gebuehren?

Idee der Tracker: Wallets mit hohem Gewinn in der Vergangenheit werden als "Smart Money"
markiert. Kauft so eine Wallet (oder mehrere), kommt ein Signal.

Wir bauen das ehrlich nach:
  1. Trainingszeit: Gewinn jeder Wallet pro Coin berechnen (SOL raus - SOL rein + Restbestand
     zum letzten Preis). Smart Money = Wallets mit >= MIN_COINS Coins, Trefferquote >= MIN_WIN
     und Top-Gewinn.
  2. Testzeit (spaeter, nie gesehen): Kauft eine Smart-Wallet, kaufen wir LAG Sekunden spaeter
     zum dann aktuellen Preis. Gebuehr FEE pro Seite (GMGN ~0,8 %) plus Slippage.
  3. Ausstiege: (a) wie die Wallet (wenn sie verkauft), (b) +15 % / -5 %, (c) +50 % / -20 %,
     jeweils mit Zeitlimit.
Aufruf: python3 smart_follow.py <data-dir>
"""
import json, glob, os, sys, collections, statistics as st

DATA = sys.argv[1] if len(sys.argv) > 1 else "../../data"
SPLIT_TS = 1794470000          # Tag 1 (11.11.) = Training, Tag 2 + Nacht = Test
FEE = 0.008                    # pro Seite
SLIP = 0.01                    # pro Seite, eher optimistisch auf pump.fun
LAGS = [1, 3, 10]
TLIMIT = 1800

def load():
    ev = []
    for f in sorted(glob.glob(os.path.join(DATA, "events_*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("kind") not in ("buy", "sell") or not d.get("trader"):
                    continue
                if d["token_amount"] <= 0 or d["sol_amount"] <= 0:
                    continue
                ev.append((d["ts"], d["mint"], d["trader"], d["kind"] == "buy",
                           d["sol_amount"], d["token_amount"], d["sol_amount"] / d["token_amount"]))
    ev.sort()
    return ev

def wallet_pnl(ev):
    pos = collections.defaultdict(lambda: [0.0, 0.0, 0.0])   # (w,m) -> sol_in, sol_out, tokens
    last = {}
    for ts, m, w, buy, sol, tok, px in ev:
        p = pos[(w, m)]
        if buy:
            p[0] += sol; p[2] += tok
        else:
            p[1] += sol; p[2] -= tok
        last[m] = px
    per = collections.defaultdict(list)
    for (w, m), (si, so, tk) in pos.items():
        if si <= 0:
            continue
        val = so + max(tk, 0) * last.get(m, 0) - si
        per[w].append((val, si))
    return per

def pick_smart(per, min_coins, min_win, top):
    rows = []
    for w, lst in per.items():
        if len(lst) < min_coins:
            continue
        wins = sum(1 for v, _ in lst if v > 0) / len(lst)
        tot = sum(v for v, _ in lst)
        if wins >= min_win and tot > 0:
            rows.append((tot, w, len(lst), wins))
    rows.sort(reverse=True)
    return {w for _, w, _, _ in rows[:top]}, rows[:top]

def simulate(test, smart, lag, exit_mode, min_cluster=1, cluster_win=120):
    by_mint = collections.defaultdict(list)
    for e in test:
        by_mint[e[1]].append(e)
    res = []
    for m, trades in by_mint.items():
        buyers = []          # (ts, wallet)
        done = False
        for i, (ts, _, w, buy, sol, tok, px) in enumerate(trades):
            if done:
                break
            if not (buy and w in smart):
                continue
            buyers = [(t, x) for t, x in buyers if ts - t <= cluster_win and x != w] + [(ts, w)]
            if len({x for _, x in buyers}) < min_cluster:
                continue
            # Einstieg: erster Trade nach ts+lag
            j = i + 1
            while j < len(trades) and trades[j][0] < ts + lag:
                j += 1
            if j >= len(trades):
                done = True; break
            entry = trades[j][6]
            t0 = trades[j][0]
            signal_wallets = {x for _, x in buyers}
            exit_px = None
            for k in range(j, len(trades)):
                tk, _, wk, bk, _, _, pk = trades[k]
                r = pk / entry - 1
                if tk - t0 > TLIMIT:
                    exit_px = pk; break
                if exit_mode == "copy":
                    if (not bk) and wk in signal_wallets:
                        exit_px = pk; break
                else:
                    tp, sl = exit_mode
                    if r >= tp: exit_px = entry * (1 + tp); break
                    if r <= -sl: exit_px = pk; break   # Stop wird zum echten Preis gefuellt
            if exit_px is None:
                exit_px = trades[-1][6]   # Ende der Daten: zum letzten Preis
            gross = exit_px / entry - 1
            net = (1 + gross) * (1 - FEE - SLIP) * (1 - FEE - SLIP) - 1
            res.append((gross, net))
            done = True      # pro Coin nur ein Trade
    return res

def summary(res):
    if not res:
        return "0 Trades"
    net = [n for _, n in res]
    g = [x for x, _ in res]
    return (f"{len(res):4d} Trades | Treffer netto {sum(n > 0 for n in net) / len(net) * 100:5.1f}% | "
            f"Mittel brutto {st.mean(g) * 100:+6.1f}% | netto {st.mean(net) * 100:+6.1f}% | "
            f"Median netto {st.median(net) * 100:+6.1f}%")

def main():
    ev = load()
    train = [e for e in ev if e[0] < SPLIT_TS]
    test = [e for e in ev if e[0] >= SPLIT_TS]
    print(f"Trades gesamt {len(ev)}, Training {len(train)}, Test {len(test)}")
    per = wallet_pnl(train)
    test_wallets = {e[2] for e in test}
    for min_coins, min_win, top in [(3, 0.5, 50), (5, 0.5, 100), (10, 0.4, 100), (3, 0.6, 300)]:
        smart, rows = pick_smart(per, min_coins, min_win, top)
        active = smart & test_wallets
        print(f"\n=== Smart Money: >= {min_coins} Coins, Trefferquote >= {min_win:.0%}, Top {top} "
              f"-> {len(smart)} Wallets, davon {len(active)} im Testzeitraum aktiv")
        if rows:
            print(f"    Trainingsgewinn der Gruppe: {sum(r[0] for r in rows):.1f} SOL")
        for cl in (1, 2, 3):
            for lag in LAGS:
                for mode in ("copy", (0.15, 0.05), (0.5, 0.2)):
                    r = simulate(test, smart, lag, mode, min_cluster=cl)
                    name = "wie Wallet" if mode == "copy" else f"+{mode[0]:.0%}/-{mode[1]:.0%}"
                    print(f"  {cl} Wallet(s), {lag:2d}s spaeter, {name:11s}: {summary(r)}")
    # Kontrolle: haelt "Smart Money" seine Form? Gewinn derselben Wallets im Testzeitraum
    per_t = wallet_pnl(test)
    smart, _ = pick_smart(per, 5, 0.5, 100)
    vals = [sum(v for v, _ in per_t[w]) for w in smart if w in per_t]
    if vals:
        print(f"\nKontrolle: dieselben 100 Smart-Wallets im Test: {sum(v > 0 for v in vals)}/{len(vals)} "
              f"im Plus, Summe {sum(vals):+.1f} SOL (vor Gebuehren, ihre eigenen Trades)")

if __name__ == "__main__":
    main()
