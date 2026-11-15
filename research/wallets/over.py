import json,collections,sys
from collections import defaultdict
sys.path.insert(0,"/home/user/memecoin-bot")
from bot.analysis import wallet_analyzer as wa
n,A=sys.argv[1],sys.argv[2]
txs=json.load(open(sys.argv[3] if len(sys.argv)>3 else f"raw_{n}.json"))
t0=min(t["timestamp"] for t in txs)
fills=wa.to_fills(A,txs)
first=defaultdict(lambda:None); tb=defaultdict(lambda:[0,0,0.0])
for f in fills:
    if first[f["mint"]] is None: first[f["mint"]]=f
    tb[f["mint"]][0 if f["side"]=="buy" else 1]+=f["tokens"]; tb[f["mint"]][2]+= f["sol"] if f["side"]=="sell" else -f["sol"]
# free inflows per mint
free=defaultdict(float); src=collections.Counter(); srcmint=defaultdict(set)
for t in txs:
    solchg=sum(a.get("nativeBalanceChange",0) for a in t.get("accountData",[]) if a.get("account")==A)
    ms=[x for x in t.get("tokenTransfers",[]) if x.get("mint")!=wa.WSOL]
    for x in ms:
        if x.get("toUserAccount")==A and x.get("fromUserAccount") not in (A,None,"") and abs(solchg)<0.01e9:
            free[x["mint"]]+=float(x.get("tokenAmount") or 0); srcmint[x.get("fromUserAccount")].add(x["mint"])
over=[m for m,v in tb.items() if v[1]>v[0]*1.05]
early=[m for m in over if first[m]["side"]=="sell" or first[m]["ts"]<t0+3600]
explained=[m for m in over if free[m]>0]
bad=[m for m in over if m not in early]
print(n,"over",len(over),"pnl",round(sum(tb[m][2] for m in over)),"| starts with sell/at window start",len(early),"| others",len(bad),"pnl",round(sum(tb[m][2] for m in bad)),"| with free inflow",len(explained),"pnl",round(sum(tb[m][2] for m in explained)))
print("  top token senders (#mints):",sorted(((len(v),k) for k,v in srcmint.items()),reverse=True)[:4])
ex=[m for m in bad][:3]
for m in ex: print("  ex",m,[round(x) for x in tb[m][:2]],round(tb[m][2],2),"free",round(free[m]))
