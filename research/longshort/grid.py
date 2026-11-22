import numpy as np, pandas as pd, itertools, pickle, sys, multiprocessing as mp
from eng import run
from rules import load, sig
G=sys.argv[1]
if G=='big':
    D=load('h1.json'); COST=0.0008; SS=0.0005; SPLIT='2023-01-01'
else:
    D=load('h1m.json'); D['DOGEUSDT']=load('h1.json')['DOGEUSDT']; COST=0.0015; SS=0.002; SPLIT='2024-07-01'
FUND=0.0001/8
IDX=pd.date_range(min(d.index[0] for d in D.values()),max(d.index[-1] for d in D.values()),freq='h')
PAR=[('breakout',n) for n in (12,24,48,96,168,336)]+[('trend_state',p) for p in ((6,24),(12,48),(24,96),(24,168),(48,336),(72,504))]\
   +[('meanrev',(n,z)) for n in (24,48,96,168) for z in (1.5,2,2.5,3)]+[('mom',L) for L in (6,12,24,48,72,168)]
EX={'none':(0,0,0),'s1':(.01,0,0),'s2':(.02,0,0),'s3':(.03,0,0),'s1t2':(.01,.02,0),'s2t4':(.02,.04,0),'s3t6':(.03,.06,0),
    's2tr3':(.02,0,.03),'s1tr2':(.01,0,.02),'tr5':(0,0,.05)}
MH=(0,48,168)
def job(a):
    fam,p,filt=a; S={s:sig(d,fam,p,filt) for s,d in D.items()}; res=[]
    for ex,(st,tp,tr) in EX.items():
        for mh in MH:
            if fam=='mom': 
                if mh: continue
                mh2=p
            else: mh2=mh
            M=pd.DataFrame(index=IDX); ntr=0; w=0
            for s,d in D.items():
                e,k=S[s]
                pnl,n,ww=run(d.o.values,d.h.values,d.l.values,d.c.values,e,k,st,tp,tr,mh2,COST,SS,FUND)
                M[s]=pd.Series(pnl,index=d.index); ntr+=n; w+=ww
            port=M.mean(axis=1).fillna(0); dly=port.resample('D').sum()
            r={'fam':fam,'p':p,'filt':filt,'ex':ex,'mh':mh2,'ntr':ntr,'win':w/max(ntr,1)}
            for nm,sl in (('is',dly[:SPLIT]),('oos',dly[SPLIT:])):
                yrs=len(sl)/365; r[nm+'_ann']=sl.sum()/yrs; r[nm+'_sh']=sl.mean()/(sl.std()+1e-12)*np.sqrt(365)
                eq=sl.cumsum(); r[nm+'_dd']=(eq-eq.cummax()).min()
            r['yr']=dly.groupby(dly.index.year).sum().round(3).to_dict()
            res.append((r,dly))
    return res
if __name__=='__main__':
    A=[(f,p,fl) for f,p in PAR for fl in (0,1)]
    with mp.Pool(4) as pool: R=sum(pool.map(job,A),[])
    pickle.dump(R,open(f'res_{G}.pkl','wb'))
    df=pd.DataFrame([r for r,_ in R]); df.to_csv(f'res_{G}.csv',index=False); print(len(df))
