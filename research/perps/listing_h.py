from listing import *
from load import rows
import datetime,glob,os
NL=new_listings()
H1=collections.defaultdict(list)
for p in glob.glob('kh/*.zip'):
    s=os.path.basename(p).rsplit('-',2)[0]
    for r in rows(p): H1[s].append((ms(int(r[0])),float(r[1]),float(r[2]),float(r[3]),float(r[4])))
for s in H1: H1[s].sort()
btc={k[0]:k for k in perp['BTCUSDT']}
def yr(t): return datetime.datetime.utcfromtimestamp(t/1000).year
def tr(s,H=14,stop=0.5,fee=FEE,trail=None):
    k=perp[s]
    if len(k)<2: return None
    t0=k[0][0]+D  # end of first (partial) UTC day = entry time
    e=k[0][4]; f=0; t_exit=None; pnl=None; low=e
    hs=[h for h in H1[s] if t0<=h[0]<t0+H*D]
    if not hs: return None
    for h in hs:
        if stop and h[2]>=e*(1+stop):
            pnl=-(max(e*(1+stop),h[1])*1.002/e-1); t_exit=h[0]; break
        if trail:
            low=min(low,h[3])
            if h[2]>=low*(1+trail) and low<e*0.9:
                pnl=-(max(low*(1+trail),h[1])*1.002/e-1); t_exit=h[0]; break
        pnl=-(h[4]/e-1); t_exit=h[0]
    dexit=(t_exit//D)*D
    f=sum(v for t,v in ((ms(a),b) for a,b in FR.get(s,[])) if t0<t<=t_exit)
    if t0 not in btc or dexit not in btc: return None
    b=btc[dexit][4]/btc[t0][4]-1
    return t0,t_exit,pnl+f-2*fee,b-2*fee
for H,stop,fee,trail in ((14,0.5,FEE,None),(14,0.3,FEE,None),(14,1.0,FEE,None),(14,0.5,0.003,None),(7,0.5,FEE,None),(30,0.5,FEE,None)):
    T=[x for x in (tr(s,H,stop,fee,trail) for s in NL) if x]
    print(f"== Stundenkurse: H{H} Stop{stop} Kosten/Seite {fee*100:.1f}%")
    summ('  nur Short',[a for _,_,a,b in T])
    summ('  Short + BTC long',[a+b for _,_,a,b in T])
    by=collections.defaultdict(list)
    for t0,t1,a,b in T: by[yr(t0)].append(a+b)
    for y in sorted(by): summ(f"   {y}",by[y])
