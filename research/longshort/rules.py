import numpy as np, pandas as pd
def load(fn):
    D=json.load(open(fn)) if False else __import__('json').load(open(fn))
    out={}
    for s,r in D.items():
        a=np.array(r); df=pd.DataFrame(a[:,1:5],columns=list('ohlc'),index=pd.to_datetime(a[:,0],unit='s'))
        df=df[~df.index.duplicated()]
        df=df.reindex(pd.date_range(df.index[0],df.index[-1],freq='h')).ffill()
        out[s]=df
    return out
def sig(df,fam,p,filt):
    c=df.c; h=df.h; l=df.l
    if fam=='breakout':
        N=p; hi=h.rolling(N).max().shift(1); lo=l.rolling(N).min().shift(1)
        e=np.where(c>hi,1,np.where(c<lo,-1,0)); k=np.full(len(c),2)
    elif fam=='trend':
        f,s=p; d=np.sign(c.rolling(f).mean()-c.rolling(s).mean()).fillna(0).values.astype(int)
        e=d.copy(); prev=np.r_[0,d[:-1]]; e=np.where(d!=prev,d,0)  # enter on cross only
        k=d
    elif fam=='trend_state':
        f,s=p; d=np.sign(c.rolling(f).mean()-c.rolling(s).mean()).fillna(0).values.astype(int); e=d; k=d
    elif fam=='meanrev':
        N,z=p; m=c.rolling(N).mean(); sd=c.rolling(N).std(); zz=((c-m)/sd).values
        e=np.where(zz<-z,1,np.where(zz>z,-1,0)); k=np.where(zz<0,1,np.where(zz>0,-1,0))
    elif fam=='mom':
        L=p; r=c.pct_change(L).values; e=np.nan_to_num(np.sign(r)).astype(int); k=e
    e=np.asarray(e).astype(np.int64); k=np.asarray(k).astype(np.int64)
    if filt:
        dm=(c>c.rolling(24*50).mean()).values
        e=np.where((e==1)&~dm,0,np.where((e==-1)&dm,0,e))
    return e,k
