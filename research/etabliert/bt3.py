import json, statistics as st, random, collections
random.seed(5)
U=json.load(open("universe2.json")); C={}
for l in open("ohlcv_h.jsonl"):
    r=json.loads(l); c=sorted(r["c"])
    if len(c)>=300 and r["pool"] in U: C[r["pool"]]=c
def exit_trade(c,i,sl,tp,maxbars,cost,fill="touch"):
    e=c[i][1]
    for j in range(i,min(i+maxbars,len(c))):
        o,h,l,cl=c[j][1:5]
        stop=e*(1-sl)
        if l<=stop: return min(o,stop)/e-1-cost, j
        if fill=="touch" and h>=e*(1+tp): return tp-cost, j
        if fill=="close" and cl>=e*(1+tp): return cl/e-1-cost, j      # nur wenn die Stunde über dem Ziel schliesst
    j=min(i+maxbars,len(c))-1
    return c[j][4]/e-1-cost, j
def dip(c,drop,bars,sl,tp,maxbars,cost=0.02,fill="touch",minvol=0):
    out=[]; i=max(bars,24)
    while i<len(c)-1:
        if c[i][4]<=c[i-bars][4]*(1-drop) and c[i][5]>=minvol:
            r,j=exit_trade(c,i+1,sl,tp,maxbars,cost,fill); out.append((c[i+1][0],r)); i=j+1
        else: i+=1
    return out
def run(label, pools=None, **kw):
    per={}
    for a in (pools or C):
        r=dip(C[a],**kw)
        if r: per[a]=[x for _,x in r]
    v=[x for r in per.values() for x in r]
    if len(v)<8: print(f"  {label:<50} n={len(v)}"); return
    keys=list(per)
    b=sorted(st.mean([x for k in random.choices(keys,k=len(keys)) for x in per[k]]) for _ in range(500))   # Bootstrap über Coins
    top=sorted(per.items(), key=lambda kv:-sum(kv[1]))
    rest=[x for k,r in top[3:] for x in r]
    print(f"  {label:<50} n={len(v):<4} aus {len(per):<3} Coins  Treffer {100*sum(1 for x in v if x>0)/len(v):4.1f} %  EV {100*st.mean(v):+5.2f} %  Band(Coins) [{100*b[12]:+.1f}, {100*b[487]:+.1f}]  ohne 3 beste Coins {100*st.mean(rest) if rest else 0:+.2f} %  schlechtester Trade {100*min(v):+.0f} %")
B=dict(drop=0.25,bars=4,sl=0.2,tp=0.15,maxbars=24)
print("Basis: -25 % in 4 h, TP 15 / SL 20, max 24 h")
run("Basis, Kosten 2 %", **B)
run("Kosten 4 %", **dict(B,cost=0.04))
run("Ziel nur bei Stundenschluss über TP", **dict(B,fill="close"))
run("Ziel bei Stundenschluss, Kosten 4 %", **dict(B,fill="close",cost=0.04))
print("Nachbar-Einstellungen (Kosten 2 %, Ziel bei Berührung):")
for drop in (0.2,0.3,0.35,0.4):
    run(f"-{int(drop*100)} % in 4 h, TP 15 / SL 20", **dict(B,drop=drop))
for bars in (1,2,8):
    run(f"-25 % in {bars} h, TP 15 / SL 20", **dict(B,bars=bars))
for tp,sl in ((0.1,0.2),(0.2,0.2),(0.15,0.1),(0.15,0.3),(0.3,0.25)):
    run(f"-25 % in 4 h, TP {int(tp*100)} / SL {int(sl*100)}", **dict(B,tp=tp,sl=sl))
print("Untergruppen (Basis):")
for name,cond in (("Liquidität >= 250k $",lambda p:p["reserve"]>=250000),("Liquidität 50-250k $",lambda p:p["reserve"]<250000),
                  ("Alter >= 90 Tage",lambda p:p["age"]>=90),("Alter 7-90 Tage",lambda p:p["age"]<90),
                  ("Memecoin-Pools (pumpswap/raydium, SOL)",lambda p:p["dex"] in("pumpswap","raydium") and p["quote"]=="SOL"),
                  ("FDV < 5 Mio $",lambda p:p["fdv"]<5e6),("FDV >= 5 Mio $",lambda p:p["fdv"]>=5e6)):
    run(name, pools=[a for a in C if cond(U[a])], **B)
# Zeitverlauf und gleichzeitige Positionen
allr=sorted((t,r) for a in C for t,r in dip(C[a],**B))
import datetime as dt
byday=collections.defaultdict(list)
for t,r in allr: byday[dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%m-%d")].append(r)
print("Trades pro Tag (Anzahl, Summe %):", "  ".join(f"{d}:{len(v)}/{100*sum(v):+.0f}" for d,v in sorted(byday.items())))
wk=collections.defaultdict(list)
for t,r in allr: wk[dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%V")].append(r)
print("Pro Woche (n, EV %):", "  ".join(f"KW{w}: {len(v)}, {100*st.mean(v):+.1f}" for w,v in sorted(wk.items())))
