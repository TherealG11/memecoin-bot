import urllib.request,concurrent.futures as cf,os
L=[l.split() for l in open('urls.txt')]
def g(a):
    u,p=a
    if os.path.exists(p): return 1
    for i in range(3):
        try:
            d=urllib.request.urlopen(u,timeout=30).read(); open(p,'wb').write(d); return 1
        except urllib.error.HTTPError as e:
            if e.code==404: return 0
        except Exception: pass
    return -1
with cf.ThreadPoolExecutor(64) as ex: r=list(ex.map(g,L))
print(r.count(1),r.count(0),r.count(-1))
