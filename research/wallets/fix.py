import json,sys
from collections import defaultdict
sys.path.insert(0,"/home/user/memecoin-bot")
from bot.analysis import wallet_analyzer as wa
def to_fills_raw(address, txs):
    fills=[]
    for tx in txs:
        if tx.get("transactionError"): continue
        sol=0.0; tokens=defaultdict(float)
        for a in tx.get("accountData",[]):
            if a.get("account")==address: sol+=a.get("nativeBalanceChange",0)/1e9
            for tb in a.get("tokenBalanceChanges",[]) or []:
                if tb.get("userAccount")==address:
                    r=tb["rawTokenAmount"]; tokens[tb["mint"]]+=int(r["tokenAmount"])/10**r["decimals"]
        sol+=tokens.pop(wa.WSOL,0.0)
        for s in wa.STABLES: tokens.pop(s,None)
        moved={m:v for m,v in tokens.items() if abs(v)>0}
        if len(moved)!=1: continue
        mint,qty=next(iter(moved.items()))
        if qty>0 and sol<0: side="buy"
        elif qty<0 and sol>0: side="sell"
        else: continue
        fills.append({"ts":tx["timestamp"],"mint":mint,"side":side,"sol":abs(sol),"tokens":abs(qty),"mcap_sol":abs(sol)/abs(qty)*wa.SUPPLY,"sig":tx["signature"]})
    return sorted(fills,key=lambda f:f["ts"])
for n,A in [("beny","AXgzGEvbgaFeb1xhdXkQc5D5CehZUa89ci2F9ugQPLaA"),("rayan","BNahnx13rLru9zxuWNGBD7vVv1pGQXB11Q7qeTyupdWf")]:
    txs=json.load(open(f"raw_{n}.json"))
    f=to_fills_raw(A,txs); rows=wa.per_token(f); s=wa.summarize(A,f,rows,160)
    print(n,s["zeitraum_tage"],"swaps",s["swaps"],"tok",s["tokens_gehandelt"],"hit",s["trefferquote_pct"],"pnl",s["realisierter_pnl_sol"],"ohne5",s["pnl_ohne_top5_sol"],"eins",round(s["einsatz_sol_median"],2),"p90",round(s["einsatz_sol_p90"],1),"mc",round(s["einstieg_mcap_usd_median"]),"hold",s["haltedauer_min_median"])
    print("  ",{k:(v["trades"],round(v["pnl_sol"])) for k,v in s["verlauf_pro_monat"].items()})
    json.dump({"s":s,"rows":rows},open(f"fres_{n}.json","w"))
