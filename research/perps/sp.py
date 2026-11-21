import urllib.request,json,concurrent.futures as cf
S=open('spot_syms.txt').read().split()
start=1672531200000
def g(s):
    out=[];t=start
    while True:
        u=f"https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1d&startTime={t}&limit=1000"
        try: d=json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e: return s,0
        out+=d
        if len(d)<1000: break
        t=d[-1][0]+1
    json.dump([[k[0],float(k[1]),float(k[4]),float(k[7])] for k in out],open(f'spot/{s}.json','w'))
    return s,len(out)
with cf.ThreadPoolExecutor(16) as ex: r=list(ex.map(g,S))
print(sum(1 for s,n in r if n), len(r))
