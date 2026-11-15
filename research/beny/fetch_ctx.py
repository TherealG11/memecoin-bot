import json, os, sys, pickle
sys.path.insert(0,"../ant")
from hfetch import rpc, decode_trade_log, CALLS
A="AXgzGEvbgaFeb1xhdXkQc5D5CehZUa89ci2F9ugQPLaA"
rts=[r for r in pickle.load(open("rts.pkl","rb")) if r["ven"]=="pump-kurve"]
rts.sort(key=lambda r:-r["t0"]); rts=rts[:int(sys.argv[1])]
done=set()
if os.path.exists("ctx.jsonl"): done={json.loads(l)["mint"]+str(json.loads(l)["t0"]) for l in open("ctx.jsonl")}
out=open("ctx.jsonl","a")
def dec(txs,m):
    tr=[]
    for tx in txs:
        if tx.get("meta",{}).get("err"): continue
        for line in tx.get("meta",{}).get("logMessages") or []:
            e=decode_trade_log(line, tx.get("blockTime"))
            if e and e.mint==m: tr.append((tx["blockTime"],tx.get("slot"),e.kind,e.trader,e.sol_amount,e.token_amount,e.mcap_sol))
    return tr
for n,r in enumerate(rts):
    m=r["mint"]; key=m+str(r["t0"])
    if key in done: continue
    rec=dict(mint=m,t0=r["t0"],slot0=r["slot0"],t1=r["t1"],pnl=r["pnl"],cost=r["cost"],sells=r["sells"],mcap0=r["first_px"]*1e9)
    d=rpc("getTransactionsForAddress",[m,{"transactionDetails":"full","sortOrder":"asc","limit":1,"maxSupportedTransactionVersion":1}])
    try:
        tx=d["result"]["data"][0]; rec["created"]=tx["blockTime"]
        k=tx["transaction"]["message"]["accountKeys"][0]; rec["creator"]=k.get("pubkey") if isinstance(k,dict) else k
        rec["dev_tokens"]=sum(x[5] for x in dec([tx],m) if x[3]==rec["creator"] and x[2]=="buy")
    except Exception as e: rec["err_create"]=str(d.get("error") or e)[:200]
    tr=[]; tok=None; pages=0
    while pages<10:
        o={"transactionDetails":"full","sortOrder":"asc","limit":100,"maxSupportedTransactionVersion":1,"filters":{"status":"succeeded","blockTime":{"gte":int(r["t0"])-180,"lte":int(r["t0"])+120}}}
        if tok: o["paginationToken"]=tok
        d=rpc("getTransactionsForAddress",[m,o]); pages+=1
        if "error" in d: rec["err"]=str(d["error"])[:200]; break
        res=d["result"]; tr+=dec(res.get("data",[]),m); tok=res.get("paginationToken")
        if not tok or not res.get("data"): break
    rec["trunc"]=bool(tok) and pages>=10; rec["tr"]=tr
    out.write(json.dumps(rec)+"\n"); out.flush()
    print(n,m[:8],len(tr),pages,CALLS[0],flush=True)
print("FERTIG",CALLS[0],flush=True)
