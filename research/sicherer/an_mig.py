import json, statistics as st, random, collections, datetime as dt
random.seed(2)
COST=0.04          # Hin+Rück auf PumpSwap: Gebühren ~0,6 %, Slippage, Priority-Fee
G={g["mint"]:g for g in json.load(open("grads.json"))}
R=[json.loads(l) for l in open("gt.jsonl")]
print("abgefragt:", len(R), " mit PumpSwap-Pool:", sum(1 for r in R if r["pool"]), " mit Kerzen:", sum(1 for r in R if r["candles"]))
coins=[]
for r in R:
    if not r["candles"]: continue
    c=sorted(r["candles"]); c15=sorted(r.get("candles15") or [])
    t0=int(dt.datetime.fromisoformat(r["pool_created"].replace("Z","+00:00")).timestamp())
    g=G[r["mint"]]
    coins.append(dict(g=g, c=c, c15=c15, t0=t0, fdv_now=float(r["fdv_now"] or 0), p0=c[0][1]))

def price_at(co, minutes):       # letzter Schlusskurs bis t0+minutes (1-min-Kerzen, danach 15-min)
    t=co["t0"]+minutes*60; p=None
    for k in co["c"]:
        if k[0]<=t: p=k[4]
        else: break
    for k in co["c15"]:
        if co["c"][-1][0] < k[0] <= t: p=k[4]
    return p

def stats(v, cost=COST):
    v=[x-cost for x in v]
    if len(v)<6: return f"n={len(v)}"
    b=sorted(st.mean(random.choices(v,k=len(v))) for _ in range(500))
    return f"n={len(v):<4} Treffer {100*sum(1 for x in v if x>0)/len(v):4.1f} %  EV {100*st.mean(v):+6.1f} %  Median {100*st.median(v):+6.1f} %  Band [{100*b[12]:+.0f}, {100*b[487]:+.0f}]"

print("\n-- Was passiert nach der Migration (Kurs relativ zum Schluss der 1. Minute) --")
for mins in (5,15,60,240,1000):
    v=[]
    for co in coins:
        e=co["c"][0][4]; p=price_at(co,mins)
        if p: v.append(p/e-1)
    print(f"  nach {mins:>4} min: n={len(v)}  Median {100*st.median(v):+6.1f} %  Mittel {100*st.mean(v):+6.1f} %  Anteil im Plus {100*sum(1 for x in v if x>0)/len(v):4.1f} %  Anteil unter -80 % {100*sum(1 for x in v if x<-0.8)/len(v):4.1f} %")
SOLUSD=157
v=[co["fdv_now"] for co in coins]
print(f"  heutiger Wert (FDV): Median {st.median(v):,.0f} $, Anteil unter 10k$: {100*sum(1 for x in v if x<10000)/len(v):.0f} %, über 64k$ (Migrationswert): {100*sum(1 for x in v if x>64000)/len(v):.0f} %")

def trade(co, start_min, mode="trail", sl=0.3, tp=None, maxmin=1000):
    """Kauf zum Schluss der ersten Kerze ab t0+start_min, Ausstieg auf Minutenbasis (Tief zuerst geprüft)."""
    ks=[k for k in co["c"] if k[0]>=co["t0"]+start_min*60]
    if len(ks)<1: return None
    e=ks[0][4]; peak=e
    for k in ks[1:]:
        o,h,l,cl=k[1:5]
        stop = e*(1-sl) if mode=="fix" else peak*(1-sl)
        if l<=stop: return min(o,stop)*0.97/e-1      # Ausführung unter dem Stop (3 % Rutsch), bei Gap am Eröffnungskurs
        if tp and h>=e*(1+tp): return tp
        peak=max(peak,h)
        if (k[0]-ks[0][0])/60>maxmin: return cl/e-1
    return ks[-1][4]/e-1      # kein Handel mehr: letzter Kurs

def run(label, sel, **kw):
    v=[trade(co,**kw) for co in coins if sel(co)]
    print(f"  {label:<52} {stats([x for x in v if x is not None])}")

print("\n-- A: direkt nach Migration kaufen (1 Minute danach) --")
run("alle, Trailing 30", lambda c:True, start_min=1)
run("alle, fix SL30 + TP50", lambda c:True, start_min=1, mode="fix", tp=0.5)
run("alle, fix SL30 + TP100", lambda c:True, start_min=1, mode="fix", tp=1.0)
run("Kurve <60 s (Blitz-Migration), Trailing 30", lambda c:c["g"]["curve_secs"]<60, start_min=1)
run("Kurve >=5 min (organisch gewachsen), Trailing 30", lambda c:c["g"]["curve_secs"]>=300, start_min=1)
run("Kurve >=5 min, >=100 Käufer, Trailing 30", lambda c:c["g"]["curve_secs"]>=300 and c["g"]["buyers"]>=100, start_min=1)
run("Kurve >=5 min, SL30+TP50", lambda c:c["g"]["curve_secs"]>=300, start_min=1, mode="fix", tp=0.5)
run("Erst-Dev bekannt, Trailing 30", lambda c:c["g"]["prior"]==0, start_min=1)
run("Serien-Dev, Trailing 30", lambda c:(c["g"]["prior"] or 0)>=1, start_min=1)

print("\n-- B: Überlebende kaufen (N Minuten nach Migration, nur wenn Kurs noch >= Schwelle des Migrationskurses) --")
for N in (10,30,60,180):
    for thr in (0.7,1.0,1.5):
        def sel(co,N=N,thr=thr):
            p=price_at(co,N); 
            if not p or p<thr*co["c"][0][4]: return False
            # noch Handel in den letzten 5 Minuten vor N?
            return any(co["t0"]+(N-5)*60 <= k[0] <= co["t0"]+N*60 for k in co["c"])
        run(f"nach {N} min, Kurs >= {thr:.1f}x, Trailing 30", sel, start_min=N)
        run(f"nach {N} min, Kurs >= {thr:.1f}x, SL30+TP50", sel, start_min=N, mode="fix", tp=0.5)
