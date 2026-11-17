import json, math, statistics as st, time
D=json.load(open("bn_daily.json"))
COST=0.0015  # pro Seite: 0,1 % Gebühr + 0,05 % Slippage
def series(s): 
    r=D[s]; return [x[0] for x in r],[x[1] for x in r],[x[4] for x in r]
def sig_sma(c,i,n): return i>=n and c[i]>sum(c[i-n+1:i+1])/n
def sig_mom(c,i,n): return i>=n and c[i]>c[i-n]
def make_pos(c, rule, p):
    pos=[0]*len(c)
    if rule=="hold": return [1]*len(c)
    if rule=="donch":
        n_in,n_out=p; inpos=0
        for i in range(len(c)):
            if i>=n_in:
                if not inpos and c[i]>=max(c[i-n_in:i]): inpos=1
                elif inpos and c[i]<=min(c[i-n_out:i]): inpos=0
            pos[i]=inpos
        return pos
    f=sig_sma if rule=="sma" else sig_mom
    return [1 if f(c,i,p) else 0 for i in range(len(c))]
def daily_returns(s, rule, p):
    t,o,c=series(s); pos=make_pos(c,rule,p); R={}
    for i in range(1,len(c)):
        held=pos[i-1]  # Signal am Schluss von Tag i-1, gehalten über Tag i (Ausführung zum Schlusskurs, vereinfacht)
        r=held*(c[i]/c[i-1]-1)
        if i>=2 and pos[i-1]!=pos[i-2]: r-=COST
        R[t[i]]=r
    return R
def portfolio(syms, rule, p, t0=None, t1=None):
    per={s:daily_returns(s,rule,p) for s in syms}
    days=sorted(set().union(*[set(v) for v in per.values()]))
    eq=1.0; curve=[]
    for d in days:
        if t0 and d<t0: continue
        if t1 and d>=t1: continue
        rs=[per[s][d] for s in syms if d in per[s]]
        if not rs: continue
        eq*=1+sum(rs)/len(rs); curve.append((d,eq))
    return curve
def stats(curve):
    if len(curve)<30: return None
    yrs=(curve[-1][0]-curve[0][0])/86400/365.25
    cagr=curve[-1][1]/curve[0][1]
    cagr=cagr**(1/yrs)-1 if cagr>0 else -1
    peak=0; mdd=0
    for _,e in curve: peak=max(peak,e); mdd=min(mdd,e/peak-1)
    rets=[curve[i][1]/curve[i-1][1]-1 for i in range(1,len(curve))]
    sh=st.mean(rets)/st.pstdev(rets)*math.sqrt(365) if st.pstdev(rets)>0 else 0
    return cagr,mdd,sh
def ts(y): return int(time.mktime(time.strptime(f"{y}-01-01","%Y-%m-%d")))
SYMS=list(D)
RULES=[("hold",None)]+[("sma",n) for n in (50,100,200)]+[("mom",n) for n in (30,90,180)]+[("donch",(50,20)),("donch",(20,10))]
for label,syms in (("Nur BTC",["BTCUSDT"]),("BTC+ETH+SOL+BNB",["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"]),("Alle 12",SYMS)):
    print("\n==",label)
    print(f"{'Regel':14s} | {'2018-2021 CAGR':>14s} {'MaxDD':>6s} {'Sharpe':>6s} | {'2022-2026 CAGR':>14s} {'MaxDD':>6s} {'Sharpe':>6s}")
    for rule,p in RULES:
        a=stats(portfolio(syms,rule,p,ts(2018),ts(2022))); b=stats(portfolio(syms,rule,p,ts(2022),None))
        f=lambda x: f"{100*x[0]:13.1f}% {100*x[1]:5.0f}% {x[2]:6.2f}" if x else "-"
        print(f"{rule+str(p or ''):14s} | {f(a)} | {f(b)}")
