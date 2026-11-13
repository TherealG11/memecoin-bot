import pickle, json, collections
D = pickle.load(open("toks.pkl","rb")); toks = D["toks"]
out=[]
for m,d in toks.items():
    tr=d["tr"]
    if not tr: continue
    mx=max(x[1] for x in tr)
    if mx < 395: continue
    tg=next(x[0] for x in tr if x[1]>=395)
    bs=collections.Counter()
    for x in tr:
        if x[2]=="buy": bs[x[4]]+=x[3]
    tot=sum(bs.values()) or 1
    cr=d.get("creator") or ""
    out.append(dict(mint=m, creator=cr, prior=d.get("prior") if cr else None, devpct=d.get("dev_tok",0)/1e7 if cr else None,
        created=d.get("created"), grad_ts=tg, curve_secs=tg-d.get("created",tg), buyers=len(bs), ntr=len(tr),
        top5=sum(sorted(bs.values())[-5:])/tot, devsold=bool(cr) and any(x[4]==cr and x[2]=="sell" for x in tr),
        symbol=d.get("symbol",""), last_curve_ts=tr[-1][0]))
json.dump(out, open("grads.json","w"))
print(len(out), "graduierte Coins;", sum(1 for o in out if o["creator"]), "mit bekanntem Dev")
import statistics as st
print("Kurvenzeit Median s:", st.median(o["curve_secs"] for o in out), " <60s:", sum(1 for o in out if o["curve_secs"]<60))
