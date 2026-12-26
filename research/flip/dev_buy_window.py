"""Dev-Buy-Fenster: Einstieg beim ersten Dev-Nachkauf (<=5 s nach Launch), Exit nach `hold` s oder bei Dev-Sell,
mit simulierter Latenz. Aufruf: python research/flip/dev_buy_window.py data/events_xxx.jsonl"""
import sys, statistics as st
sys.path.insert(0,'.')
from bot.data.feed import load_events
COST=0.085
def run(f):
    tok={}; evs=[]
    for ev in load_events(f):
        if ev.kind=="create":
            if ev.mint not in tok and not ev.meta.get("synthetic"):
                tok[ev.mint]=[ev]
            continue
        if ev.mint in tok and ev.ts-tok[ev.mint][0].ts<=120: tok[ev.mint].append(ev)
    return tok
def sim(tok,mode,hold=None,idle=None,maxentry=5):
    res=[]
    for m,evs in tok.items():
        c=evs[0]; dev=c.trader
        entry=None
        for e in evs[1:]:
            if e.trader==dev and e.kind=="buy" and e.ts-c.ts<=maxentry:
                entry=e; break
        if not entry: continue
        last_buy=entry.ts; exitp=None
        for e in evs[evs.index(entry)+1:]:
            if e.trader==dev and e.kind=="sell": exitp=e.mcap_sol; break
            if e.trader==dev and e.kind=="buy": last_buy=e.ts
            if mode=="hold" and e.ts-entry.ts>=hold: exitp=e.mcap_sol; break
            if mode=="idle" and e.ts-last_buy>=idle: exitp=e.mcap_sol; break
        if exitp is None: exitp=evs[-1].mcap_sol
        res.append(exitp/entry.mcap_sol-1-COST)
    return res

def sim_lat(tok, lat, hold, maxentry=5):
    res = []
    for evs in tok.values():
        c = evs[0]; dev = c.trader
        i = next((k for k, e in enumerate(evs[1:], 1) if e.trader == dev and e.kind == "buy" and e.ts - c.ts <= maxentry), None)
        if i is None:
            continue
        ep = next((x for x in evs[i:] if x.ts >= evs[i].ts + lat), None)
        if not ep:
            continue
        xp = evs[-1].mcap_sol
        for x in evs[evs.index(ep):]:
            if (x.trader == dev and x.kind == "sell") or x.ts >= ep.ts + hold:
                xp = x.mcap_sol; break
        res.append(xp / ep.mcap_sol - 1 - COST)
    return res

if __name__ == "__main__":
    for f in sys.argv[1:]:
        tok = run(f)
        for lat in (0, 0.5, 1, 2):
            r = sim_lat(tok, lat, 3)
            if r:
                print(f"{f} Latenz {lat}s n={len(r)} mean {100*st.mean(r):.1f}% median {100*st.median(r):.1f}% win {100*sum(x>0 for x in r)/len(r):.0f}%")
