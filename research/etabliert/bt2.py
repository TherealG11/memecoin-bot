import json, statistics as st, random, collections
random.seed(4)
U=json.load(open("universe2.json")); C={}
for l in open("ohlcv_h.jsonl"):
    r=json.loads(l); c=sorted(r["c"])
    if len(c)>=300 and r["pool"] in U: C[r["pool"]]=c
print(len(U),"Pools im Universum,",len(C),"mit mindestens 300 Stundenkerzen")
print("  nach Börse:", collections.Counter(U[a]["dex"] for a in C).most_common())
bh=[C[a][-1][4]/C[a][0][1]-1 for a in C]
print(f"  Halten über den ganzen Zeitraum: Median {100*st.median(bh):+.0f} %, Anteil im Plus {100*sum(1 for x in bh if x>0)/len(bh):.0f} %  (Achtung: Auswahl nach heutigem Volumen, also geschönt)")
days=[(C[a][-1][0]-C[a][0][0])/86400 for a in C]; print(f"  Zeitraum je Coin: Median {st.median(days):.0f} Tage")
COST=0.02
def stats(v):
    if len(v)<8: return f"n={len(v)}"
    b=sorted(st.mean(random.choices(v,k=len(v))) for _ in range(500))
    return f"n={len(v):<5} Treffer {100*sum(1 for x in v if x>0)/len(v):4.1f} %  EV {100*st.mean(v):+5.2f} %  Median {100*st.median(v):+5.2f} %  Band [{100*b[12]:+.1f}, {100*b[487]:+.1f}]"
def exit_trade(c,i,sl,tp,trail,maxbars):
    e=c[i][1]; peak=e
    for j in range(i,min(i+maxbars,len(c))):
        o,h,l,cl=c[j][1:5]
        stop=peak*(1-trail) if trail else e*(1-sl)
        if l<=stop: return min(o,stop)/e-1-COST, j
        if tp and h>=e*(1+tp): return tp-COST, j
        peak=max(peak,h)
    j=min(i+maxbars,len(c))-1
    return c[j][4]/e-1-COST, j
def breakout(c,look=24,volx=2.0,**kw):
    out=[]; i=look
    while i<len(c)-1:
        hh=max(k[2] for k in c[i-look:i]); av=st.mean(k[5] for k in c[i-look:i]) or 1
        if c[i][4]>hh and c[i][5]>volx*av:
            r,j=exit_trade(c,i+1,**kw); out.append((c[i+1][0],r)); i=j+1
        else: i+=1
    return out
def dip(c,drop=0.2,bars=4,**kw):
    out=[]; i=bars
    while i<len(c)-1:
        if c[i][4]<=c[i-bars][4]*(1-drop):
            r,j=exit_trade(c,i+1,**kw); out.append((c[i+1][0],r)); i=j+1
        else: i+=1
    return out
def trend(c,fast=24,slow=168,**kw):      # Kurs über 7-Tage-Schnitt und 24-h-Schnitt dreht nach oben
    out=[]; i=slow
    cl=[k[4] for k in c]
    while i<len(c)-1:
        ma_s=sum(cl[i-slow:i])/slow; ma_f=sum(cl[i-fast:i])/fast; ma_f0=sum(cl[i-fast-1:i-1])/fast; ma_s0=sum(cl[i-slow-1:i-1])/slow
        if ma_f>ma_s and ma_f0<=ma_s0:
            r,j=exit_trade(c,i+1,**kw); out.append((c[i+1][0],r)); i=j+1
        else: i+=1
    return out
def rnd(c,n=20,**kw):
    out=[]
    for _ in range(n):
        i=random.randrange(24,len(c)-2); r,j=exit_trade(c,i,**kw); out.append((c[i][0],r))
    return out
def run(label, fn, pools=None, **kw):
    allr=[]; per=[]
    for a in (pools or C):
        r=fn(C[a],**kw); allr+=r; per.append(sum(x for _,x in r))
    ts=sorted(allr); v=[x for _,x in ts]; t=len(ts)//3
    thirds=" / ".join(f"{100*st.mean(v[k*t:(k+1)*t] or [0]):+.1f}" for k in range(3))
    print(f"  {label:<44} {stats(v)} | Coins im Plus {sum(1 for x in per if x>0)}/{len(per)} | Zeitdrittel {thirds} %")
T15=dict(sl=0.1,tp=None,trail=0.15,maxbars=72)
print("\nAusbruch (Kosten 2 % pro Trade):")
run("24-h-Hoch + Volumen, Trailing 15 %, max 3 T", breakout, **T15)
run("24-h-Hoch + Volumen, Trailing 25 %, max 7 T", breakout, sl=0.1,tp=None,trail=0.25,maxbars=168)
run("3-Tage-Hoch + Volumen, Trailing 15 %", breakout, look=72, **T15)
run("7-Tage-Hoch + Volumen, Trailing 20 %, max 7 T", breakout, look=168, sl=0.1,tp=None,trail=0.2,maxbars=168)
run("24-h-Hoch, SL 10 / TP 20", breakout, sl=0.1,tp=0.2,trail=None,maxbars=72)
print("Trendwechsel:")
run("24-h-Schnitt kreuzt 7-Tage-Schnitt, Trailing 20 %", trend, sl=0.1,tp=None,trail=0.2,maxbars=168)
print("Rücksetzer kaufen:")
run("-15 % in 4 h, TP 10 / SL 15, max 24 h", dip, drop=0.15,bars=4, sl=0.15,tp=0.1,trail=None,maxbars=24)
run("-25 % in 4 h, TP 15 / SL 20, max 24 h", dip, drop=0.25,bars=4, sl=0.2,tp=0.15,trail=None,maxbars=24)
run("-30 % in 24 h, TP 15 / SL 20, max 48 h", dip, drop=0.3,bars=24, sl=0.2,tp=0.15,trail=None,maxbars=48)
run("-10 % in 1 h, TP 5 / SL 10, max 12 h", dip, drop=0.1,bars=1, sl=0.1,tp=0.05,trail=None,maxbars=12)
print("Vergleich zufälliger Einstieg:")
run("zufällig, Trailing 15 %, max 3 T", rnd, **T15)
run("zufällig, TP 10 / SL 15, max 24 h", rnd, sl=0.15,tp=0.1,trail=None,maxbars=24)
meme=[a for a in C if U[a]["dex"] in ("pumpswap","raydium") and U[a]["quote"]=="SOL"]
print(f"\nNur Memecoin-Pools (pumpswap/raydium gegen SOL), {len(meme)} Coins:")
run("24-h-Hoch + Volumen, Trailing 15 %", breakout, pools=meme, **T15)
run("24-h-Hoch + Volumen, Trailing 25 %, max 7 T", breakout, pools=meme, sl=0.1,tp=None,trail=0.25,maxbars=168)
run("-15 % in 4 h, TP 10 / SL 15", dip, pools=meme, drop=0.15,bars=4, sl=0.15,tp=0.1,trail=None,maxbars=24)
run("-25 % in 4 h, TP 15 / SL 20", dip, pools=meme, drop=0.25,bars=4, sl=0.2,tp=0.15,trail=None,maxbars=24)
run("zufällig, Trailing 15 %", rnd, pools=meme, **T15)
