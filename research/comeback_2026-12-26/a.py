import json,gzip,urllib.request,statistics as st,random,time,os
P="/mnt/project-files/memecoin-bot/research/rueckfall/ohlcv_stunde_1M_kandidaten.jsonl.gz"
D={}
for l in gzip.open(P,"rt"):
    d=json.loads(l);D[d["mint"]]=d
C={}
for m,d in D.items():
    c=sorted(d["c"])
    if len(c)<5 or not m.endswith("pump"):continue
    c=[(x[0],)+tuple(v*1e9 for v in x[1:5])+(x[5],) for x in c]
    if c[0][4]>1.5e6:continue
    C[m]=c
def ath(c):
    a=0;cv=0;out=[]
    for i,x in enumerate(c):
        cv+=x[5]
        if i and cv>=3e5:a=max(a,min(x[4],c[i-1][4]))
        out.append(a)
    return out
big={m:c for m,c in C.items() if ath(c)[-1]>=1e6}
print("roh",len(D),len(C),"1M+ vor Jupiter-Abgleich",len(big),flush=True)
J={};ms=list(big)
for i in range(0,len(ms),100):
    for a in range(5):
        try:
            for t in json.load(urllib.request.urlopen("https://lite-api.jup.ag/tokens/v2/search?query="+",".join(ms[i:i+100]),timeout=30)):J[t["id"]]=t
            break
        except Exception as e:print(e);time.sleep(3)
print("jup",len(J), "letzte Kerze", time.strftime("%F",time.gmtime(max(c[-1][0] for c in big.values()))))
# Fantasiekurse: Hoch >200 Mio raus; Listen mit Peaks zeigen
for m,c in sorted(big.items(),key=lambda z:-ath(z[1])[-1]):
    t=J.get(m,{});print(m[:6],t.get("symbol"),f"ath {ath(c)[-1]/1e6:.2f}M kerzen_ende {c[-1][4]/1e3:.0f}K heute {(t.get('mcap') or 0)/1e3:.0f}K vol {sum(x[5] for x in c)/1e6:.1f}M tage {(c[-1][0]-c[0][0])/86400:.0f}")
json.dump({m:c for m,c in big.items()},open("big.json","w"));json.dump(J,open("j.json","w"))
