import json,time,urllib.request,sys,concurrent.futures as cf
SY="BTC ETH SOL BNB XRP DOGE ADA AVAX LINK LTC DOT TRX BCH".split()
def get(s):
    s=s+"USDT"; rows=[]; start=1577836800000
    while True:
        u=f"https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1h&limit=1000&startTime={start}"
        for a in range(6):
            try:
                with urllib.request.urlopen(u,timeout=60) as r: L=json.load(r); break
            except Exception as e: time.sleep(2+3*a)
        else: L=[]
        if not L: break
        rows+=[[x[0]//1000,float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in L]
        start=L[-1][0]+1
        if len(L)<1000: break
    return s,rows
out={}
with cf.ThreadPoolExecutor(6) as ex:
    for s,r in ex.map(get,SY): out[s]=r; print(s,len(r),flush=True)
json.dump(out,open("h1.json","w"))
