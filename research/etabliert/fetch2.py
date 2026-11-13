import json, time, urllib.request, os, datetime as dt
B="https://api.geckoterminal.com/api/v2/networks/solana"
def get(url):
    for a in range(25):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"accept":"application/json"}), timeout=25) as r:
                d=json.load(r); time.sleep(1.6); return d
        except urllib.error.HTTPError as e:
            if e.code in (400,404): time.sleep(1.6); return None
            time.sleep(3)
        except Exception:
            time.sleep(4)
    return None
MAJ={"SOL","USDC","USDT","USDG","WBTC","cbBTC","JitoSOL","mSOL","ETH","WETH","PYUSD","USD1","JLP","bSOL","jupSOL","EURC","USDS","FDUSD","BNSOL","dSOL","zBTC","ZEC","PAXG","XAUt","JUP","CASH","JupUSD","WSOL","INF","USDe","sUSD"}
now=time.time()
pools={}
if os.path.exists("universe2.json"): pools=json.load(open("universe2.json"))
else:
    for dex in ("pumpswap","raydium","raydium-clmm","meteora","meteora-damm-v2","orca"):
        for page in range(1,11):
            d=get(f"{B}/dexes/{dex}/pools?page={page}&sort=h24_volume_usd_desc&include=base_token,quote_token")
            if not d or not d.get("data"): break
            inc={x["id"]:x for x in d.get("included",[])}
            for p in d["data"]:
                a=p["attributes"]; bt=inc.get(p["relationships"]["base_token"]["data"]["id"],{}).get("attributes",{}); qt=inc.get(p["relationships"]["quote_token"]["data"]["id"],{}).get("attributes",{})
                if not a.get("pool_created_at"): continue
                age=(now-dt.datetime.fromisoformat(a["pool_created_at"].replace("Z","+00:00")).timestamp())/86400
                res=float(a.get("reserve_in_usd") or 0); sym=bt.get("symbol") or ""
                if age<7 or res<50000 or sym in MAJ or qt.get("symbol") not in ("SOL","USDC"): continue
                pools[a["address"]]=dict(name=a["name"], age=age, reserve=res, fdv=float(a.get("fdv_usd") or 0), vol24=float((a.get("volume_usd") or {}).get("h24") or 0), dex=dex, base=sym, base_addr=bt.get("address"), quote=qt.get("symbol"))
            print(dex, page, len(pools), flush=True)
    # je Coin nur der Pool mit dem meisten Volumen
    best={}
    for a,p in pools.items():
        if p["base_addr"] not in best or pools[best[p["base_addr"]]]["vol24"]<p["vol24"]: best[p["base_addr"]]=a
    pools={a:pools[a] for a in best.values()}
    json.dump(pools, open("universe2.json","w"))
print(len(pools),"Pools im Universum", flush=True)
done=set()
if os.path.exists("ohlcv_h.jsonl"): done={json.loads(l)["pool"] for l in open("ohlcv_h.jsonl")}
out=open("ohlcv_h.jsonl","a")
for n,(addr,p) in enumerate(sorted(pools.items(), key=lambda kv:-kv[1]["vol24"])[:300]):
    if addr in done: continue
    o=get(f"{B}/pools/{addr}/ohlcv/hour?aggregate=1&limit=1000&currency=usd&token=base")
    c=((o or {}).get("data") or {}).get("attributes",{}).get("ohlcv_list",[])
    out.write(json.dumps({"pool":addr,"c":c})+"\n"); out.flush()
    print(n, p["name"], len(c), flush=True)
print("FERTIG")
