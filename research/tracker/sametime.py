"""Schnellster Fall: gleichzeitig mit der Smart-Wallet kaufen (gleicher/naechster Block).
entry='wallet'  -> wir bekommen exakt den Preis der Wallet (theoretische Obergrenze, gleicher Block vor ihr unmoeglich)
entry='next'    -> direkt naechster Trade nach ihrem Kauf (~naechster Block, <1 s)
exit 'wallet'   -> exakt ihr Verkaufspreis (Obergrenze), 'next' -> naechster Trade nach ihrem Verkauf
Kosten pro Seite: 1 % pump.fun-Gebuehr + Tip/Priority als % der Positionsgroesse + Slippage."""
import sys, collections, statistics as st
sys.path.insert(0, '.')
import smart_follow as S

ev = S.load()
train = [e for e in ev if e[0] < S.SPLIT_TS]; test = [e for e in ev if e[0] >= S.SPLIT_TS]
by_mint = collections.defaultdict(list)
for e in test: by_mint[e[1]].append(e)

def run(smart, entry_mode, exit_mode, max_hold=1800):
    out = []
    for m, tr in by_mint.items():
        for i, (ts, _, w, buy, sol, tok, px) in enumerate(tr):
            if not (buy and w in smart): continue
            if entry_mode == 'wallet': j, entry = i, px
            else:
                j = i + 1
                if j >= len(tr): break
                entry = tr[j][6]
            t0 = tr[j][0]; ex = None
            for k in range(j + 1, len(tr)):
                if tr[k][0] - t0 > max_hold: ex = tr[k][6]; break
                if (not tr[k][3]) and tr[k][2] == w:
                    if exit_mode == 'wallet': ex = tr[k][6]
                    else: ex = tr[k + 1][6] if k + 1 < len(tr) else tr[k][6]
                    break
            if ex is None: ex = tr[-1][6]
            out.append(ex / entry - 1)
            break
    return out

def net(g, cost): return (1 + g) * (1 - cost) ** 2 - 1

for sel in [(5, 0.5, 100), (3, 0.5, 50), (10, 0.4, 100)]:
    smart, _ = S.pick_smart(S.wallet_pnl(train), *sel)
    print(f"\n=== Smart Money {sel}")
    for em, xm in [('wallet', 'wallet'), ('wallet', 'next'), ('next', 'wallet'), ('next', 'next')]:
        g = run(smart, em, xm)
        gs = sorted(g); trim = gs[:-max(1, len(gs)//100)]
        line = f"rein={em:6s} raus={xm:6s} {len(g)} Trades | brutto Mittel {st.mean(g)*100:+6.1f}% Median {st.median(g)*100:+6.1f}% ohne Top1% {st.mean(trim)*100:+6.1f}%"
        for c in (0.01, 0.015, 0.025):
            n = [net(x, c) for x in g]
            line += f" | {c*100:.1f}%/Seite: {st.mean(n)*100:+6.1f}% (ohneTop1% {st.mean([net(x,c) for x in trim])*100:+.1f}%)"
        print(line)
