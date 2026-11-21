import pickle,collections,random,datetime,statistics as st
FR,KL=pickle.load(open('um.pkl','rb'))
D=86400000
def ms(t): return t//1000 if t>1e14 else t
perp={s:sorted([(ms(k[0]),)+tuple(k[1:]) for k in v]) for s,v in KL.items() if s.endswith('USDT') and v}
fund=collections.defaultdict(dict)
for s,v in FR.items():
    for t,r in v:
        t=ms(t); d=((t-1)//D)*D; fund[s][d]=fund[s].get(d,0)+r
T0=int(datetime.datetime(2023,2,1,tzinfo=datetime.timezone.utc).timestamp()*1000)
LAST=max(k[0] for v in perp.values() for k in v)
FEE=0.001  # taker 0.05% + slippage 0.05% per side
def trade(s,i,H,stop):
    k=perp[s]; e=k[i][4]  # short at close of day i
    f=0
    for j in range(i+1,min(i+1+H,len(k))):
        f+=fund[s].get(k[j][0],0)
        if stop and k[j][2]>=e*(1+stop):
            ex=max(e*(1+stop),k[j][1])*1.002  # gap risk + extra slip
            return -(ex/e-1)+f-2*FEE,True
        last=k[j][4]
    if i+1>=len(k): return None
    if i+H>=len(k) and k[-1][0]<LAST-2*D: # delisted early: closed at last price
        pass
    return -(last/e-1)+f-2*FEE,False
def new_listings():
    out=[]
    for s,k in perp.items():
        if k[0][0]>=T0: out.append(s)
    return out
def summ(name,R):
    R=[r for r in R if r is not None]
    if not R: print(name,'keine');return
    w=sum(1 for r in R if r>0)/len(R)
    m=st.mean(R); md=st.median(R)
    random.seed(1); bs=sorted(st.mean(random.choices(R,k=len(R))) for _ in range(500))
    print(f"{name}: n={len(R)} Mittel {m:+.1%} Median {md:+.1%} Gewinner {w:.0%} Band [{bs[12]:+.1%},{bs[487]:+.1%}] schlechtester {min(R):+.0%}")
if __name__=='__main__':
    NL=new_listings(); print(len(NL),'neue Perps seit Feb 2023')
    for day in (0,2,6):
      for H in (7,14,30):
        for stop in (None,0.5,1.0):
            R=[trade(s,day,H,stop)[0] if trade(s,day,H,stop) else None for s in NL if len(perp[s])>day+H]
            summ(f"Tag{day+1} H{H} Stop{stop}",R)
    # control: random established perps, random days
    random.seed(7); est=[s for s in perp if perp[s][0][0]<T0-180*D]
    for H in (7,14,30):
      for stop in (None,0.5):
        R=[]
        for _ in range(3000):
            s=random.choice(est); k=perp[s]
            idx=[i for i in range(len(k)-H) if k[i][0]>=T0]
            if not idx: continue
            t=trade(s,random.choice(idx),H,stop); R.append(t[0] if t else None)
        summ(f"Kontrolle alte Perps H{H} Stop{stop}",R)
