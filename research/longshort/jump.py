import numpy as np,pandas as pd,json,gzip,sys
def trades(df,L,thr,tp,sl,maxh,c_side,sslip):
    o,h,l,c=df.o.values,df.h.values,df.l.values,df.c.values; n=len(c)
    r=np.full(n,np.nan); r[L:]=c[L:]/c[:-L]-1
    out=[]; t=L
    while t<n-1:
        if r[t]>=thr:
            ep=c[t]; res=None
            for j in range(t+1,min(t+1+maxh,n)):
                st=ep*(1-sl); tg=ep*(1+tp)
                if l[j]<=st: res=(min(o[j],st)*(1-sslip)/ep-1,'stop'); break
                if h[j]>=tg: res=(max(o[j],tg)/ep-1 if o[j]>tg else tp,'ziel'); break
            if res is None: j=min(t+maxh,n-1); res=(c[j]/ep-1,'zeit')
            out.append((df.index[t],res[0]-2*c_side,res[1])); t=j+1
        else: t+=1
    return out
def summ(T):
    if not T: return dict(n=0)
    x=np.array([a[1] for a in T]); k=[a[2] for a in T]
    return dict(n=len(x),ziel=k.count('ziel')/len(x),stop=k.count('stop')/len(x),zeit=k.count('zeit')/len(x),ev=x.mean(),med=np.median(x))
