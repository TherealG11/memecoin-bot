"""Einstieg im naechsten Trade nach Smart-Wallet-Kauf, aber eigener Ausstieg (vor der Wallet raus?)."""
import sys, collections, statistics as st
sys.path.insert(0, '.')
import smart_follow as S
ev = S.load()
train = [e for e in ev if e[0] < S.SPLIT_TS]; test = [e for e in ev if e[0] >= S.SPLIT_TS]
by_mint = collections.defaultdict(list)
for e in test: by_mint[e[1]].append(e)
smart, _ = S.pick_smart(S.wallet_pnl(train), 5, 0.5, 100)
gaps, holds = [], []
def run(rule):
    out = []
    for m, tr in by_mint.items():
        for i, (ts, _, w, buy, *_r) in enumerate(tr):
            if not (buy and w in smart): continue
            if i + 1 >= len(tr): break
            j = i + 1; entry = tr[j][6]; t0 = tr[j][0]
            if rule == 'stat':
                gaps.append(t0 - ts)
                for k in range(j, len(tr)):
                    if not tr[k][3] and tr[k][2] == w: holds.append(tr[k][0] - ts); break
                break
            ex = None
            for k in range(j + 1, len(tr)):
                p = tr[k][6]; r = p / entry - 1; dt = tr[k][0] - t0
                kind, a, b = rule
                if kind == 'zeit' and dt >= a: ex = p; break
                if kind == 'tpsl':
                    if r >= a: ex = entry * (1 + a); break
                    if r <= -b: ex = p; break
                    if dt > 600: ex = p; break
            if ex is None: ex = tr[-1][6]
            out.append(ex / entry - 1); break
    return out
run('stat')
gaps.sort(); holds.sort()
print(f"Abstand Wallet-Kauf -> naechster Trade: Median {gaps[len(gaps)//2]:.2f}s, 25% {gaps[len(gaps)//4]:.2f}s")
print(f"Haltedauer der Smart-Wallets: Median {holds[len(holds)//2]:.1f}s, 25% {holds[len(holds)//4]:.1f}s, 75% {holds[3*len(holds)//4]:.1f}s")
for rule in [('zeit',2,0),('zeit',5,0),('zeit',10,0),('zeit',30,0),('zeit',120,0),('tpsl',.1,.05),('tpsl',.2,.1),('tpsl',.3,.15),('tpsl',.5,.25)]:
    g = run(rule); n = [(1+x)*(1-.015)**2-1 for x in g]
    print(f"{rule}: {len(g)} Trades, brutto {st.mean(g)*100:+.1f}%, netto(1,5%/Seite) {st.mean(n)*100:+.1f}%, Median {st.median(n)*100:+.1f}%, Treffer {sum(x>0 for x in n)/len(n)*100:.0f}%")
print("--- Robustheit Zeit-Ausstieg")
for t in (30, 60, 120):
    g = run(('zeit', t, 0)); n = sorted((1+x)*(1-.015)**2-1 for x in g)
    for cut in (0.001, 0.01):
        k = max(1, int(len(n)*cut))
        print(f"zeit {t}s: ohne beste {cut*100:.1f}% ({k} Trades): {st.mean(n[:-k])*100:+.1f}%  | beste 5: {[round(x*100) for x in n[-5:]]}")
    h = len(g)//2
    print(f"   1. Haelfte {st.mean([(1+x)*.985**2-1 for x in g[:h]])*100:+.1f}%  2. Haelfte {st.mean([(1+x)*.985**2-1 for x in g[h:]])*100:+.1f}%")
