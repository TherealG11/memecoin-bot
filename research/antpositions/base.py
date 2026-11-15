import pickle, json, sys
sys.path.insert(0,".")
from feats import features
D=pickle.load(open("../safer/toks.pkl","rb"))["toks"]
LEVELS=(60,100,150,200,250,300,350)
out=[]
for m,d in D.items():
    if not d.get("creator") or not d["tr"]: continue
    tr=[(x[0],x[2],x[4],x[3],x[5],x[1]) for x in d["tr"]]   # -> (ts, kind, trader, sol, tok, mcap)
    for L in LEVELS:
        for i,x in enumerate(tr):
            if x[5]>=L and x[1]=="buy":
                if x[5]>L*1.25 or x[5]>=395: break
                f=features(tr[:i], x[0], x[5], d["created"], d["dev_tok"])
                if f: out.append(dict(mint=m, level=L, t=x[0], prior=d.get("prior",0), **f))
                break
json.dump(out, open("base_feats.json","w"))
print(len(out), "Entscheidungspunkte aus", len(D), "Coins")
