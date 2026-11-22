import json,gzip,sys,numpy as np,pandas as pd
sys.path.insert(0,'/home/user/lr')
from eng import run
from rules import sig
def frames(fn,opener):
    F={}
    for l in opener(fn,'rt'):
        r=json.loads(l); a=np.array(sorted(r['c']),dtype=float)
        if len(a)<400: continue
        df=pd.DataFrame(a[:,1:5],columns=list('ohlc'),index=pd.to_datetime(a[:,0],unit='s'))
        df=df[~df.index.duplicated()]; df=df.reindex(pd.date_range(df.index[0],df.index[-1],freq='h')).ffill()
        F[r['pool']]=df
    return F
RULES={'Ausbruch 7-Tage-Hoch, max 7 Tage':('breakout',168,0,0,0,0,168),
       'Ausbruch 3-Tage-Hoch, Stop 15 %, max 3 Tage':('breakout',72,0,.15,0,0,72),
       'Trend 24h/168h':('trend_state',(24,168),0,0,0,0,0),
       'Rücksetzer kaufen (z<-2.5, 48h), max 1 Tag':('meanrev',(48,2.5),0,.2,0,0,24)}
def test(F,cost=0.01,ss=0.01):
    out={}
    for p,d in F.items():
        row={'bh':d.c.iloc[-1]/d.c.iloc[0]-1}
        for nm,(fam,par,filt,st,tp,tr,mh) in RULES.items():
            e,k=sig(d,fam,par,filt); e=np.where(e==1,1,0).astype(np.int64)
            pnl,n,w=run(d.o.values,d.h.values,d.l.values,d.c.values,e,k,st,tp,tr,mh,cost,ss,0.0)
            row[nm]=pnl.sum(); row[nm+'_n']=n
        out[p]=row
    return pd.DataFrame(out).T
