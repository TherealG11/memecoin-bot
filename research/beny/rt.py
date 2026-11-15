import json, collections, datetime, statistics as st, pickle
WSOL="So11111111111111111111111111111111111111112"
STABLE={"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v","Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
VEN={"6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P":"pump-kurve","pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA":"pumpswap",
"dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN":"meteora-dbc","LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj":"raydium-launchlab",
"CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK":"raydium-clmm","CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C":"raydium-cpmm",
"675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8":"raydium-v4","LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo":"meteora-dlmm",
"whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc":"orca","cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG":"meteora-damm2"}
fills=[]; other=collections.Counter()
for l in open("txs.jsonl"):
    r=json.loads(l)
    tok={k:v for k,v in r["tok"].items() if k!=WSOL and k not in STABLE}
    sol=(r["dsol"] or 0)+r["tok"].get(WSOL,0)
    ven=[VEN[p] for p in r["progs"] if p in VEN]
    if len(tok)!=1: other["ntok%d"%len(tok)]+=1; continue
    m,q=next(iter(tok.items()))
    if q>0 and sol<-0.01: side="buy"
    elif q<0 and sol>0.001: side="sell"
    elif q<0 and sol>-0.02 : side="sell0"
    else: other["unklar"]+=1; continue
    fills.append(dict(ts=r["ts"],slot=r["slot"],mint=m,side=side,q=abs(q),sol=abs(sol),ven=ven[0] if ven else "?",ev=r["ev"],cu=r["cu"],fee=r["fee"]))
print(len(fills), other)
fills.sort(key=lambda f:(f["ts"],f["slot"]))
# round trips: per mint, open on first buy, close when position ~0
pos=collections.defaultdict(lambda: None); rts=[]
for f in fills:
    p=pos[f["mint"]]
    if f["side"]=="buy":
        if p is None: p=pos[f["mint"]]=dict(mint=f["mint"],t0=f["ts"],slot0=f["slot"],ven=f["ven"],q=0,cost=0,proc=0,nb=0,ns=0,qb=0,first_px=f["sol"]/f["q"],first_sol=f["sol"],ev0=f["ev"],sells=[])
        p["q"]+=f["q"]; p["qb"]+=f["q"]; p["cost"]+=f["sol"]; p["nb"]+=1
    else:
        if p is None: continue
        p["q"]-=f["q"]; p["proc"]+=f["sol"]; p["ns"]+=1; p["sells"].append((f["ts"]-p["t0"],f["q"]/p["qb"],f["sol"]))
        if p["q"]<=p["qb"]*0.01:
            p["t1"]=f["ts"]; p["pnl"]=p["proc"]-p["cost"]; rts.append(p); pos[f["mint"]]=None
print("round trips",len(rts),"open",sum(1 for v in pos.values() if v))
pickle.dump(rts,open("rts.pkl","wb"))
tot=sum(r["pnl"] for r in rts); print("pnl",round(tot,1),"wins",round(100*sum(r["pnl"]>0 for r in rts)/len(rts),1))
by=collections.defaultdict(list)
for r in rts: by[r["ven"]].append(r)
print("venue: n pnl win% medhold medstake med_mcap(SOL)")
for v,L in sorted(by.items(), key=lambda x:-len(x[1])):
    print(v,len(L),round(sum(r["pnl"] for r in L),1),round(100*sum(r["pnl"]>0 for r in L)/len(L)),st.median(r["t1"]-r["t0"] for r in L),round(st.median(r["cost"] for r in L),2),round(st.median(r["first_px"]*1e9 for r in L)))
mon=collections.defaultdict(lambda:[0,0.0])
for r in rts:
    k=datetime.datetime.fromtimestamp(r["t0"],datetime.UTC).strftime("%Y-%m"); mon[k][0]+=1; mon[k][1]+=r["pnl"]
print(dict(mon))
wk=collections.defaultdict(lambda:[0,0.0])
for r in rts:
    k=datetime.datetime.fromtimestamp(r["t0"],datetime.UTC).strftime("%W"); wk[k][0]+=1; wk[k][1]+=round(r["pnl"],1)
print(sorted(wk.items()))
