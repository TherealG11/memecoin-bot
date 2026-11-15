import pickle, bisect, statistics as st, random, sys
D=pickle.load(open("../safer/toks.pkl","rb"))["toks"]
def run(thr=0.4, win=3, nb=6, L=1.0, H=4.0, cost=0.06, lo=40, hi=395, cool=60):
    res=[]
    for m,d in D.items():
        tr=d["tr"]
        if len(tr)<20: continue
        ts=[x[0] for x in tr]; last=-1e18
        for j in range(len(tr)):
            t,mc=tr[j][0],tr[j][1]
            if t<last+cool or not (lo<=mc<hi): continue
            k=bisect.bisect_left(ts,t-win)
            if k>=j: continue
            base=tr[k][1]
            if mc/base-1<thr: continue
            nbuy=sum(1 for x in tr[k:j+1] if x[2]=="buy")
            if nbuy<nb: continue
            e=bisect.bisect_left(ts,t+L)
            if e>=len(tr): break
            pe=tr[e][1]
            if pe>=395: last=t; continue
            x=bisect.bisect_left(ts,tr[e][0]+H)
            if x>=len(tr): x=len(tr)-1
            px=tr[x][1]
            if tr[x][0]-tr[e][0]>H+30: px=tr[x][1]  # Lücke: nimm, was da ist
            res.append(px/pe-1-cost); last=t
    return res
def show(name,r):
    if not r: print(name,"keine"); return
    bs=[st.mean(random.choices(r,k=len(r))) for _ in range(300)]; bs.sort()
    print(f"{name:40s} n={len(r):5d} mittel {100*st.mean(r):6.2f}%  median {100*st.median(r):6.2f}%  gewinner {100*sum(x>0 for x in r)/len(r):4.1f}%  band {100*bs[7]:6.2f}..{100*bs[292]:6.2f}")
random.seed(1)
show("ohne Kosten, L=0 (Signalpreis), H=4",run(L=0.0,cost=0))
for L in (0.5,1.0,2.0):
    for H in (2,4,8,30):
        show(f"L={L}s H={H}s Kosten 0",run(L=L,H=H,cost=0))
for c in (0.03,0.06):
    show(f"L=1 H=4 Kosten {c}",run(L=1,H=4,cost=c))
for thr,nb in ((0.2,4),(0.6,8),(1.0,10)):
    show(f"thr {thr} nb {nb} L=1 H=4 Kosten 0",run(thr=thr,nb=nb,L=1,H=4,cost=0))

def run2(thr=0.4, win=3, nb=6, L=0.5, trail=0.08, maxh=8, cost=0.0, lo=40, hi=395, cool=60):
    res=[]
    for m,d in D.items():
        tr=d["tr"]
        if len(tr)<20: continue
        ts=[x[0] for x in tr]; last=-1e18
        for j in range(len(tr)):
            t,mc=tr[j][0],tr[j][1]
            if t<last+cool or not (lo<=mc<hi): continue
            k=bisect.bisect_left(ts,t-win)
            if k>=j or mc/tr[k][1]-1<thr: continue
            if sum(1 for x in tr[k:j+1] if x[2]=="buy")<nb: continue
            e=bisect.bisect_left(ts,t+L)
            if e>=len(tr): break
            pe=tr[e][1]; te=tr[e][0]
            if pe>=395: last=t; continue
            peak=pe; px=None
            for x in tr[e+1:]:
                if x[0]>te+maxh: px=x[1]; break
                peak=max(peak,x[1])
                if x[1]<=peak*(1-trail): px=x[1]; break
            if px is None: px=tr[-1][1]
            res.append(px/pe-1-cost); last=t
    return res
if __name__=="__main__" and len(sys.argv)>1:
    for L in (0.5,1.0):
        for tr_,mh in ((0.05,8),(0.08,8),(0.12,8),(0.08,20),(0.15,30)):
            show(f"Trailing {tr_} max {mh}s L={L} Kosten 0",run2(L=L,trail=tr_,maxh=mh))
