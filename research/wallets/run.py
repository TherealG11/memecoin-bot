import sys, json, collections
sys.path.insert(0, "/home/user/memecoin-bot")
from bot.analysis import wallet_analyzer as wa
import os
name, addr = sys.argv[1], sys.argv[2]
key = os.environ["HELIUS_API_KEY"]
txs = wa.fetch_swaps(addr, key, 20000)
json.dump(txs, open(f"raw_{name}.json","w"))
fills = wa.to_fills(addr, txs); rows = wa.per_token(fills)
s = wa.summarize(addr, fills, rows, 160.0)
own = [t for t in txs if t.get("feePayer")==addr]
s["tx_geladen"]=len(txs); s["eigene_tx"]=len(own)
s["typen_eigene"]=collections.Counter(t.get("type") for t in own).most_common(8)
s["creates"]=sum(1 for t in own if t.get("type") in ("CREATE","TOKEN_MINT","CREATE_POOL"))
# tokens sold more than bought
over=[r for r in rows if r["sells"] and r["sol_out"]>0]
# token inflows without buy
tin=collections.Counter()
for t in txs:
    for tt in t.get("tokenTransfers",[]):
        if tt.get("toUserAccount")==addr and t.get("type")=="TRANSFER": tin[tt.get("fromUserAccount")]+=1
s["token_eingaenge_per_transfer"]=sum(tin.values()); s["top_token_absender"]=tin.most_common(3)
json.dump({"s":s,"rows":rows}, open(f"res_{name}.json","w"), default=str)
print(name, "done", len(txs))
