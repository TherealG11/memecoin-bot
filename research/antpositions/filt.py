import json, statistics as st, random, collections, sys
src=open("../safer/an_ant2.py").read().split("def stats")[0]
import os; os.chdir("../safer"); exec(src); os.chdir("../ant")
B=json.load(open("base_feats.json"))
random.seed(5)
def stats(v,cost):
    v=[x-cost for x in v]
    if len(v)<8: return f"n={len(v)}"
    b=sorted(st.mean(random.choices(v,k=len(v))) for _ in range(400))
    return f"n={len(v):<4} Gewinner {100*sum(1 for x in v if x>0)/len(v):3.0f} %  Schnitt {100*st.mean(v):+6.1f} %  Band [{100*b[10]:+.0f}, {100*b[389]:+.0f}]"
F={
 "alle Entscheidungspunkte": lambda f:True,
 "seine Art Coin (viel Handel, breit verteilt)": lambda f:f["buyers300"]>=60 and f["top5share"]<=0.35 and f["trades60"]>=80,
 "dasselbe, gelockert (Datenlücken)": lambda f:f["buyers300"]>=30 and f["top5share"]<=0.4 and f["trades60"]>=40,
 "gelockert + Verkaufsquote >= 0,65": lambda f:f["buyers300"]>=30 and f["top5share"]<=0.4 and f["trades60"]>=40 and f["sellratio300"]>=0.65,
 "gelockert + Alter >= 60 s": lambda f:f["buyers300"]>=30 and f["top5share"]<=0.4 and f["trades60"]>=40 and f["age"]>=60,
 "gelockert + Erst-Dev": lambda f:f["buyers300"]>=30 and f["top5share"]<=0.4 and f["trades60"]>=40 and f["prior"]==0,
}
EX={"seine Regel (10 s / +5 %, dann Trailing 30)":dict(scratch=(10,0.05)), "nur Trailing 30":{}}
for fn,cond in F.items():
    pts=[b for b in B if cond(b)]
    print(f"\n== {fn}: {len(pts)} Einstiege aus {len({p['mint'] for p in pts})} Coins, Niveaus {dict(sorted(collections.Counter(p['level'] for p in pts).items()))}")
    for en,kw in EX.items():
        for fill in ("stop","close"):
            r=[]
            for p in pts:
                d=real.get(p["mint"])
                if not d: continue
                j=idx_at(d,p["t"]+L)
                if d["tr"][j][1]>=GRAD: continue
                a,_=sim(p["mint"],d,j,fill=fill,**kw)
                if a is not None: r.append(a)
            print(f"  {en:<44} Stop={fill:<5} 10 % Kosten: {stats(r,0.10)} | 4 % Kosten: Schnitt {100*(st.mean(r)-0.04):+.1f} %" if r else "  -")
