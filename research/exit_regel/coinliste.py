"""Liste aller Coins aus dem Sniper-Paper-Test mit dem Ergebnis der Hauptvariante."""
import csv, importlib.util, os, re, sys, time
spec = importlib.util.spec_from_file_location("se", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "sniper_eval.py"))
se = importlib.util.module_from_spec(spec); spec.loader.exec_module(se)
out = sys.argv[1]
rows = []
for lauf, d in (("1", sys.argv[2]), ("2", sys.argv[3])):
    launches, slots, _ = se.load([d], 1800.0)
    clk = se.Clock(slots)
    seen = {}
    for L in launches:
        cseen = dict(seen)
        seen[L["creator"]] = seen.get(L["creator"], 0) + 1
        es = se.entry_slot(L, clk, "alle_b1", cseen)
        res = {}
        for good in (True, False):
            res[good] = se.simulate(L, clk, es, ("amen", 0.2, 10, 120), 0.1, 0.001, good, 1800.0)
        if not res[True] or not res[False]:
            continue
        tr = L["tr"]
        peak = max(se.mcap(x[7], x[8]) for x in tr)
        vs, vt = se.state(tr, es, True)
        dev = sum(x[5] for x in tr if x[0] == L["cslot"] and x[3] == 1 and x[4] == L["creator"])
        buyers = len({x[4] for x in tr if x[3] == 1 and x[4] != L["creator"]})
        clean = lambda s: re.sub(r"[|\[\]()<>`*_\n\r\t]", "", s or "").strip()[:30]
        rows.append(dict(lauf=lauf, launch_utc=time.strftime("%d.%m. %H:%M:%S", time.gmtime(L["crecv"])),
                         name=clean(L.get("name")), symbol=clean(L.get("symbol")), mint=L["mint"],
                         dev_kauf_sol=round(dev, 3), mc_einstieg_sol=round(se.mcap(vs, vt), 1),
                         mc_hoch_30min_sol=round(peak, 1), kaeufer_30min=buyers,
                         sauber=se.entry_slot(L, clk, "sauber", cseen) is not None,
                         ausstieg=res[False]["why"], ergebnis_gut_pct=round(100 * res[True]["ret"], 1),
                         ergebnis_schlecht_pct=round(100 * res[False]["ret"], 1),
                         gmgn=f"https://gmgn.ai/sol/token/{L['mint']}"))
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
print(len(rows), "Coins")
rows.sort(key=lambda r: r["ergebnis_schlecht_pct"])
print("\nSchlechteste 5:")
for r in rows[:5]: print(r["lauf"], r["launch_utc"], r["symbol"], r["name"], r["mint"], r["mc_hoch_30min_sol"], r["ausstieg"], r["ergebnis_schlecht_pct"])
print("\nBeste 8:")
for r in rows[-8:]: print(r["lauf"], r["launch_utc"], r["symbol"], r["name"], r["mint"], r["mc_hoch_30min_sol"], r["kaeufer_30min"], r["ausstieg"], r["ergebnis_schlecht_pct"])
import statistics as st
print("\nMedian Ergebnis (schlecht):", st.median(r["ergebnis_schlecht_pct"] for r in rows))
from collections import Counter
print("Ausstiege:", Counter(r["ausstieg"] for r in rows).most_common())
print("Coins mit Hoch über 2x Start (56 SOL):", sum(r["mc_hoch_30min_sol"] > 56 for r in rows), " über 100 SOL:", sum(r["mc_hoch_30min_sol"] > 100 for r in rows), " Kurve voll (>405):", sum(r["mc_hoch_30min_sol"] >= 405 for r in rows))
print("Gewinner (schlecht > 0):", sum(r["ergebnis_schlecht_pct"] > 0 for r in rows))
