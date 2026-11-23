"""Start-Liste fuer den Live-Paper-Test: Wallets, die an BEIDEN Tagen (11.11. und 12.11.) im Plus waren."""
import sys, json
sys.path.insert(0, '.')
OUT = sys.argv[1]; sys.argv = sys.argv[:1]
import smart_follow as S
S.DATA = "../../data"
ev = S.load()
a = S.wallet_pnl([e for e in ev if e[0] < S.SPLIT_TS]); b = S.wallet_pnl([e for e in ev if e[0] >= S.SPLIT_TS])
first = {}
for e in ev:
    first.setdefault(e[1], e[2])
dev = __import__("collections").Counter(first.values())
rows = []
for w in set(a) & set(b):
    if len(a[w]) >= 5 and len(b[w]) >= 5:
        pa = sum(v for v, _ in a[w]); pb = sum(v for v, _ in b[w])
        wa = sum(v > 0 for v, _ in a[w]) / len(a[w]); wb = sum(v > 0 for v, _ in b[w]) / len(b[w])
        if pa > 0 and pb > 0 and len(a[w]) + len(b[w]) <= 1000 and dev[w] < 0.2 * (len(a[w]) + len(b[w])):
            rows.append((pa + pb, w, len(a[w]) + len(b[w])))
rows.sort(reverse=True)
out = [{"wallet": w, "pnl_sol_2tage": round(p, 2), "coins": n} for p, w, n in rows[:150]]
json.dump(out, open(OUT, "w"), indent=1)
print(len(rows), "Kandidaten, gespeichert", len(out))
