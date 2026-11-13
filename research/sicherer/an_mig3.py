import json, statistics as st, random, datetime as dt
exec(open("an_mig.py").read().split('print("\\n-- Was passiert')[0])
print("Überlebende (heute >= 30k$ FDV):")
for co in sorted(coins,key=lambda c:-c["fdv_now"])[:10]:
    g=co["g"]; print(f"  {g['symbol'] or '?':<12} FDV {co['fdv_now']:>12,.0f} $  Kurve {g['curve_secs']:>7.0f} s  Käufer {g['buyers']:>4}  Top5 {g['top5']:.2f}  prior {g['prior']}  devpct {g['devpct']}")
def grp(label, sel):
    cs=[c for c in coins if sel(c)]
    if not cs: return
    r60=[(price_at(c,60) or 0)/c["c"][0][4]-1 for c in cs]
    print(f"  {label:<34} n={len(cs):<4} nach 60 min unter -80 %: {100*sum(1 for x in r60 if x<-0.8)/len(cs):3.0f} %   heute über 30k$: {sum(1 for c in cs if c['fdv_now']>=30000)}")
print("Gruppen:")
grp("Blitz (<60 s Kurve)", lambda c:c["g"]["curve_secs"]<60)
grp("1-5 min Kurve", lambda c:60<=c["g"]["curve_secs"]<300)
grp("5-30 min Kurve", lambda c:300<=c["g"]["curve_secs"]<1800)
grp(">=30 min Kurve", lambda c:c["g"]["curve_secs"]>=1800)
grp("Käufer auf Kurve <30", lambda c:c["g"]["buyers"]<30)
grp("Käufer 30-150", lambda c:30<=c["g"]["buyers"]<150)
grp("Käufer >=150", lambda c:c["g"]["buyers"]>=150)
grp("Top5 >= 80 % des Kaufvolumens", lambda c:c["g"]["top5"]>=0.8)
grp("Top5 < 40 %", lambda c:c["g"]["top5"]<0.4)
