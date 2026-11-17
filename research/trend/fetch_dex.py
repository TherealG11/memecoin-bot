import json, time, urllib.request
U=json.load(open("/mnt/project-files/memecoin-bot/research/etabliert/universe2.json"))
out=open("dex_daily.jsonl","w")
for n,(addr,m) in enumerate(U.items()):
    u=f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{addr}/ohlcv/day?limit=1000&currency=usd&token=base"
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"accept":"application/json"}),timeout=60) as r: d=json.load(r); break
        except Exception as e: time.sleep(4+4*a); d=None
    L=sorted(d["data"]["attributes"]["ohlcv_list"]) if d else []
    out.write(json.dumps({"pool":addr,"name":m["name"],"reserve":m.get("reserve"),"c":L})+"\n"); out.flush()
    if n%25==0: print(n,len(L),flush=True)
    time.sleep(2.1)
print("FERTIG")
