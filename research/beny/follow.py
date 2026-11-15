import json, statistics as st, random, bisect
A="AXgzGEvbgaFeb1xhdXkQc5D5CehZUa89ci2F9ugQPLaA"
R=[json.loads(l) for l in open("ctx.jsonl")]
random.seed(2)
def band(r):
    bs=sorted(st.mean(random.choices(r,k=len(r))) for _ in range(300)); return f"{100*bs[7]:.1f}..{100*bs[292]:.1f}"
rows=[]
for r in R:
    tr=[x for x in r["tr"] if x[3]!=A]; own=[x for x in r["tr"] if x[3]==A]
    ob=[x for x in own if x[2]=="buy"]; os_=[x for x in own if x[2]=="sell"]
    if not ob or not os_ or len(tr)<5: continue
    rows.append((r,tr,ob[0],os_[-1]))
print("Coins mit Kauf und Verkauf in den Daten:",len(rows))
his=[(o_s[4]-o_b[4])/o_b[4] for r,tr,o_b,o_s in rows]
his_net=[r["pnl"]/r["cost"] for r,tr,o_b,o_s in rows]
print(f"seine Kurve brutto (Handelsbetrag) {100*st.mean(his):.2f}%  netto inkl. aller Gebühren {100*st.mean(his_net):.2f}%  -> seine Kosten ~{100*(st.mean(his)-st.mean(his_net)):.1f}% pro Runde")
ts_cache={}
for L in (0.0,0.4,1.0,2.0):
    res=[]
    for r,tr,o_b,o_s in rows:
        ts=[x[0] for x in tr]
        e=bisect.bisect_left(ts,o_b[0]+L) if L>0 else bisect.bisect_right(ts,o_b[0])-0
        # Einstieg: erster fremder Trade ab seinem Kauf + L (bei L=0: sein eigener Preis)
        if L==0: pe=o_b[6]
        else:
            if e>=len(tr): continue
            pe=tr[e][6]
        x=bisect.bisect_left(ts,o_s[0]+L)
        if x>=len(tr): x=len(tr)-1
        px=tr[x][6] if L>0 else o_s[6]
        res.append(px/pe-1)
    print(f"Nachfolgen {L}s nach ihm, raus {L}s nach seinem Verkauf: n={len(res)} brutto {100*st.mean(res):.2f}% (Band {band(res)}), median {100*st.median(res):.2f}%")
