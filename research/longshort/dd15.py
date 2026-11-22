import numpy as np,pandas as pd
from eng import run
from rules import load,sig
def coin_pnl(D,fam,p,filt,mh,cost,ss,tv):
    M={}
    for s,d in D.items():
        e,k=sig(d,fam,p,filt); e=np.where(e==1,1,0).astype(np.int64)
        pnl,_,_=run(d.o.values,d.h.values,d.l.values,d.c.values,e,k,0,0,0,mh,cost,ss,0.0001/8)
        x=pd.Series(pnl,index=d.index)
        if tv:
            vol=d.c.pct_change().rolling(24*30).std().mul(np.sqrt(24*365)).shift(1)
            x=x*np.minimum(1,tv/vol).fillna(0)
        M[s]=x
    return pd.DataFrame(M).mean(axis=1).fillna(0).resample('D').sum()
def dd(x): eq=(1+x).cumprod(); return (eq/eq.cummax()-1).min()
CFG=[('Ausbruch 7 Tage','breakout',168,1,168),('Ausbruch 14 Tage','breakout',336,1,168),('Ausbruch 14 Tage offen','breakout',336,1,0),
     ('Trend 1T/1W','trend_state',(24,168),1,0),('Trend 2T/2W','trend_state',(48,336),1,0),('Trend 3T/3W','trend_state',(72,504),1,0)]
for g,fn,cost,ss,split in (('GROSS','h1.json',.0008,.0005,'2023-01-01'),('MEME','h1m.json',.0015,.002,'2024-07-01')):
    D=load(fn)
    if g=='MEME': D['DOGEUSDT']=load('h1.json')['DOGEUSDT']
    for nm,fam,p,f,mh in CFG:
        for tv in (0,0.5):
            P=coin_pnl(D,fam,p,f,mh,cost,ss,tv); IS=P[:split]; OOS=P[split:]
            # scale k so that IS DD = -15% (search)
            ks=np.linspace(0.05,3,300); k=max([k for k in ks if dd(IS*k)>=-0.15] or [0.05])
            o=OOS*k; eq=(1+o).cumprod(); yrs=len(o)/365
            yr=(o.groupby(o.index.year).apply(lambda z:(1+z).prod()-1)).round(3).to_dict()
            print(f"{g:5} {nm:22} voltarget={tv} Faktor {k:4.2f} | OOS pro Jahr {eq.iloc[-1]**(1/yrs)-1:+6.1%} MaxDD {dd(o):+6.1%} | 200->{200*eq.iloc[-1]:.0f} | {yr}",flush=True)
