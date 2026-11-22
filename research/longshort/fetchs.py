import json,time,urllib.request,concurrent.futures as cf
SY="PEOPLE MEME TURBO NEIRO 1000SATS ORDI BOME PNUT ACT TRUMP DOGS NOT WLD JASMY GALA CHZ SAND MANA APE LUNC CKB ROSE HOOK MAGIC SUI SEI TIA JUP ENA PENGU 1MBABYDOGE MUBARAK BROCCOLI714 TST CHILLGUY ARKM PYTH STRK ZRO W".split()
def get(s):
    s=s+"USDT"; rows=[]; start=1672531200000
    while True:
        u=f"https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1h&limit=1000&startTime={start}"
        L=None
        for a in range(5):
            try:
                with urllib.request.urlopen(u,timeout=60) as r: L=json.load(r); break
            except urllib.error.HTTPError as e:
                if e.code==400: L=[]; break
                time.sleep(3)
            except Exception: time.sleep(3)
        if not L: break
        rows+=[[x[0]//1000,float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7])] for x in L]
        start=L[-1][0]+1
        if len(L)<1000: break
    return s,rows
out={}
with cf.ThreadPoolExecutor(6) as ex:
    for s,r in ex.map(get,SY):
        if len(r)>2000: out[s]=r
print(len(out),sorted(out))
json.dump(out,open("h1s.json","w"))
