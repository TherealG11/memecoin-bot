"""Genauer Blick auf das einzige positive Ergebnis: 1 Smart-Wallet, Ausstieg wie die Wallet.
Prueft Ausreisser, Verkaufs-Verzoegerung, Konzentration auf wenige Wallets und Liquiditaet."""
import sys, collections, statistics as st
sys.path.insert(0, '.')
import smart_follow as S

ev = S.load()
train = [e for e in ev if e[0] < S.SPLIT_TS]; test = [e for e in ev if e[0] >= S.SPLIT_TS]
smart, _ = S.pick_smart(S.wallet_pnl(train), 5, 0.5, 100)
by_mint = collections.defaultdict(list)
for e in test: by_mint[e[1]].append(e)

def run(lag_in=3, lag_out=3, min_sol=0.0, max_hold=1800):
    out = []
    for m, tr in by_mint.items():
        for i, (ts, _, w, buy, sol, tok, px) in enumerate(tr):
            if not (buy and w in smart and sol >= min_sol): continue
            j = i + 1
            while j < len(tr) and tr[j][0] < ts + lag_in: j += 1
            if j >= len(tr): break
            entry, t0 = tr[j][6], tr[j][0]
            ex = None; why = 'ende'
            for k in range(j, len(tr)):
                if tr[k][0] - t0 > max_hold: ex = tr[k][6]; why = 'zeit'; break
                if (not tr[k][3]) and tr[k][2] == w:
                    t_s = tr[k][0]; kk = k + 1
                    while kk < len(tr) and tr[kk][0] < t_s + lag_out: kk += 1
                    ex = tr[kk][6] if kk < len(tr) else tr[-1][6]; why = 'kopie'; break
            if ex is None: ex = tr[-1][6]
            g = ex / entry - 1
            n = (1 + g) * (1 - S.FEE - S.SLIP) ** 2 - 1
            out.append((n, g, w, m, why, sol, tr[j][0] - ts))
            break
    return out

def show(name, r):
    n = sorted(x[0] for x in r)
    k = max(1, len(n) // 100)
    trim = n[:-k]
    print(f"{name}: {len(n)} Trades, Mittel netto {st.mean(n)*100:+.1f}%, ohne beste 1% {st.mean(trim)*100:+.1f}%, "
          f"Median {st.median(n)*100:+.1f}%, Treffer {sum(x>0 for x in n)/len(n)*100:.0f}%")

base = run()
show("Basis (3s rein, 3s raus nach Wallet-Verkauf)", base)
top = sorted(base, reverse=True)[:10]
print("Top 10 Trades (netto %, Grund):", [(round(x[0]*100), x[4]) for x in top])
print("Gruende:", collections.Counter(x[4] for x in base))
byw = collections.defaultdict(list)
for x in base: byw[x[2]].append(x[0])
rows = sorted(((sum(v), len(v), w) for w, v in byw.items()), reverse=True)
tot = sum(r[0] for r in rows)
print(f"Summe aller Trade-Renditen {tot:+.1f}; beste 3 Wallets liefern {sum(r[0] for r in rows[:3]):+.1f} "
      f"({rows[0][1]}, {rows[1][1]}, {rows[2][1]} Trades)")
pos_w = sum(1 for r in rows if r[0] > 0); print(f"Wallets mit Plus beim Kopieren: {pos_w}/{len(rows)}")
for li, lo in [(1, 1), (3, 10), (10, 10)]:
    show(f"rein {li}s / raus {lo}s", run(li, lo))
show("nur wenn Wallet >= 1 SOL kauft", run(min_sol=1.0))
show("max 5 Min halten", run(max_hold=300))
# Zeitliche Stabilitaet: Test in zwei Haelften
mid = sorted(x for x in [e[0] for e in test])[len(test)//2]
first = [x for x in base if by_mint[x[3]][0][0] < mid]; second = [x for x in base if by_mint[x[3]][0][0] >= mid]
show("Test 1. Haelfte", first); show("Test 2. Haelfte", second)
