from carry import *
import datetime
def T(y,m=1): return int(datetime.datetime(y,m,1,tzinfo=datetime.timezone.utc).timestamp()*1000)
# decomposition for N=10 minf=0.0003 full period
N=10;held=set();F=B=C=0;big=[]
yr=collections.defaultdict(lambda:[0,0,0])
for d in days:
    if d<T(2023): continue
    cand=[]
    for s in pairs:
        pk=perp[s].get(d-D)
        if not pk or pk[5]<20e6 or d not in perp[s] or d not in spot[spotname(s)]: continue
        if sum(1 for j in (1,2,3) if (d-j*D) in fund[s])<3: continue
        cand.append((sum(fund[s][d-j*D] for j in (1,2,3))/3,s))
    cand.sort(reverse=True); top=[s for f,s in cand if f>=0.0003]
    keep={s for s in held if s in top[:2*N]}
    new=set((list(keep)+[s for s in top if s not in keep])[:N])
    ch=len(new-held)+len(held-new); c=ch*0.0025/2/N
    y=datetime.datetime.utcfromtimestamp(d/1000).year
    for s in new:
        p=perp[s][d]; sp=spot[spotname(s)][d]
        b=(sp[1]/sp[0]-1)-(p[4]/p[1]-1); f=fund[s].get(d,0)
        yr[y][0]+=f/N; yr[y][1]+=b/N
        big.append((b,s,datetime.datetime.utcfromtimestamp(d/1000).date(),p[1],p[4],sp[0],sp[1]))
    yr[y][2]+=c; held=new
for y,v in sorted(yr.items()): print(y,'Funding %+.1f%%  Basis %+.1f%%  Kosten %.1f%%'%tuple(x*100 for x in v))
big.sort(); print(big[:5]); print(big[-5:])
