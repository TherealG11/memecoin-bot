import json, time, urllib.request, sys
SYMS=sys.argv[1].split(",")
out={}
for s in SYMS:
    rows=[]; start=0
    while True:
        u=f"https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1d&limit=1000&startTime={start}"
        for a in range(5):
            try:
                with urllib.request.urlopen(u,timeout=60) as r: L=json.load(r); break
            except Exception as e: print("retry",s,e); time.sleep(3+3*a)
        if not L: break
        rows+= [[x[0]//1000,float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in L]
        start=L[-1][0]+1; time.sleep(0.3)
        if len(L)<1000: break
    out[s]=rows; print(s,len(rows),time.strftime("%Y-%m-%d",time.gmtime(rows[0][0])) if rows else None)
json.dump(out,open("bn_daily.json","w"))
