import json,time,urllib.request,gzip,os,datetime as dt
G="https://api.geckoterminal.com/api/v2/networks/"
def get(url):
    for a in range(12):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"accept":"application/json"}),timeout=25) as r:
                d=json.load(r); time.sleep(2.1); return d
        except urllib.error.HTTPError as e:
            if e.code in (400,404): time.sleep(2.1); return None
            time.sleep(5+5*a)
        except Exception: time.sleep(5)
def info(net,addr):
    d=get(f"{G}{net}/tokens/{addr}/info")
    if not d: return None
    a=d["data"]["attributes"]; return {k:a.get(k) for k in ("symbol","holders","gt_score","mint_authority","freeze_authority")}

import gzip
done={json.loads(l)["pool"] for l in open("holders.jsonl")}
U=json.load(open("universe2.json"))
pools=[json.loads(l)["pool"] for l in gzip.open("ohlcv_h.jsonl.gz","rt")]
out=open("holders.jsonl","a")
for p in pools:
    if p in done: continue
    b=U.get(p,{}).get("base_addr")
    if b: out.write(json.dumps({"net":"solana","pool":p,"base":b,"info":info("solana",b)})+"\n"); out.flush()
print("fertig",flush=True)
