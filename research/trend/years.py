exec(open("bt.py").read().split("SYMS=list(D)")[0])
import time
def yearly(syms,rule,p):
    c=portfolio(syms,rule,p,ts(2018),None); out={}
    for y in range(2018,2027):
        a=[e for d,e in c if ts(y)<=d<ts(y+1)]
        if a: 
            prev=[e for d,e in c if d<ts(y)]; base=prev[-1] if prev else a[0]
            out[y]=a[-1]/base-1
    return out
for label,syms,rules in (("BTC",["BTCUSDT"],[("hold",None),("sma100",None),("sma200",None),("donch",(20,10))]),
                        ("4 Coins",["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"],[("hold",None),("sma50",None),("sma200",None),("donch",(20,10))])):
    print("==",label)
    for r,p in rules:
        rule=r if r in("hold","donch") else "sma"; pp=p if p else (int(r[3:]) if r.startswith("sma") else None)
        y=yearly(syms,rule,pp); print(f"{r+str(p or ''):12s}"," ".join(f"{k}:{100*v:+.0f}%" for k,v in y.items()))
