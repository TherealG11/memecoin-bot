import json,statistics as st,random
B=json.load(open("/home/user/w/big.json"));J=json.load(open("/home/user/w/j.json"))
def ath(c):
    a=0;cv=0;o=[]
    for i,x in enumerate(c):
        cv+=x[5]
        if i and cv>=3e5:a=max(a,min(x[4],c[i-1][4]))
        o.append(a)
    return o
sy=lambda m:J[m]["symbol"]
now=[(sy(m),J[m]["mcap"]) for m in B if (J[m].get("mcap")or 0)>=1e6];print("heute >=1M",now, "heute <10K",sum((J[m].get("mcap")or 0)<1e4 for m in B),"<100K",sum((J[m].get("mcap")or 0)<1e5 for m in B))
for d in(.5,.7,.8):
    n=bk=0;who=[];nh=0;age=[]
    for m,c in B.items():
        A=ath(c);i=next((i for i in range(len(c)) if A[i]>=1e6 and c[i][4]<=min((1-d)*A[i],1e6*.7)),None)
        if i is None:continue
        n+=1;age.append((c[i][0]-c[0][0])/3600)
        # zurueck: zwei Stundenschluesse >=1M
        j=next((j for j in range(i+1,len(c)-1) if min(c[j][4],c[j+1][4])>=1e6),None)
        if j:bk+=1;who.append((sy(m),round(c[i][4]/1e3),round((c[j][0]-c[i][0])/3600),round(min(x[4] for x in c[i:j+1])/1e3)))
    print(f"-{d:.0%} & <700K: {n}, zurueck >=1M: {bk}",who,"median Alter h",st.median(age))
def tr(c,i,s,tp,mh,k=.015):
    e=c[i+1][1];t0=c[i+1][0]
    for j in range(i+1,len(c)):
        o,h,l,cl=c[j][1:5]
        if l<=e*(1-s):return min(o,e*(1-s))*(1-k)/(e*(1+k))-1
        if h>=e*(1+tp):return max(o,e*(1+tp))*(1-k)/(e*(1+k))-1
        if c[j][0]-t0>=mh*3600:return cl*(1-k)/(e*(1+k))-1
    return c[-1][4]*(1-k)/(e*(1+k))-1
for d in(.3,.5,.6,.7):
  for minage in(0,72,168):
    for s,tp,mh in((.3,.5,168),(.3,1,168),(.5,1,336)):
        R=[]
        for m,c in B.items():
            A=ath(c);i=next((i for i in range(len(c)-1) if A[i]>=1e6 and c[i][4]<=(1-d)*A[i] and c[i][4]>=2e5 and (c[i][0]-c[0][0])>=minage*3600),None)
            if i is not None:R.append(tr(c,i,s,tp,mh))
        if len(R)<3:print(d,minage,len(R));continue
        random.seed(1);b=sorted(st.mean(random.choices(R,k=len(R))) for _ in range(2000))
        print(f"dip{d} alter>={minage}h stop{s} ziel{tp}: n={len(R)} treffer {sum(r>0 for r in R)/len(R):.0%} avg {st.mean(R):+.0%} [{b[100]:+.0%},{b[1900]:+.0%}]")
