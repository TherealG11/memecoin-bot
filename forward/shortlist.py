"""Tägliche Shortlist: gute Coin-Kandidaten aus den Alarm-Checks (gelockerte Regeln). Aufruf: python3 shortlist.py [seit 'YYYY-MM-DD HH:MM:SS']"""
import json,sys,os
D=os.path.join(os.path.dirname(__file__),'smart_copy_state')
since=sys.argv[1] if len(sys.argv)>1 else '0'
rows=[]
for f in ('alarm_abgelehnt.jsonl','alerts.jsonl'):
    for l in open(os.path.join(D,f)):
        try:d=json.loads(l)
        except Exception: continue
        if d['zeit']>=since: rows.append(d)
def ok(d):
    kt=max(d.get('kaeufer_total',1),1)
    return (d['bundle_wallets']<=1 and d['dev_haelt_pct']<=5 and d['top10_pct']<=40
            and d['verkaeufer']/kt<=0.35 and d['kauf_sol_60s']>=1.5*d['verkauf_sol_60s'] and d['alter_s']>=10)
seen=set();out=[]
for d in sorted(rows,key=lambda d:d['zeit']):
    if ok(d) and d['mint'] not in seen:
        seen.add(d['mint']);out.append(d)
for d in out:
    print(f"{d['name'].strip()} ({d['symbol']}) {d['zeit']} UTC MC ~{d['mc_dollar']}$ Alter {d['alter_s']}s Käufer {d['kaeufer_total']} Verk {d['verkaeufer']} Bundle {d['bundle_wallets']} Top10 {d['top10_pct']}% Dev {d['dev_haelt_pct']}% https://gmgn.ai/sol/token/{d['mint']}")
