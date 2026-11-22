import numpy as np, json, numba
@numba.njit(cache=True)
def run(o,h,l,c,entry,keep,stop,tp,trail,maxh,cost,sslip,fund_h):
    n=len(c); pnl=np.zeros(n); pos=0; ep=0.0; ext=0.0; et=0; ntr=0; wins=0
    for t in range(1,n):
        if pos!=0:
            # mark from prev close
            ex=-1.0
            if pos==1:
                lv=-1e18
                if stop>0: lv=ep*(1-stop)
                if trail>0: lv=max(lv,ext*(1-trail))
                if lv>-1e17 and l[t]<=lv:
                    ex=min(o[t],lv)*(1-sslip)
                elif tp>0 and h[t]>=ep*(1+tp):
                    ex=max(o[t],ep*(1+tp))
            else:
                lv=1e18
                if stop>0: lv=ep*(1+stop)
                if trail>0: lv=min(lv,ext*(1+trail))
                if lv<1e17 and h[t]>=lv:
                    ex=max(o[t],lv)*(1+sslip)
                elif tp>0 and l[t]<=ep*(1-tp):
                    ex=min(o[t],ep*(1-tp))
            if pos==1: ext=max(ext,h[t])
            else: ext=min(ext,l[t])
            if pos==1: pnl[t]-=fund_h
            if ex<0:
                k=keep[t]
                if (k!=2 and k!=pos) or (maxh>0 and t-et>=maxh) or entry[t]==-pos: ex=c[t]
            if ex>0:
                pnl[t]+=pos*(ex/c[t-1]-1)-cost
                ntr+=1
                if pos*(ex/ep-1)>2*cost: wins+=1
                pos=0
            else:
                pnl[t]+=pos*(c[t]/c[t-1]-1)
        if pos==0 and entry[t]!=0 and t<n-1:
            pos=entry[t]; ep=c[t]; ext=c[t]; et=t; pnl[t]-=cost
    return pnl,ntr,wins
