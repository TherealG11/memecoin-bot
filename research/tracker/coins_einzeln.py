"""Coin für Coin: Jeden Coin, den hype_frisch gekauft hätte, einzeln anschauen (Aufnahmen 11.-12.11.).
Für jeden Coin: Steckbrief beim Einstieg (Dev, Bundle, Holder, Tempo, MC-Verlauf) und was danach passierte.
Ausgabe: coins_einzeln.csv (ein Coin pro Zeile) und eine Gegenüberstellung Gewinner/Verlierer.
Aufruf: python3 coins_einzeln.py <data-dir> <out.csv>"""
import json, glob, os, sys, collections, csv, statistics as st

DATA, OUT = sys.argv[1], sys.argv[2]
FEE = 0.0175

def load():
    by = collections.defaultdict(list); meta = {}
    for f in sorted(glob.glob(os.path.join(DATA, "events_*.jsonl"))):
        for line in open(f):
            try: d = json.loads(line)
            except Exception: continue
            m = d["mint"]
            if d["kind"] == "create":
                meta.setdefault(m, {"name": d.get("name", ""), "symbol": d.get("symbol", ""), "dev": d.get("trader") or d.get("meta", {}).get("first_buyer", ""), "t0": d["ts"]})
            elif d["kind"] in ("buy", "sell") and d["mcap_sol"] > 0:
                by[m].append((d["ts"], d["trader"], d["kind"] == "buy", d["sol_amount"], d["token_amount"], d["mcap_sol"]))
    return by, meta

def steckbrief(tr, i, t0, dev):
    """Alles, was man beim Einstieg (Trade i) über den Coin wissen kann."""
    ts = tr[i][0]; mc = tr[i][5]
    bal = collections.defaultdict(float); first_buy = {}
    nbuy = nsell = 0; sell_wallets = set()
    for t, w, b, s, tok, _ in tr[:i + 1]:
        bal[w] += tok if b else -tok
        if b: first_buy.setdefault(w, t); nbuy += 1
        else: nsell += 1; sell_wallets.add(w)
    holders = {w: v for w, v in bal.items() if v > 1}
    supply = 1e9
    top = sorted(holders.values(), reverse=True)
    bundle = [w for w, t in first_buy.items() if t - t0 <= 2 and w != dev]
    bundle_hold = sum(holders.get(w, 0) for w in bundle) / supply
    win = [e for e in tr[:i + 1] if e[0] >= ts - 60]
    small = sum(e[3] for e in win if e[2] and e[3] < 0.5); buyv = sum(e[3] for e in win if e[2])
    peak = max(e[5] for e in tr[:i + 1])
    return {
        "alter_s": round(ts - t0, 1), "mc_sol": round(mc, 1), "mc_hoch_vorher": round(peak, 1),
        "dev_haelt_pct": round(holders.get(dev, 0) / supply * 100, 1),
        "dev_kauf_sol": round(sum(e[3] for e in tr[:i + 1] if e[1] == dev and e[2]), 2),
        "bundle_wallets": len(bundle), "bundle_haelt_pct": round(bundle_hold * 100, 1),
        "top10_pct": round(sum(top[:10]) / supply * 100, 1), "holder": len(holders),
        "kaeufer_total": len(first_buy), "verkaeufer_total": len(sell_wallets),
        "kleine_kaeufe_pct": round(small / buyv * 100, 0) if buyv else 0,
        "kaeufe_60s": sum(1 for e in win if e[2]), "verk_60s": sum(1 for e in win if not e[2]),
    }

def entry_index(tr, t0, dev):
    per_done = False
    for i, (ts, w, b, s, tok, mc) in enumerate(tr):
        age = ts - t0
        if age > 900: return None
        if any(e[1] == dev and not e[2] for e in tr[:i + 1]): return None
        if not (57 <= mc <= (140 if age <= 300 else 100)): continue
        win = [e for e in tr[:i + 1] if e[0] >= ts - 60]
        per = collections.defaultdict(float); nb = 0; sell = 0
        for e in win:
            if e[2]: per[e[1]] += e[3]; nb += 1
            else: sell += e[3]
        buy = sum(per.values())
        if len(per) >= 15 and buy >= 5 and buy >= 2 * sell and max(per.values()) <= .25 * buy and nb / len(per) <= 2:
            return i
    return None

def outcome(tr, j, dev):
    entry = tr[j][5]; peak = entry; rest = 1.0; real = 0.0; tp = 0; t_e = tr[j][0]
    for k in range(j + 1, len(tr)):
        t, w, b, s, tok, mc = tr[k]; peak = max(peak, mc); m = mc / entry
        if t - t_e > 6 * 3600: break
        if w == dev and not b: return real + rest * mc, "Dev verkauft", peak / entry
        if tp < 2 and m >= (2, 4)[tp]: real += mc / 3; rest -= 1 / 3; tp += 1; continue
        if tp == 0 and m <= .65: return mc, "Stop", peak / entry
        if tp > 0 and (mc <= peak * .6 or m <= 1): return real + rest * mc, "Rest raus", peak / entry
    return real + rest * tr[-1][5], "Ende/keine Trades", peak / entry

by, meta = load()
rows = []
for m, tr in by.items():
    tr.sort()
    md = meta.get(m)
    if not md or not md["dev"]: continue
    i = entry_index(tr, md["t0"], md["dev"])
    if i is None or i + 1 >= len(tr): continue
    sb = steckbrief(tr, i, md["t0"], md["dev"])
    j = i + 1
    ex, why, peakx = outcome(tr, j, md["dev"])
    net = ex / tr[j][5] * (1 - FEE) ** 2 - 1
    rows.append({"mint": m, "name": md["name"], "symbol": md["symbol"], "tag": "11.11." if tr[i][0] < 1794470000 else "12.11.",
                 **sb, "hoch_danach_x": round(peakx, 2), "ausstieg": why, "netto_pct": round(net * 100, 1)})
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
W = [r for r in rows if r["netto_pct"] > 20]; L = [r for r in rows if r["netto_pct"] < -20]
print(f"{len(rows)} Coins, Ø netto {st.mean(r['netto_pct'] for r in rows):+.1f} %, Gewinner (>+20 %) {len(W)}, Verlierer (<-20 %) {len(L)}")
print("Ausstiege:", collections.Counter(r["ausstieg"] for r in rows).most_common())
print(f"{'Merkmal':22s} {'Gewinner (Median)':>18s} {'Verlierer (Median)':>18s}")
for k in ["alter_s", "mc_sol", "mc_hoch_vorher", "dev_haelt_pct", "dev_kauf_sol", "bundle_wallets", "bundle_haelt_pct", "top10_pct",
          "holder", "kaeufer_total", "verkaeufer_total", "kleine_kaeufe_pct", "kaeufe_60s", "verk_60s"]:
    print(f"{k:22s} {st.median(r[k] for r in W):18.1f} {st.median(r[k] for r in L):18.1f}")
