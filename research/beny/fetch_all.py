import sys, json, collections, time
sys.path.insert(0,"../ant")
from hfetch import rpc, CALLS, decode_trade_log
A="AXgzGEvbgaFeb1xhdXkQc5D5CehZUa89ci2F9ugQPLaA"
since=int(time.time())-62*86400
out=open("txs.jsonl","w"); tok=None; n=0
def keys_of(tx):
    ks=[k["pubkey"] if isinstance(k,dict) else k for k in tx["transaction"]["message"]["accountKeys"]]
    la=tx["meta"].get("loadedAddresses") or {}
    return ks+la.get("writable",[])+la.get("readonly",[])
for p in range(400):
    o={"transactionDetails":"full","sortOrder":"desc","limit":100,"maxSupportedTransactionVersion":1,"filters":{"status":"succeeded","blockTime":{"gte":since}}}
    if tok: o["paginationToken"]=tok
    d=rpc("getTransactionsForAddress",[A,o])
    if "error" in d: print("ERR",d,flush=True); time.sleep(5); continue
    r=d["result"]; txs=r.get("data",[])
    for tx in txs:
        m=tx["meta"]; ks=keys_of(tx)
        i=ks.index(A) if A in ks else None
        tokd=collections.defaultdict(float)
        for b in m.get("postTokenBalances") or []:
            if b.get("owner")==A: tokd[b["mint"]]+=float(b["uiTokenAmount"]["uiAmount"] or 0)
        for b in m.get("preTokenBalances") or []:
            if b.get("owner")==A: tokd[b["mint"]]-=float(b["uiTokenAmount"]["uiAmount"] or 0)
        progs=set()
        for ins in tx["transaction"]["message"]["instructions"]:
            if ins.get("programIdIndex") is not None: progs.add(ks[ins["programIdIndex"]])
        for g in m.get("innerInstructions") or []:
            for ins in g["instructions"]:
                if ins.get("programIdIndex") is not None: progs.add(ks[ins["programIdIndex"]])
        ev=[]
        for l in m.get("logMessages") or []:
            e=decode_trade_log(l, tx["blockTime"])
            if e: ev.append((e.kind,e.mint,e.trader,e.sol_amount,e.token_amount,e.mcap_sol))
        rec=dict(ts=tx["blockTime"], slot=tx.get("slot"), sig=tx["transaction"]["signatures"][0], signer=ks[0],
                 dsol=(m["postBalances"][i]-m["preBalances"][i])/1e9 if i is not None else None, fee=m.get("fee"),
                 tok={k:v for k,v in tokd.items() if abs(v)>1e-9}, progs=sorted(progs), ev=ev, cu=m.get("computeUnitsConsumed"))
        out.write(json.dumps(rec)+"\n"); n+=1
    out.flush(); tok=r.get("paginationToken")
    print(p, n, txs[-1]["blockTime"] if txs else None, CALLS[0], flush=True)
    if not tok or not txs: break
print("FERTIG", n, CALLS[0], flush=True)
