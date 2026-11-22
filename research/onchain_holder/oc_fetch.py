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
out=open("holders.jsonl","a")
U=json.load(open("universe2.json"))
pools=[json.loads(l)["pool"] for l in gzip.open("ohlcv_h.jsonl.gz","rt")]
for p in pools:
    b=U.get(p,{}).get("base_addr")
    if b: out.write(json.dumps({"net":"solana","pool":p,"base":b,"info":info("solana",b)})+"\n"); out.flush()
print("sol done",flush=True)
MAJ={"WBNB","BNB","USDT","USDC","BUSD","ETH","BTCB","FDUSD","USD1","DAI","CAKE","WETH","XRP","DOGE","ADA","SOL","TUSD","USDe","U","lisUSD","slisBNB","asBNB","BTC","ZEC","PAXG","XAUt"}
now=time.time(); bp={}
for page in range(1,11):
    d=get(f"{G}bsc/pools?page={page}&sort=h24_volume_usd_desc&include=base_token,quote_token")
    if not d or not d.get("data"): break
    inc={x["id"]:x for x in d.get("included",[])}
    for p in d["data"]:
        a=p["attributes"]; bt=inc.get(p["relationships"]["base_token"]["data"]["id"],{}).get("attributes",{}); qt=inc.get(p["relationships"]["quote_token"]["data"]["id"],{}).get("attributes",{})
        if not a.get("pool_created_at"): continue
        age=(now-dt.datetime.fromisoformat(a["pool_created_at"].replace("Z","+00:00")).timestamp())/86400
        res=float(a.get("reserve_in_usd") or 0); sym=bt.get("symbol") or ""
        if age<7 or res<50000 or sym in MAJ or qt.get("symbol") not in ("WBNB","USDT","USDC","USD1"): continue
        ba=bt.get("address")
        if ba in bp and bp[ba]["res"]>=res: continue
        bp[ba]=dict(pool=a["address"],name=a["name"],age=age,res=res,base=ba,sym=sym)
print("bsc pools",len(bp),flush=True)
json.dump(bp,open("bsc_universe.json","w"))
oh=open("bsc_ohlcv.jsonl","a")
for ba,p in bp.items():
    d=get(f"{G}bsc/pools/{p['pool']}/ohlcv/hour?aggregate=1&limit=1000&currency=usd")
    if d: oh.write(json.dumps({"pool":p["pool"],"c":d["data"]["attributes"]["ohlcv_list"]})+"\n"); oh.flush()
    out.write(json.dumps({"net":"bsc","pool":p["pool"],"base":ba,"info":info("bsc",ba)})+"\n"); out.flush()
print("bsc done",flush=True)
