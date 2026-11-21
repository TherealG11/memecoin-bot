from listing import *
import datetime
NL=new_listings()
btc={k[0]:k for k in perp['BTCUSDT']}
def yr(t): return datetime.datetime.utcfromtimestamp(t/1000).year
def hedged(s,day,H,stop):
    k=perp[s]; e=k[day][4]; t0=k[day][0]; f=0; exit_t=None; pnl=None
    for j in range(day+1,min(day+1+H,len(k))):
        f+=fund[s].get(k[j][0],0)
        if stop and k[j][2]>=e*(1+stop):
            ex=max(e*(1+stop),k[j][1])*1.002; pnl=-(ex/e-1); exit_t=k[j][0]; break
        pnl=-(k[j][4]/e-1); exit_t=k[j][0]
    if exit_t is None or t0 not in btc or exit_t not in btc: return None
    b=btc[exit_t][4]/btc[t0][4]-1 - sum(fund['BTCUSDT'].get(d,0) for d in range(t0+D,exit_t+D,D))
    return t0,exit_t,pnl+f-2*FEE, b-2*FEE
for day,H,stop in ((0,14,0.5),(0,7,0.5),(0,30,0.5),(2,14,0.5)):
    T=[x for x in (hedged(s,day,H,stop) for s in NL if len(perp[s])>day+1) if x]
    by=collections.defaultdict(list)
    for t0,t1,a,b in T: by[yr(t0)].append(a+b)
    print(f"== Short neu + Long BTC: Tag{day+1} H{H} Stop{stop}")
    summ('  alle',[a+b for _,_,a,b in T])
    for y in sorted(by): summ(f"  {y}",by[y])
    # portfolio: each trade 5% of capital on short leg, same on BTC leg -> daily equity approx by realized at exit
    if (day,H)==(0,14):
        mo=collections.defaultdict(float)
        for t0,t1,a,b in T: mo[datetime.datetime.utcfromtimestamp(t1/1000).strftime('%Y-%m')]+=0.05*(a+b)
        eq=1;pk=1;dd=0;neg=0
        for m in sorted(mo): eq*=1+mo[m]; pk=max(pk,eq); dd=min(dd,eq/pk-1); neg+=mo[m]<0
        print(f"  Portfolio 5% je Trade: Endwert {eq:.2f} nach {len(mo)} Monaten, maxDD {dd:.0%}, Minusmonate {neg}")
        print('  ',' '.join(f"{m[2:]}:{v*100:+.0f}" for m,v in sorted(mo.items())))
        conc=collections.Counter()
        for t0,t1,a,b in T:
            for d in range(t0,t1,D): conc[d]+=1
        print('  gleichzeitig offen: max',max(conc.values()),'Median',st.median(conc.values()))
