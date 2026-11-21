import pickle,json,os,collections,math,sys,random
FR,KL=pickle.load(open('um.pkl','rb'))
D=86400000
def ms(t): return t//1000 if t>1e14 else t
spot={}
for f in os.listdir('spot'):
    s=f[:-5]; spot[s]={ms(k[0]):(k[1],k[2],k[3]) for k in json.load(open('spot/'+f))}
def spotname(p):
    for pre in ('1000000','1000',''):
        if p.startswith(pre) and p[len(pre):] in spot: return p[len(pre):]
perp={s:{ms(k[0]):k for k in v} for s,v in KL.items()}
fund=collections.defaultdict(dict)  # sym -> day -> sum funding paid in (day, day+1]
for s,v in FR.items():
    for t,r in v:
        t=ms(t); d=((t-1)//D)*D
        fund[s][d]=fund[s].get(d,0)+r
pairs=[s for s in perp if s.endswith('USDT') and spotname(s) and s in fund]
days=sorted({d for s in pairs for d in perp[s]})
def run(N=5,look=3,minvol=20e6,minf=0.0003,fee=0.0025,hold_bias=True,cap=1.5,start=None,end=None):
    eq=1.0;held=set();daily=[];curve=[]
    for i,d in enumerate(days):
        if start and d<start: continue
        if end and d>=end: continue
        cand=[]
        for s in pairs:
            pk=perp[s].get(d-D)
            if not pk or pk[5]<minvol: continue
            if d not in perp[s] or d not in spot[spotname(s)]: continue
            tr=sum(fund[s].get(d-j*D,None) is not None and fund[s][d-j*D] or 0 for j in range(1,look+1))
            if sum(1 for j in range(1,look+1) if (d-j*D) in fund[s])<look: continue
            cand.append((tr/look,s))
        cand.sort(reverse=True)
        # keep held names if still in top 2N (reduces turnover)
        top=[s for f,s in cand if f>=minf]
        keep={s for s in held if s in top[:2*N]} if hold_bias else set()
        new=list(keep)+[s for s in top if s not in keep][:max(0,N-len(keep))]
        new=set(new[:N])
        ch=len(new-held)+len(held-new)
        cost=ch*fee/2/N  # per-unit capital share; each name weight 1/N
        pnl=0
        for s in new:
            p=perp[s][d]; sp=spot[spotname(s)][d]
            r_sp=sp[1]/sp[0]-1; r_pp=p[4]/p[1]-1
            pnl+=(fund[s].get(d,0)+r_sp-r_pp)/N
        r=(pnl-cost)/cap if new or ch else 0
        eq*=1+r; daily.append(r); curve.append((d,eq,len(new)))
        held=new
    return eq,daily,curve
def stats(eq,daily,curve):
    n=len(daily); yrs=n/365
    peak=1;mdd=0;e=1
    for r in daily:
        e*=1+r;peak=max(peak,e);mdd=min(mdd,e/peak-1)
    m=sum(daily)/n; sd=(sum((x-m)**2 for x in daily)/n)**.5
    inv=sum(1 for c in curve if c[2]>0)/n
    return f"Rendite/Jahr {eq**(1/yrs)-1:+.1%}  maxDD {mdd:.1%}  Sharpe {m/sd*365**.5 if sd else 0:.1f}  investiert {inv:.0%}"
if __name__=='__main__':
    import datetime
    def T(y,m=1): return int(datetime.datetime(y,m,1,tzinfo=datetime.timezone.utc).timestamp()*1000)
    print(len(pairs),'pairs')
    for N in (3,5,10):
      for minf in (0.0001,0.0003,0.0006):
        for per in ((T(2023),T(2024,7)),(T(2024,7),T(2026,11))):
            eq,dl,cv=run(N=N,minf=minf,start=per[0],end=per[1])
            print(N,minf,datetime.datetime.utcfromtimestamp(per[0]/1000).date(),stats(eq,dl,cv))
