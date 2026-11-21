from listing import *
import datetime
NL=new_listings()
def yr(t): return datetime.datetime.utcfromtimestamp(t/1000).year
est=[s for s in perp if perp[s][0][0]<T0]
print(len(est),'alte Perps')
for day,H,stop in ((0,14,0.5),(0,14,1.0),(2,14,0.5),(0,30,0.5),(0,7,0.5)):
    by=collections.defaultdict(list)
    for s in NL:
        if len(perp[s])>day+1:
            t=trade(s,day,H,stop)
            if t: by[yr(perp[s][day][0])].append(t[0])
    print(f"== Neu: Tag{day+1} H{H} Stop{stop}")
    for y in sorted(by): summ(f"  {y}",by[y])
    # control: old perps, entry on same calendar days as new listings
    R=collections.defaultdict(list); random.seed(3)
    for s in NL:
        t0=perp[s][day][0] if len(perp[s])>day else None
        if not t0: continue
        for _ in range(3):
            o=random.choice(est); idx=[i for i,k in enumerate(perp[o]) if k[0]==t0]
            if idx:
                t=trade(o,idx[0],H,stop)
                if t: R[yr(t0)].append(t[0])
    for y in sorted(R): summ(f"  Kontrolle alte Perps, gleiche Tage {y}",R[y])
# funding share
f=[];
for s in NL:
    k=perp[s]; f.append(sum(fund[s].get(k[j][0],0) for j in range(1,min(15,len(k)))))
print('Funding fuer Short in 14 Tagen: Mittel %+.2f%% Median %+.2f%%'%(st.mean(f)*100,st.median(f)*100))
