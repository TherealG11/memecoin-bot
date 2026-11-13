import pickle, statistics as st, random, collections, bisect, sys
D = pickle.load(open("toks.pkl","rb")); toks = D["toks"]
GRAD = 400.0; COST = 0.10
real = {m:d for m,d in toks.items() if d.get("creator") and d["tr"]}
for d in real.values(): d["T"]=[x[0] for x in d["tr"]]
random.seed(1)

def idx_at(d, t):      # letzter Trade mit ts<=t
    return max(0, bisect.bisect_right(d["T"], t)-1)

def entry(d, X, L, minage=0, maxchase=1.25):
    tr=d["tr"]
    for i,x in enumerate(tr):
        if x[1] >= X and x[2]=="buy" and x[0]-d["created"]>=minage:
            j = idx_at(d, x[0]+L)
            if tr[j][1] > X*maxchase or tr[j][1] < X*0.85: return None   # nicht hinterherlaufen / schon gekippt
            return i, j
    return None

def sim(d, j0, L, mode="trail", sl=0.3, tp=None):
    tr=d["tr"]; e=tr[j0][1]; peak=e
    for j in range(j0+1, len(tr)):
        m=tr[j][1]; peak=max(peak,m)
        trig=None
        if m>=GRAD*0.95: trig="grad"
        elif tp and m>=e*(1+tp): trig="tp"
        elif mode=="fix" and m<=e*(1-sl): trig="sl"
        elif mode=="trail" and m<=peak*(1-sl): trig="trail"
        if trig:
            k=idx_at(d, tr[j][0]+L)
            return tr[k][1]/e-1, trig
    return tr[-1][1]/e-1, "ende"

def feats(d,i):
    tr=d["tr"][:i+1]; bs=collections.Counter()
    for x in tr:
        if x[2]=="buy": bs[x[4]]+=x[3]
    tot=sum(bs.values()) or 1
    return dict(prior=d.get("prior",0), devpct=d["dev_tok"]/1e7, buyers=len(bs), age=tr[-1][0]-d["created"],
                devsold=any(x[4]==d["creator"] and x[2]=="sell" for x in tr),
                top5=sum(sorted(bs.values())[-5:])/tot, sellratio=sum(x[3] for x in tr if x[2]=="sell")/tot)

def stats(r):
    v=[a-COST for a,b in r]
    if len(v)<8: return f"n={len(v)}"
    boots=sorted(st.mean(random.choices(v,k=len(v))) for _ in range(400))
    return f"n={len(v):<4} Treffer {100*sum(1 for x in v if x>0)/len(v):4.1f} %  EV {100*st.mean(v):+6.1f} %  Median {100*st.median(v):+6.1f} %  Band [{100*boots[10]:+.0f}, {100*boots[389]:+.0f}]"

for L in (2,5):
  for X in (60,100,150,200):
    rows=[]
    for d in real.values():
        r=entry(d,X,L)
        if r: rows.append((d,r[1],feats(d,r[0])))
    print(f"\n===== Latenz {L}s, Einstieg {X} SOL, n={len(rows)}")
    for name,kw in (("Trailing 30",dict(mode="trail",sl=0.3)),("fix SL30 bis Grad.",dict(mode="fix",sl=0.3)),("SL30+TP50",dict(mode="fix",sl=0.3,tp=0.5))):
        r=[sim(d,j,L,**kw) for d,j,f in rows]
        print(f"  {name:<20} {stats(r)}  {dict(collections.Counter(b for a,b in r))}")
    def seg(label, cond):
        print(f"  {label:<40} {stats([sim(d,j,L) for d,j,f in rows if cond(f)])}")
    seg("Erst-Dev", lambda f:f["prior"]==0)
    seg("Serien-Dev", lambda f:f["prior"]>=1)
    seg("Alter <30 s", lambda f:f["age"]<30)
    seg("Alter >=60 s", lambda f:f["age"]>=60)
    seg("Alter >=60 s, Erst-Dev", lambda f:f["age"]>=60 and f["prior"]==0)
    seg("Alter >=60 s, Erst-Dev, Dev hält, <=8 %", lambda f:f["age"]>=60 and f["prior"]==0 and not f["devsold"] and f["devpct"]<=8)
    seg("... und Käufer >=30", lambda f:f["age"]>=60 and f["prior"]==0 and not f["devsold"] and f["devpct"]<=8 and f["buyers"]>=30)
    seg("... und Käufer >=30, Top5 <60 %", lambda f:f["age"]>=60 and f["prior"]==0 and not f["devsold"] and f["devpct"]<=8 and f["buyers"]>=30 and f["top5"]<0.6)
    seg("Alter >=60 s, Käufer >=50", lambda f:f["age"]>=60 and f["buyers"]>=50)
    seg("Alter >=300 s", lambda f:f["age"]>=300)
