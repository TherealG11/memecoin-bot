from carry import *
import datetime
L=[]
for s in pairs:
    sn=spotname(s)
    for d,p in perp[s].items():
        if d<1735689600000 or d not in spot[sn]: continue
        sp=spot[sn][d]
        if abs(p[1]/sp[0]-1)<0.02:
            b=(sp[1]/sp[0]-1)-(p[4]/p[1]-1)
            if b<-0.15: L.append((round(b,2),s,str(datetime.datetime.utcfromtimestamp(d/1000).date()),p[1],p[4],sp[0],sp[1],round(sum(fund[s].get(d-j*D,0) for j in range(1,8))/7*100,3)))
L.sort(); [print(x) for x in L[:25]]
