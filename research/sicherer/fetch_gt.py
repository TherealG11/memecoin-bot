import json, time, urllib.request, os, datetime as dt
B="https://api.geckoterminal.com/api/v2/networks/solana"
def get(url):
    for a in range(25):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"accept":"application/json"}), timeout=25) as r:
                d=json.load(r); time.sleep(1.6); return d
        except urllib.error.HTTPError as e:
            if e.code==404: time.sleep(1.6); return None
            time.sleep(3)
        except Exception:
            time.sleep(4)
    return None
grads=json.load(open("grads.json"))
pools={}
if os.path.exists("pools.json"): pools=json.load(open("pools.json"))
else:
    for i in range(0,len(grads),30):
        d=get(f"{B}/tokens/multi/"+",".join(g["mint"] for g in grads[i:i+30])+"?include=top_pools")
        inc={p["id"]:p for p in (d or {}).get("included",[])}
        for t in (d or {}).get("data",[]):
            ps=[inc[x["id"]] for x in t["relationships"]["top_pools"]["data"] if x["id"] in inc]
            ps=[p for p in ps if p["relationships"]["dex"]["data"]["id"]=="pumpswap"]
            if ps:
                p=min(ps,key=lambda p:p["attributes"]["pool_created_at"]); a=p["attributes"]
                pools[t["attributes"]["address"]]=dict(pool=a["address"], pool_created=a["pool_created_at"], fdv_now=a.get("fdv_usd"),
                    reserve_now=a.get("reserve_in_usd"), vol24=(a.get("volume_usd") or {}).get("h24"))
        print("pools", i, len(pools), flush=True)
    json.dump(pools, open("pools.json","w"))
done=set()
if os.path.exists("gt.jsonl"):
    keep=[l for l in open("gt.jsonl") if "candles15" in l]
    open("gt.jsonl","w").writelines(keep)
    done={json.loads(l)["mint"] for l in keep}
out=open("gt.jsonl","a")
for n,g in enumerate(grads):
    m=g["mint"]
    if m in done: continue
    rec={"mint":m,"pool":None,"candles":[],"candles15":[]}
    if m in pools:
        rec.update(pools[m])
        t0=int(dt.datetime.fromisoformat(rec["pool_created"].replace("Z","+00:00")).timestamp())
        o=get(f"{B}/pools/{rec['pool']}/ohlcv/minute?aggregate=1&before_timestamp={t0+1000*60}&limit=1000&currency=usd&token=base")
        rec["candles"]=((o or {}).get("data") or {}).get("attributes",{}).get("ohlcv_list",[])
        o=get(f"{B}/pools/{rec['pool']}/ohlcv/minute?aggregate=15&limit=1000&currency=usd&token=base")
        rec["candles15"]=((o or {}).get("data") or {}).get("attributes",{}).get("ohlcv_list",[])
    out.write(json.dumps(rec)+"\n"); out.flush()
    print(n, m[:8], len(rec["candles"]), len(rec["candles15"]), flush=True)
print("FERTIG")
