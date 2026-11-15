import collections, bisect
W=300
def features(trades, t, mcap_now, created=None, dev_tokens=None):
    """trades: Liste (ts, kind, trader, sol, tokens, mcap) aufsteigend, nur vor t."""
    w=[x for x in trades if t-W<=x[0]<t]
    if not w: return None
    def mc_at(sec):
        c=[x for x in w if x[0]<=t-sec]
        return c[-1][5] if c else w[0][5]
    buys=[x for x in w if x[1]=="buy"]; sells=[x for x in w if x[1]=="sell"]
    bv=sum(x[3] for x in buys); sv=sum(x[3] for x in sells)
    per=collections.Counter()
    for x in buys: per[x[2]]+=x[3]
    top=sorted(per.values(), reverse=True)
    w60=[x for x in w if x[0]>=t-60]
    f=dict(
        mcap=mcap_now,
        chg60=mcap_now/mc_at(60)-1, chg300=mcap_now/w[0][5]-1,
        trades60=len(w60), buyers300=len(per), traders300=len({x[2] for x in w}),
        buyvol300=bv, sellratio300=sv/bv if bv else 9,
        top5share=sum(top[:5])/bv if bv else 1, maxbuy=top[0]/bv if bv else 1,
        avgbuy=bv/len(buys) if buys else 0,
        span=t-w[0][0],
    )
    if created is not None: f["age"]=t-created
    if dev_tokens is not None: f["devpct"]=dev_tokens/1e7
    return f
