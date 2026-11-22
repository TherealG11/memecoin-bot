import numpy as np, pandas as pd, sys
from eng import run
from rules import load, sig
def port(D,fam,p,filt,st,tp,tr,mh,cost,ss,side=0,coins=None):
    M={}; nt=0
    for s,d in D.items():
        if coins and s not in coins: continue
        e,k=sig(d,fam,p,filt)
        if side: e=np.where(e==side,e,0)
        pnl,n,w=run(d.o.values,d.h.values,d.l.values,d.c.values,e,k,st,tp,tr,mh,cost,ss,0.0001/8)
        M[s]=pd.Series(pnl,index=d.index); nt+=n
    P=pd.DataFrame(M).mean(axis=1).fillna(0).resample('D').sum()
    return P,nt
def stats(P,a,b=None):
    x=P[a:b]; eq=x.cumsum(); return f"Jahr {x.sum()/len(x)*365:+6.1%}  Sharpe {x.mean()/x.std()*np.sqrt(365):4.2f}  MaxDD {(eq-eq.cummax()).min():+6.1%}"
