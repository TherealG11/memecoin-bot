import json,sys,datetime as dt
from collections import defaultdict
WSOL="So11111111111111111111111111111111111111112"
def flow(A,txs):
    m=defaultdict(lambda: defaultdict(float))
    for t in txs:
        sol=sum(a.get("nativeBalanceChange",0) for a in t.get("accountData",[]) if a.get("account")==A)/1e9
        toks=defaultdict(float)
        for a in t.get("accountData",[]):
            for tb in a.get("tokenBalanceChanges",[]) or []:
                if tb.get("userAccount")==A:
                    r=tb["rawTokenAmount"]; toks[tb["mint"]]+=int(r["tokenAmount"])/10**r["decimals"]
        sol+=toks.pop(WSOL,0.0)
        st=sum(abs(toks.pop(s,0.0)) for s in ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v","Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"))
        mo=dt.datetime.fromtimestamp(t["timestamp"],dt.timezone.utc).strftime("%Y-%m")
        k="fail" if t.get("transactionError") else ("stable" if st>0 else ("trade" if any(abs(v)>0 for v in toks.values()) else "other"))
        m[mo][k]+=sol
    return m
n,A=sys.argv[1],sys.argv[2]
txs=json.load(open(f"raw_{n}.json"))
for mo,v in sorted(flow(A,txs).items()): print(n,mo,{k:round(x,1) for k,x in v.items()})
