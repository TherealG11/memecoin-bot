import json
src=open("bt.py").read().split("SYMS=list(D)")[0].replace('json.load(open("bn_daily.json"))','json.load(open("bn_meme.json"))')
exec(src)
M=["DOGEUSDT","SHIBUSDT","PEPEUSDT","FLOKIUSDT","BONKUSDT","WIFUSDT"]
RULES=[("hold",None)]+[("sma",n) for n in (20,50,100,200)]+[("mom",n) for n in (30,90)]+[("donch",(50,20)),("donch",(20,10))]
f=lambda x: f"{100*x[0]:7.1f}% {100*x[1]:5.0f}% {x[2]:5.2f}" if x else "-"
print("Portfolio 6 Memecoins ab 2024 | Einzelcoins CAGR ab Listing")
for rule,p in RULES:
    a=stats(portfolio(M,rule,p,ts(2024),None))
    singles=[stats(portfolio([s],rule,p,None,None)) for s in M]
    print(f"{rule+str(p or ''):12s} {f(a)} | "+" ".join(f"{s[:4]}:{100*x[0]:+.0f}%" for s,x in zip(M,singles)))
