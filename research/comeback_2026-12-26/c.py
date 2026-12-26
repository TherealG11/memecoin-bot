import json,statistics as st,random
exec(open("/home/user/w/b.py").read().split("for d in(.5,.7,.8)")[0])
src=open("/home/user/w/b.py").read();exec(src[src.index("def tr("):src.index("for d in(.3,.5,.6,.7)")])
# Zyklen: Zwischenhoch H; Fall auf <=(1-d)H = Signal; Comeback = zwei Schluesse >= Ziel; danach neues Zwischenhoch
def sig(c,d,mode):
    A=ath(c);out=[];H=0;st_="up";n=0
    for i in range(1,len(c)):
        cl=min(c[i][4],c[i-1][4])
        if A[i]<1e6:continue
        if st_=="up":
            H=max(H,cl, A[i] if H==0 else 0)
            if c[i][4]<=(1-d)*H:
                out.append((i,n));st_="dn";lo=c[i][4]
        else:
            lo=min(lo,c[i][4])
            ok=cl>=1e6 if mode=="1M" else cl>=.8*H if mode=="80%" else cl>=2*lo
            if ok:n+=1;st_="up";H=cl
    return out
for mode in("1M","80%","2x"):
  for d in(.5,.6,.4):
    S={m:sig(c,d,mode) for m,c in B.items()}
    # naechstes Comeback nach Signal?
    for lab,f in(("0 Comebacks",lambda n:n==0),(">=1",lambda n:n>=1),(">=2",lambda n:n>=2)):
        ev=[(m,i,n) for m in B for i,n in S[m] if f(n) and i+1<len(B[m])]
        again=sum(any(k==n+1 for _,k in S[m]) for m,i,n in ev)
        ln=f"{mode} dip{d} {lab}: {len(ev)} Signale {len({e[0] for e in ev})} Coins, "
        for s,tp,mh in((.3,.5,168),(.3,1,168),(.5,1,336)):
            by={}
            for m,i,n in ev:by.setdefault(m,[]).append(tr(B[m],i,s,tp,mh))
            R=[r for v in by.values() for r in v]
            if len(R)<4:continue
            random.seed(1);ks=list(by);bs=sorted(st.mean([r for k in random.choices(ks,k=len(ks)) for r in by[k]]) for _ in range(1000))
            ln+=f"| {s}/{tp}: tr {sum(r>0 for r in R)/len(R):.0%} avg {st.mean(R):+.0%} [{bs[50]:+.0%},{bs[950]:+.0%}] "
        print(ln)
    if d==.5 and mode=="1M":
        # Anteil mit weiterem Comeback >=1M nach Signal
        for lab,f in(("0",lambda n:n==0),(">=1",lambda n:n>=1)):
            e=[(m,i) for m in B for i,n in S[m] if f(n)]
            print("   wieder >=1M nach Signal",lab,sum(any(min(B[m][j][4],B[m][j+1][4])>=1e6 for j in range(i+1,len(B[m])-1)) for m,i in e),"/",len(e),[(sy(m),round(B[m][i][4]/1e3)) for m,i in e] if lab!="0" else "")
