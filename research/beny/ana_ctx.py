import json, statistics as st, collections
A="AXgzGEvbgaFeb1xhdXkQc5D5CehZUa89ci2F9ugQPLaA"
R=[json.loads(l) for l in open("ctx.jsonl")]
G=[]
for r in R:
    tr=r["tr"]
    own=[i for i,x in enumerate(tr) if x[3]==A and x[2]=="buy"]
    if not own or len(tr)<5: continue
    i0=own[0]; t0=tr[i0][0]; m0=tr[i0][6]; s0=tr[i0][1]
    pre=tr[:i0]; post=tr[i0+1:]
    def mc_at(t):
        c=[x for x in tr if x[0]<=t]; return c[-1][6] if c else tr[0][6]
    f={}
    for w in (3,10,30,60):
        ww=[x for x in pre if x[0]>=t0-w]
        f[f"b{w}"]=sum(x[2]=="buy" for x in ww); f[f"s{w}"]=sum(x[2]=="sell" for x in ww)
        f[f"net{w}"]=sum(x[4] if x[2]=="buy" else -x[4] for x in ww)
        f[f"chg{w}"]=m0/mc_at(t0-w)-1
    f["same_slot_before"]=sum(1 for x in pre if x[1]==s0)
    f["same_slot_bigbuy"]=max([x[4] for x in pre if x[1]==s0 and x[2]=="buy"] or [0])
    f["lastbuy_sol"]=next((x[4] for x in reversed(pre) if x[2]=="buy"),0)
    f["dt_last"]=t0-pre[-1][0] if pre else 999
    f["age"]=t0-r["created"] if r.get("created") else None
    f["mcap"]=m0; f["pnl%"]=100*r["pnl"]/r["cost"]; f["hold"]=r["t1"]-r["t0"]
    own_s=[x for x in post if x[3]==A and x[2]=="sell"]
    f["exit_mcap"]=own_s[0][6] if own_s else None
    for d in (1,2,4,8,16,30,60):
        f[f"p{d}"]=mc_at(t0+d)/m0-1
    # was ist zwischen Kauf und Verkauf passiert
    t1=r["t1"]; mid=[x for x in post if x[0]<t1 and x[3]!=A]
    f["buys_during"]=sum(x[2]=="buy" for x in mid); f["sells_during"]=sum(x[2]=="sell" for x in mid)
    f["max_during"]=max([x[6] for x in mid]+[m0])/m0-1
    f["mint"]=r["mint"]; f["trunc"]=r["trunc"]; f["t0"]=t0
    G.append(f)
json.dump(G,open("ctx_feats.json","w"))
print(len(G),"coins mit seinem Kauf in den Daten")
def med(k,L): 
    v=[g[k] for g in L if g.get(k) is not None]; return round(st.median(v),3) if v else None
W=[g for g in G if g["pnl%"]>0]; L=[g for g in G if g["pnl%"]<=0]
for k in ["mcap","age","b3","s3","b10","s10","net10","chg3","chg10","chg30","chg60","b60","same_slot_before","same_slot_bigbuy","lastbuy_sol","dt_last","p1","p2","p4","p8","p16","p30","p60","hold","max_during","buys_during","sells_during","pnl%"]:
    print(f"{k:18s} alle {med(k,G)}  gew {med(k,W)}  verl {med(k,L)}")
