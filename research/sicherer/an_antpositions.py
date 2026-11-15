import pickle, json, statistics as st, random, bisect, datetime as dt, collections
D=pickle.load(open("toks.pkl","rb")); toks=D["toks"]
real={m:d for m,d in toks.items() if d.get("creator") and d["tr"]}
for d in real.values(): d["T"]=[x[0] for x in d["tr"]]
GT={}
for l in open("gt.jsonl"):
    r=json.loads(l)
    if r["candles"]: GT[r["mint"]]=dict(c=sorted(r["candles"]), t0=int(dt.datetime.fromisoformat(r["pool_created"].replace("Z","+00:00")).timestamp()))
L=2; GRAD=395
random.seed(11)
def idx_at(d,t): return max(0,bisect.bisect_right(d["T"],t)-1)
def entry(d,X):
    tr=d["tr"]
    for i,x in enumerate(tr):
        if x[1]>=X and x[2]=="buy":
            j=idx_at(d,x[0]+L)
            if tr[j][1]>X*1.25 or tr[j][1]<X*0.85 or tr[j][1]>=GRAD: return None
            return j
    return None
def sim(m,d,j0,trail=0.3,scratch=None,maxmin=60,fill="stop"):
    tr=d["tr"]; e=tr[j0][1]; t0=tr[j0][0]; peak=e; checked=scratch is None
    for j in range(j0+1,len(tr)):
        ts,mc=tr[j][0],tr[j][1]
        if ts-t0>maxmin*60: return mc/e-1,"zeit"
        if not checked and ts-t0>=scratch[0]:
            checked=True
            if tr[idx_at(d,t0+scratch[0])][1]<e*(1+scratch[1]): return tr[idx_at(d,t0+scratch[0]+L)][1]/e-1,"schnell_raus"
        peak=max(peak,mc)
        if mc<=peak*(1-trail): return tr[idx_at(d,ts+L)][1]/e-1,"trail"
        if mc>=GRAD:
            g=GT.get(m)
            if not g: return None,"migriert_ohne_kurse"
            c=g["c"]; p0=c[0][1]; scale=400.0/e     # Rendite relativ zum Einstieg
            pk=max(peak/e, 400.0/e)
            for k in c:
                if (k[0]-t0)/60>maxmin: return k[1]/p0*scale-1,"zeit"
                o,h,l,cl=k[1]/p0*scale,k[2]/p0*scale,k[3]/p0*scale,k[4]/p0*scale
                stop=pk*(1-trail)
                if l<=stop: return (min(o,stop) if fill=="stop" else min(o,stop,cl))*0.97-1,"trail_nach_migration"
                pk=max(pk,h)
            return c[-1][4]/p0*scale-1,"ende"
    return tr[-1][1]/e-1,"ende"
def stats(v,cost):
    v=[x-cost for x in v]
    if len(v)<8: return f"n={len(v)}"
    b=sorted(st.mean(random.choices(v,k=len(v))) for _ in range(400))
    return f"n={len(v):<4} Gewinner {100*sum(1 for x in v if x>0)/len(v):4.1f} %  Schnitt {100*st.mean(v):+6.1f} %  Median {100*st.median(v):+6.1f} %  Band [{100*b[10]:+.0f}, {100*b[389]:+.0f}]"
for X in (300,340,370):
    rows=[(m,d,j) for m,d in real.items() for j in [entry(d,X)] if j is not None]
    print(f"\n== Einstieg bei {X} SOL ({len(rows)} Coins)")
    for lab,kw in (("Trailing 30, max 60 min",{}),
                   ("Trailing 30, Stop erst zum Minutenschluss",dict(fill="close")),
                   ("raus nach 10s wenn nicht +5 %, sonst Trailing 30",dict(scratch=(10,0.05))),
                   ("raus nach 10s wenn nicht +5 %, Stop zum Minutenschluss",dict(scratch=(10,0.05),fill="close")),
                   ("Trailing 20, max 15 min",dict(trail=0.2,maxmin=15))):
        r=[sim(m,d,j,**kw) for m,d,j in rows]
        miss=sum(1 for a,b in r if a is None); v=[a for a,b in r if a is not None]
        c=collections.Counter(b for a,b in r)
        print(f"  {lab:<56} Kosten 10 %: {stats(v,0.10)} | Kosten 4 %: Schnitt {100*(st.mean(v)-0.04):+.1f} % | ohne Kurse: {miss}  {dict(c)}")
