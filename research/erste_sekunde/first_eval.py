"""Auswertung des Paper-Tests "Erste-Sekunde-Scalp" aus den Mitschnitten von first_live.py.

Für jeden Launch wird nachgerechnet, zu welchem Preis ein eigener Kauf in einem bestimmten Block
gelandet wäre und was ein Verkauf ein paar Sekunden später gebracht hätte. Gerechnet wird direkt
auf der pump.fun-Bonding-Curve (konstantes Produkt) mit den echten Reserven aus den Trade-Events,
also inklusive der eigenen Preiswirkung. Gebühr 1,25 % pro Seite (0,95 % Protokoll + 0,30 % Creator,
so wie in den Trade-Events gemessen), dazu feste Kosten pro Transaktion (Priority Fee / Tip).

Innerhalb eines Blocks ist die Reihenfolge unbekannt. Deshalb gibt es zwei Grenzen:
  gut:      eigener Kauf als erster im Block, eigener Verkauf als erster im Block
  schlecht: eigener Kauf als letzter im Block, eigener Verkauf als letzter im Block

Aufruf: python3 first_eval.py <ordner> [<ordner> ...]
"""
import bisect
import json
import math
import os
import random
import statistics as st
import sys

FEE = 0.0125
V0SOL, V0TOK = 30_000_000_000, 1_073_000_000_000_000
K0 = V0SOL * V0TOK
SKIPPED = [0]
WINDOW = 120.0


def load(dirs):
    launches, slots = [], []
    for d in dirs:
        S = [json.loads(l) for l in open(os.path.join(d, "slots.jsonl")) if l.strip()]
        slots += S
        end = max(t for _, t in S)
        for l in open(os.path.join(d, "launches.jsonl")):
            L = json.loads(l)
            if L["crecv"] <= end - WINDOW:          # nur Launches mit vollem 2-Minuten-Fenster
                L["tr"].sort(key=lambda x: (x[0], x[2]))
                # Nur normale SOL-Kurven: jedes Trade-Event muss auf der Standardkurve liegen
                # (virtuelle Reserven-Produkt = 30 SOL x 1,073 Mrd. Token). Viele neue Coins laufen
                # auf anderen Kurven (z. B. in einem anderen Token notiert), dort stimmen SOL-Preise nicht.
                if all(abs(x[7] * x[8] / K0 - 1) < 0.001 for x in L["tr"]):
                    launches.append(L)
                else:
                    SKIPPED[0] += 1
    slots.sort(key=lambda x: x[1])
    return launches, slots


class SlotClock:
    """Welcher Slot war zur Zeit t schon als 'processed' bei uns angekommen?"""

    def __init__(self, slots):
        self.t = [t for _, t in slots]
        self.s = []
        m = 0
        for s, _ in slots:
            m = max(m, s)
            self.s.append(m)
        if len(self.t) > 1:
            span = self.s[-1] - self.s[0]
            self.slot_time = (self.t[-1] - self.t[0]) / span if span else 0.4
        else:
            self.slot_time = 0.4

    def seen_at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.s[i] if i >= 0 else None


def state(tr, slot, first_in_slot):
    """Reserven direkt vor (first_in_slot) bzw. nach (sonst) allen Trades im Slot."""
    vsol, vtok = V0SOL, V0TOK
    for x in tr:
        if x[0] < slot or (x[0] == slot and not first_in_slot):
            vsol, vtok = x[7], x[8]
        else:
            break
    return vsol, vtok


def buy(vsol, vtok, sol):
    b = sol * (1 - FEE) * 1e9
    k = vsol * vtok
    return vtok - k / (vsol + b)


def sell(vsol, vtok, tok):
    k = vsol * vtok
    return (vsol - k / (vtok + tok)) / 1e9 * (1 - FEE)


def simulate(L, clk, entry, exit_rule, stake, good):
    """entry: ('slot', k) = fester Block nach dem Launch, ('react', delay_s, extra_slots) = eigene Reaktion.
    exit_rule: ('time', sekunden) oder ('tpsl', tp, sl, max_s, delay_s)."""
    tr, cs = L["tr"], L["cslot"]
    st_ = clk.slot_time
    if entry[0] == "slot":
        es = cs + entry[1]
    else:
        seen = clk.seen_at(L["crecv"] + entry[1])
        if seen is None:
            return None
        es = max(seen, cs) + 1 + entry[2]
    vs, vt = state(tr, es, good)
    if vs / vt * 1e6 >= 395:           # Kurve fast voll, kein Einstieg
        return None
    tok = buy(vs, vt, stake)
    p_in = stake / tok
    if exit_rule[0] == "time":
        xs = es + max(1, round(exit_rule[1] / st_))
    else:
        _, tp, sl, max_s, d = exit_rule
        xs = es + max(1, round(max_s / st_))
        for x in tr:
            if x[0] <= es:
                continue
            if x[0] >= xs:
                break
            p = x[7] / x[8]
            ref = vs / vt
            if p >= ref * (1 + tp) or p <= ref * (1 - sl):
                seen = clk.seen_at(x[1] + d)
                xs = max(seen if seen else x[0], x[0]) + 1
                break
    vs2, vt2 = state(tr, xs, good)
    out = sell(vs2, vt2, tok)
    return dict(slot_in=es - cs, ret=out / stake - 1, out=out)


def summarize(rows, stake, tip):
    if not rows:
        return None
    pnl = [r["out"] - stake - 2 * tip for r in rows]
    pct = [p / stake for p in pnl]
    random.seed(7)
    bs = sorted(st.mean(random.choices(pct, k=len(pct))) for _ in range(400))
    return dict(n=len(pct), mean=st.mean(pct), med=st.median(pct), win=sum(p > 0 for p in pct) / len(pct),
                total=sum(pnl), lo=bs[10], hi=bs[389])


def main(dirs):
    launches, slots = load(dirs)
    clk = SlotClock(slots)
    print(f"Launches mit vollem Fenster auf der normalen SOL-Kurve: {len(launches)} (aussortiert, andere Kurvenart: {SKIPPED[0]}), Slotdauer {clk.slot_time:.3f} s")
    # 1) Wie spät sehen wir den Launch?
    lag = [clk.seen_at(L["crecv"]) - L["cslot"] for L in launches if clk.seen_at(L["crecv"]) is not None]
    lag.sort()
    q = lambda v: [v[int(p * (len(v) - 1))] for p in (0.1, 0.5, 0.9)]
    print("Unser Rückstand beim Erkennen (Slots, 10/50/90 %):", q(lag))
    for d, extra in ((0.05, 0), (0.2, 0), (0.2, 1)):
        offs = sorted(max(clk.seen_at(L["crecv"] + d), L["cslot"]) + 1 + extra - L["cslot"] for L in launches)
        print(f"  Landeblock nach Launch bei {d}s Sendezeit +{extra}: {q(offs)}")
    # 2) Wer kauft in den ersten Blöcken, und wer verdient?
    groups = ["Dev", "Block 0", "Block 1-5", "Block 6-25", "später"]
    agg = {g: dict(pnl=0.0, cost=0.0, wallets=0, quick=0) for g in groups}
    n_slot0 = []
    for L in launches:
        cs, cr = L["cslot"], L["creator"]
        n_slot0.append(sum(1 for x in L["tr"] if x[0] == cs and x[3] == 1 and x[4] != cr))
        first, flow, held, cost, first_t, first_sell_t = {}, {}, {}, {}, {}, {}
        for x in L["tr"]:
            u = x[4]
            if u not in first:
                first[u], first_t[u] = x[0] - cs, x[1]
            if x[3] == 1:
                flow[u] = flow.get(u, 0.0) - x[5]
                cost[u] = cost.get(u, 0.0) + x[5]
                held[u] = held.get(u, 0.0) + x[6]
            else:
                flow[u] = flow.get(u, 0.0) + x[5]
                held[u] = held.get(u, 0.0) - x[6]
                first_sell_t.setdefault(u, x[1])
        vs_end, vt_end = (L["tr"][-1][7], L["tr"][-1][8]) if L["tr"] else (V0SOL, V0TOK)
        # Restbestände werden anteilig mit dem bewertet, was die Kurve auszahlen würde, wenn alle
        # gleichzeitig verkaufen (SOL in der Kurve). So ist die Rechnung ein Nullsummenspiel vor Gebühren.
        pool_sol = max(vs_end - V0SOL, 0) / 1e9
        total_held = sum(max(h, 0.0) for h in held.values())
        for u, f in flow.items():
            if u == cr:
                g = "Dev"
            else:
                o = first[u]
                g = "Block 0" if o == 0 else "Block 1-5" if o <= 5 else "Block 6-25" if o <= 25 else "später"
            rest = max(held.get(u, 0.0), 0.0)
            value = pool_sol * rest / total_held if total_held > 0 else 0.0
            a = agg[g]
            a["pnl"] += f + value
            a["cost"] += cost.get(u, 0.0)
            if cost.get(u, 0.0) > 0:
                a["wallets"] += 1
                if u in first_sell_t and first_sell_t[u] - first_t[u] <= 10:
                    a["quick"] += 1
    n_slot0.sort()
    print("Fremde Käufer im Launch-Block (10/50/90 %):", q(n_slot0),
          f"; Anteil Launches mit mind. 1: {sum(1 for x in n_slot0 if x) / len(n_slot0):.0%}")
    print("Ergebnis nach Gruppe in den ersten 2 Minuten (Restbestand anteilig an der SOL in der Kurve bewertet, ohne Gebühren):")
    for g in groups:
        a = agg[g]
        if a["wallets"]:
            print(f"  {g:10s} Käufer {a['wallets']:6d}  eingesetzt {a['cost']:9.1f} SOL  Ergebnis {a['pnl']:+8.1f} SOL "
                  f"({100 * a['pnl'] / a['cost']:+.1f} %)  verkauft innerhalb 10 s: {100 * a['quick'] / a['wallets']:.0f} %")
    # 3) Paper-Trades
    entries = [("slot", k) for k in (1, 2, 3, 5, 10, 25)] + [("react", 0.05, 0), ("react", 0.2, 0), ("react", 0.2, 1)]
    exits = [("time", 2), ("time", 5), ("time", 10), ("time", 30), ("tpsl", 0.3, 0.2, 30, 0.2)]
    for stake, tip in ((0.1, 0.001), (0.5, 0.005)):
        print(f"\nEinsatz {stake} SOL, Tip/Priority {tip} SOL pro Transaktion, Gebühr 1,25 % pro Seite")
        print(f"{'Einstieg':22s} {'Ausstieg':16s} {'gut: Schnitt':>12s} {'Median':>8s} {'Gew.':>5s} | {'schlecht: Schnitt':>17s} {'Band':>16s} {'Summe SOL':>10s}")
        for en in entries:
            for ex in exits:
                res = {}
                for good in (True, False):
                    rows = [r for r in (simulate(L, clk, en, ex, stake, good) for L in launches) if r]
                    res[good] = summarize(rows, stake, tip)
                g, b = res[True], res[False]
                if not g or not b:
                    continue
                en_s = f"Block +{en[1]}" if en[0] == "slot" else f"Reaktion {en[1]}s +{en[2]}"
                ex_s = f"nach {ex[1]} s" if ex[0] == "time" else f"+{int(ex[1]*100)}/-{int(ex[2]*100)} %"
                print(f"{en_s:22s} {ex_s:16s} {100*g['mean']:+11.1f}% {100*g['med']:+7.1f}% {100*g['win']:4.0f}% | "
                      f"{100*b['mean']:+16.1f}% {100*b['lo']:+7.1f}..{100*b['hi']:+6.1f}% {b['total']:+10.2f}")


if __name__ == "__main__":
    main(sys.argv[1:])
