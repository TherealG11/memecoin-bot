import sys, json, os, time, datetime as dt, httpx
sys.path.insert(0, "/home/user/memecoin-bot")
from bot.analysis import wallet_analyzer as wa
name, A = sys.argv[1], sys.argv[2]
URL = f"https://mainnet.helius-rpc.com/?api-key={os.environ['HELIUS_API_KEY']}"
PER = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
def conv(tx):
    keys=[k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
    if not any(k["pubkey"]==A and k["signer"] for k in tx["transaction"]["message"]["accountKeys"]): return None
    m=tx["meta"]; i=keys.index(A)
    pre={(b["accountIndex"],b["mint"]):b for b in m.get("preTokenBalances") or []}
    post={(b["accountIndex"],b["mint"]):b for b in m.get("postTokenBalances") or []}
    tr=[]
    for key in set(pre)|set(post):
        o=(post.get(key) or pre.get(key)).get("owner")
        if o!=A: continue
        a0=float((pre.get(key) or {}).get("uiTokenAmount",{}).get("uiAmount") or 0)
        a1=float((post.get(key) or {}).get("uiTokenAmount",{}).get("uiAmount") or 0)
        d=a1-a0
        if d>0: tr.append({"toUserAccount":A,"fromUserAccount":"","mint":key[1],"tokenAmount":d})
        elif d<0: tr.append({"fromUserAccount":A,"toUserAccount":"","mint":key[1],"tokenAmount":-d})
    return {"timestamp":tx["blockTime"],"signature":tx["transaction"]["signatures"][0],"transactionError":None,
            "accountData":[{"account":A,"nativeBalanceChange":m["postBalances"][i]-m["preBalances"][i]}],"tokenTransfers":tr,
            "n_instr":len(tx["transaction"]["message"]["instructions"]),
            "logs_create": any("Instruction: Create" in l and "Associated" not in l for l in (m.get("logMessages") or []))}
out=[]; seen=0
now=dt.datetime(2026,11,15,tzinfo=dt.timezone.utc)
starts=[]
for mo in range(6,12):
    for d in (3,13,23):
        t=dt.datetime(2026,mo,d,tzinfo=dt.timezone.utc)
        if t<now: starts.append(int(t.timestamp()))
with httpx.Client(timeout=60) as c:
    for st in starts:
        tok=None; got=0
        while got<PER:
            p={"transactionDetails":"full","encoding":"jsonParsed","maxSupportedTransactionVersion":1,"sortOrder":"asc","limit":100,
               "filters":{"status":"succeeded","blockTime":{"gte":st,"lt":st+5*86400}}}
            if tok: p["paginationToken"]=tok
            r=c.post(URL,json={"jsonrpc":"2.0","id":1,"method":"getTransactionsForAddress","params":[A,p]})
            if r.status_code==429: time.sleep(2); continue
            j=r.json()
            if "error" in j: print(j["error"]); time.sleep(2); break
            data=j["result"]["data"]; got+=len(data); seen+=len(data)
            for tx in data:
                x=conv(tx)
                if x: out.append(x)
            tok=j["result"].get("paginationToken")
            if not data or not tok: break
        print(name, dt.datetime.fromtimestamp(st,dt.timezone.utc).date(), got, len(out), flush=True)
json.dump(out, open(f"samp_{name}.json","w"))
print(name,"done",seen,len(out))
