import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hfetch import rpc, decode_trade_log, CALLS
W=300
T=[t for t in json.load(open("/home/user/memecoin-bot/reports/81yQpWq1_tokens.json")) if t.get("closed") and t["sol_in"]>0 and 40<=t["first_entry_mcap_sol"]<395 and t["mint"].endswith("pump")]
T.sort(key=lambda t:-t["first_ts"])
T=T[:int(sys.argv[1]) if len(sys.argv)>1 else 400]
done=set()
if os.path.exists("ant_coins.jsonl"): done={json.loads(l)["mint"] for l in open("ant_coins.jsonl")}
out=open("ant_coins.jsonl","a")
def decode_all(txs, mint):
    tr=[]
    for tx in txs:
        if tx.get("meta",{}).get("err"): continue
        for line in tx.get("meta",{}).get("logMessages") or []:
            ev=decode_trade_log(line, tx.get("blockTime"))
            if ev and ev.mint==mint: tr.append((tx.get("blockTime"), ev.kind, ev.trader, ev.sol_amount, ev.token_amount, ev.mcap_sol))
    return tr
for n,t in enumerate(T):
    m=t["mint"]
    if m in done: continue
    rec=dict(mint=m, buy_ts=t["first_ts"], entry_mcap=t["first_entry_mcap_sol"], pnl=t["pnl_sol"], sol_in=t["sol_in"], hold_s=t["hold_s"])
    d=rpc("getTransactionsForAddress",[m,{"transactionDetails":"full","sortOrder":"asc","limit":1,"maxSupportedTransactionVersion":1}])
    try:
        tx=d["result"]["data"][0]; rec["created"]=tx["blockTime"]
        keys=tx["transaction"]["message"]["accountKeys"]; c=keys[0]; rec["creator"]=c.get("pubkey") if isinstance(c,dict) else c
        first=decode_all([tx], m); rec["dev_tokens"]=sum(x[4] for x in first if x[2]==rec["creator"] and x[1]=="buy")
    except Exception as e:
        rec["err_create"]=str(d.get("error") or e)[:200]
    tr=[]; tok=None; pages=0
    while pages<6:
        opts={"transactionDetails":"full","sortOrder":"desc","limit":100,"maxSupportedTransactionVersion":1,"filters":{"status":"succeeded","blockTime":{"gte":int(t["first_ts"])-W,"lte":int(t["first_ts"])-1}}}
        if tok: opts["paginationToken"]=tok
        d=rpc("getTransactionsForAddress",[m,opts]); pages+=1
        if "error" in d: rec["err_win"]=str(d["error"])[:200]; break
        res=d["result"]; tr+=decode_all(res.get("data",[]), m); tok=res.get("paginationToken")
        if not tok or not res.get("data"): break
    rec["pages"]=pages; rec["truncated"]=bool(tok) and pages>=6; rec["trades"]=tr
    out.write(json.dumps(rec)+"\n"); out.flush()
    print(n, m[:8], len(tr), pages, CALLS[0], flush=True)
print("FERTIG", CALLS[0])
