import json, math, statistics as st, random
U=json.load(open('/home/user/memecoin-bot/forward/universe.json'))
keep=set(U if isinstance(U,list) and isinstance(U[0],str) else (U.keys() if isinstance(U,dict) else [x.get("pool") or x.get("addr") for x in U]))
R=[json.loads(l) for l in open("dex_daily.jsonl")]
R=[r for r in R if r["pool"] in keep and len(r["c"])>=60]
print("Coins",len(R))
COST=0.01
def pos_of(c,rule,p):
    out=[]; inpos=0
    for i in range(len(c)):
        if rule=="hold": out.append(1); continue
        if rule=="sma": out.append(1 if i>=p and c[i]>sum(c[i-p+1:i+1])/p else 0); continue
        if rule=="mom": out.append(1 if i>=p and c[i]>c[i-p] else 0); continue
        n_in,n_out=p
        if i>=n_in:
            if not inpos and c[i]>=max(c[i-n_in:i]): inpos=1
            elif inpos and c[i]<=min(c[i-n_out:i]): inpos=0
        out.append(inpos)
    return out
def run(rule,p):
    per={}
    for r in R:
        t=[x[0] for x in r["c"]]; c=[x[4] for x in r["c"]]; pos=pos_of(c,rule,p); d={}
        for i in range(1,len(c)):
            ret=c[i]/c[i-1]-1
            ret=max(min(ret,5),-0.99)
            x=pos[i-1]*ret
            if rule!="hold" and i>=2 and pos[i-1]!=pos[i-2]: x-=COST
            d[t[i]]=x
        per[r["pool"]]=d
    days=sorted(set().union(*per.values())); eq=1; peak=1; mdd=0; rets=[]
    for dd in days:
        rs=[v[dd] for v in per.values() if dd in v]
        if len(rs)<20: continue
        m=sum(rs)/len(rs); eq*=1+m; rets.append(m); peak=max(peak,eq); mdd=min(mdd,eq/peak-1)
    # pro-Coin Ergebnis
    coin=[math.prod(1+x for x in v.values())-1 for v in per.values()]
    return eq-1, mdd, len(rets), st.median(coin), sum(x>0 for x in coin)/len(coin)
for rule,p in (("hold",None),("sma",20),("sma",50),("mom",30),("donch",(20,10)),("donch",(50,20))):
    a=run(rule,p); print(f"{rule+str(p or ''):12s} Portfolio {100*a[0]:+7.1f}%  MaxDD {100*a[1]:5.0f}%  Tage {a[2]}  Median-Coin {100*a[3]:+6.1f}%  Coins im Plus {100*a[4]:.0f}%")
