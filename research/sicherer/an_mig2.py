import json, statistics as st, random, datetime as dt
exec(open("an_mig.py").read().split('print("\\n-- Was passiert')[0])
def trade2(co, start_min, sl=0.3, fill="close", mode="trail", hold=None, tp=None):
    ks=[k for k in co["c"] if k[0]>=co["t0"]+start_min*60]
    if not ks: return None
    e=ks[0][4]; peak=e
    for k in ks[1:]:
        o,h,l,cl=k[1:5]
        if hold and (k[0]-ks[0][0])/60>=hold: return o/e-1
        stop = e*(1-sl) if mode=="fix" else peak*(1-sl)
        if l<=stop:
            px = {"stop":min(o,stop), "close":min(stop,cl,o), "low":l}[fill]
            return px*0.97/e-1
        if tp and h>=e*(1+tp): return tp
        peak=max(peak,h)
    return ks[-1][4]/e-1
def run(label, sel, **kw):
    v=[trade2(co,**kw) for co in coins if sel(co)]
    print(f"  {label:<58} {stats([x for x in v if x is not None])}")
ALL=lambda c:True
BL=lambda c:c["g"]["curve_secs"]<60
ORG=lambda c:c["g"]["curve_secs"]>=300
print("-- Kauf 1-2 min nach Migration, Trailing 30, verschiedene Annahmen zur Ausführung des Stops --")
for f in ("stop","close","low"):
    run(f"alle, Ausführung={f}", ALL, start_min=1, fill=f)
    run(f"Blitz-Migration, Ausführung={f}", BL, start_min=1, fill=f)
    run(f"organisch (>=5 min Kurve), Ausführung={f}", ORG, start_min=1, fill=f)
print("-- engerer Stop --")
for sl in (0.15,0.2,0.4):
    run(f"alle, Trailing {int(sl*100)}, Ausführung=close", ALL, start_min=1, fill="close", sl=sl)
print("-- reiner Zeit-Ausstieg (kein Stop), Kauf 1-2 min nach Migration --")
for h in (2,3,5,10,20):
    run(f"alle, Verkauf nach {h} min", ALL, start_min=1, hold=h, sl=0.999)
    run(f"Blitz, Verkauf nach {h} min", BL, start_min=1, hold=h, sl=0.999)
print("-- Stabilität: Trailing 30 (close) nach Migrationszeitpunkt in Dritteln --")
cs=sorted(coins,key=lambda c:c["t0"]); q=len(cs)//3
for i in range(3):
    part=cs[i*q:(i+1)*q] if i<2 else cs[2*q:]
    v=[trade2(co,1,fill="close") for co in part]
    a=dt.datetime.fromtimestamp(part[0]["t0"],dt.timezone.utc); b=dt.datetime.fromtimestamp(part[-1]["t0"],dt.timezone.utc)
    print(f"  {a:%d.%m %H:%M} bis {b:%d.%m %H:%M}: {stats([x for x in v if x is not None])}")
print("-- ohne die 5 besten Trades --")
v=sorted(x for x in (trade2(co,1,fill="close") for co in coins) if x is not None)
print("  alle:", stats(v), " | ohne Top 5:", stats(v[:-5]), " | Top 5:", [round(x,2) for x in v[-5:]])
# Zeit bis Hoch, Höhe des Hochs
pk=[]; tt=[]
for co in coins:
    e=co["c"][0][4]; hi=max(co["c"],key=lambda k:k[2]); pk.append(hi[2]/e); tt.append((hi[0]-co["t0"])/60)
print(f"-- Hoch nach Migration: Median {st.median(pk):.2f}x nach Median {st.median(tt):.0f} min; Anteil mit Hoch >=2x: {100*sum(1 for x in pk if x>=2)/len(pk):.0f} %")
print("   Blitz:", round(st.median([p for p,c in zip(pk,coins) if BL(c)]),2), "x; organisch:", round(st.median([p for p,c in zip(pk,coins) if ORG(c)]),2),"x")
print("   Blitz-Anteil an Migrationen:", sum(1 for c in coins if BL(c)), "von", len(coins))
import collections
print("   ohne Pool gefunden:", 256-len(coins))
