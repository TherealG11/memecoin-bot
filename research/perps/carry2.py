from carry import *
import datetime
def dt(d): return datetime.datetime.utcfromtimestamp(d/1000)
first_spot={s:min(v) if v else 0 for s,v in spot.items()}
# static carry BTC/ETH/SOL: funding per year
for s in ('BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT'):
    yr=collections.defaultdict(float)
    for d,f in fund[s].items():
        if d>=1672531200000: yr[dt(d).year]+=f
    print(s,' '.join(f"{y}:{v*100:+.1f}%" for y,v in sorted(yr.items())))
# low-turnover cleaned rotation: enter if trailing7 avg >= hi, exit if trailing3 avg < lo; max N
def run2(N,hi,lo,fee=0.0025,minvol=20e6,cap=1.5):
    held=set();yr=collections.defaultdict(lambda:[0.,0.,0.,0]);eqs=[1.0];bad=0
    for d in days:
        if d<1672531200000: continue
        def ok(s):
            sn=spotname(s)
            if d not in perp[s] or d not in spot[sn] or d-first_spot[sn]<3*D: return False
            p=perp[s][d]; sp=spot[sn][d]
            return abs(p[1]/sp[0]-1)<0.02
        def avg(s,n): 
            v=[fund[s].get(d-j*D) for j in range(1,n+1)]
            return None if None in v else sum(v)/n
        held={s for s in held if ok(s) and (avg(s,3) or -1)>=lo}
        cand=[]
        for s in pairs:
            if s in held: continue
            pk=perp[s].get(d-D)
            if not pk or pk[5]<minvol or not ok(s): continue
            a=avg(s,7)
            if a is not None and a>=hi: cand.append((a,s))
        cand.sort(reverse=True)
        add=[s for a,s in cand][:max(0,N-len(held))]
        prev=getattr(run2,'prev',set())
        newh=held|set(add)
        y=dt(d).year; ch=len(newh-prev)+len(prev-newh)
        c=ch*fee/2/N; r=-c
        yr[y][2]+=c
        for s in newh:
            p=perp[s][d]; sp=spot[spotname(s)][d]
            b=(sp[1]/sp[0]-1)-(p[4]/p[1]-1); f=fund[s].get(d,0)
            yr[y][0]+=f/N; yr[y][1]+=b/N; r+=(f+b)/N
        yr[y][3]+=len(newh)
        eqs.append(eqs[-1]*(1+r/cap)); run2.prev=newh; held=newh
    run2.prev=set()
    pk=1;mdd=0
    for e in eqs: pk=max(pk,e); mdd=min(mdd,e/pk-1)
    print(f"N={N} rein>={hi*100:.2f}%/Tag raus<{lo*100:.2f}%: Endwert {eqs[-1]:.2f}, maxDD {mdd:.1%}")
    for y,v in sorted(yr.items()):
        print(f"   {y}: Funding {v[0]*100:+.1f}%  Basis {v[1]*100:+.1f}%  Kosten {v[2]*100:.1f}%  netto/Kapital {(v[0]+v[1]-v[2])/cap*100:+.1f}%  Ø Positionen {v[3]/365:.1f}")
for N in (5,10):
    for hi,lo in ((0.0005,0.0001),(0.001,0.0002),(0.002,0.0005)):
        run2(N,hi,lo)
