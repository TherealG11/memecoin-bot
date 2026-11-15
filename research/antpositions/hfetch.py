import json, os, sys, time, urllib.request
sys.path.insert(0, "/home/user/memecoin-bot")
from bot.data.feed import decode_trade_log
KEY=os.environ["HELIUS_API_KEY"]
URL=f"https://mainnet.helius-rpc.com/?api-key={KEY}"
CALLS=[0]
def rpc(method, params):
    for a in range(8):
        try:
            req=urllib.request.Request(URL, data=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode(), headers={"content-type":"application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                CALLS[0]+=1; d=json.load(r)
            if "error" in d:
                if d["error"].get("code") in (-32429, 429): time.sleep(2+2*a); continue
                return d
            return d
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(2+2*a); continue
            return {"error":{"http":e.code,"body":e.read()[:300].decode()}}
        except Exception as e:
            time.sleep(2+a)
    return {"error":"retries"}
def coin_trades(mint, until_ts, max_pages=30):
    """Alle pump.fun-Trades des Coins von der Erstellung bis until_ts (aufsteigend)."""
    out=[]; token=None; created=None; creator=None
    for p in range(max_pages):
        opts={"transactionDetails":"full","sortOrder":"asc","limit":100,"maxSupportedTransactionVersion":1,
              "filters":{"blockTime":{"lte":int(until_ts)}}}
        if token: opts["paginationToken"]=token
        d=rpc("getTransactionsForAddress",[mint,opts])
        if "error" in d: return out, created, creator, d["error"]
        res=d["result"]; txs=res.get("data",[])
        for tx in txs:
            bt=tx.get("blockTime")
            if created is None:
                created=bt
                try: creator=tx["transaction"]["message"]["accountKeys"][0]
                except Exception: pass
                if isinstance(creator,dict): creator=creator.get("pubkey")
            if tx.get("meta",{}).get("err"): continue
            for line in tx.get("meta",{}).get("logMessages") or []:
                ev=decode_trade_log(line, bt)
                if ev and ev.mint==mint:
                    out.append((bt, ev.kind, ev.trader, ev.sol_amount, ev.token_amount, ev.mcap_sol))
        token=res.get("paginationToken")
        if not token or not txs: return out, created, creator, None
    return out, created, creator, "max_pages"
if __name__=="__main__":
    mint=sys.argv[1]; until=float(sys.argv[2])
    t0=time.time(); tr,cr,crt,err=coin_trades(mint, until)
    print(len(tr), cr, crt, err, CALLS[0], round(time.time()-t0,1))
    print(tr[:3]); print(tr[-3:])
