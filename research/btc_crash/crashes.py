"""Was kam nach früheren BTC-Crashs? Ereignis: Schlusskurs mindestens X % unter dem Schluss von vor 3 Tagen.
Pro Häufung zählt nur das erste Ereignis (danach 30 Tage Pause)."""
import json, statistics as st, sys, time
d = json.load(open(sys.argv[1]))
now = time.time()
done = [k for k in d if k[6] / 1000 < now]
C = [float(k[4]) for k in done]; L = [float(k[3]) for k in done]
T = [time.strftime('%d.%m.%Y', time.gmtime(k[0] / 1000)) for k in done]
N = len(C)
def sma(n, i): return sum(C[i-n+1:i+1]) / n if i >= n - 1 else None
def fwd(i, h): return C[i+h] / C[i] - 1 if i + h < N else None
def mdd(i, h):
    j = min(N - 1, i + h)
    return min(C[i+1:j+1]) / C[i] - 1 if j > i else None
for thr in (0.20, 0.15):
    ev, last = [], -999
    for i in range(3, N):
        if C[i] / C[i-3] - 1 <= -thr and i - last > 30:
            ev.append(i); last = i
        elif C[i] / C[i-3] - 1 <= -thr:
            last = i
    print(f"\n=== 3-Tage-Einbruch mindestens {int(thr*100)} %: {len(ev)} Ereignisse ===")
    print(f"{'Datum':11s} {'Einbruch':>8s} {'unter SMA200':>12s} {'+7T':>7s} {'+30T':>7s} {'+90T':>7s} {'+180T':>7s} {'tiefer in 30T':>13s} {'tiefer in 90T':>13s}")
    rows = []
    for i in ev:
        s200 = sma(200, i - 3)
        below = (C[i-3] < s200) if s200 else None
        r = dict(t=T[i], drop=C[i]/C[i-3]-1, below=below, f7=fwd(i,7), f30=fwd(i,30), f90=fwd(i,90), f180=fwd(i,180), m30=mdd(i,30), m90=mdd(i,90))
        rows.append(r)
        f = lambda x: f"{100*x:+6.0f}%" if x is not None else "     – "
        print(f"{r['t']:11s} {100*r['drop']:+7.0f}% {('ja' if below else 'nein') if below is not None else '?':>12s} {f(r['f7'])} {f(r['f30'])} {f(r['f90'])} {f(r['f180'])} {f(r['m30']):>13s} {f(r['m90']):>13s}")
    for key, lab in (("f30", "+30 Tage"), ("f90", "+90 Tage")):
        v = [r[key] for r in rows if r[key] is not None]
        vb = [r[key] for r in rows if r[key] is not None and r['below']]
        print(f"  {lab}: alle {len(v)}: Median {100*st.median(v):+.0f} %, positiv {sum(x>0 for x in v)}/{len(v)}"
              + (f" | im Abwärtstrend {len(vb)}: Median {100*st.median(vb):+.0f} %, positiv {sum(x>0 for x in vb)}/{len(vb)}" if vb else ""))
    m = [r['m30'] for r in rows if r['m30'] is not None]
    print(f"  danach noch mindestens 10 % tiefer innerhalb 30 Tagen: {sum(x <= -0.10 for x in m)}/{len(m)}")
# Vergleich: alle Tage
for key, h in (("30", 30), ("90", 90)):
    v = [fwd(i, h) for i in range(200, N - h)]
    vb = [fwd(i, h) for i in range(200, N - h) if C[i] < sma(200, i)]
    print(f"\nVergleich alle Tage, +{key} Tage: Median {100*st.median(v):+.1f} %, positiv {100*sum(x>0 for x in v)/len(v):.0f} % | unter SMA200: Median {100*st.median(vb):+.1f} %, positiv {100*sum(x>0 for x in vb)/len(vb):.0f} %")
