import json, pickle, sys, collections
src = sys.argv[1]
toks = {}          # mint -> dict(create=..., tr=[(ts,mcap,side,sol,trader,tok)])
creator_count = collections.Counter()
last = {}
n = 0
for line in open(src):
    try: e = json.loads(line)
    except Exception: continue
    n += 1
    m = e["mint"]; k = e["kind"]
    if k == "create":
        if m in toks and toks[m]["creator"]: continue
        d = toks.setdefault(m, {"tr": []})
        d["creator"] = e["trader"]; d["created"] = e["ts"]
        d["dev_tok"] = e.get("token_amount") or 0
        d["name"] = e.get("name", ""); d["symbol"] = e.get("symbol", "")
        d["synthetic"] = not e["trader"]
        if e["trader"]:
            d["prior"] = creator_count[e["trader"]]; creator_count[e["trader"]] += 1
        continue
    if m not in toks: continue
    key = (m, e["trader"], e["sol_amount"], e["token_amount"], k)
    if key in last and e["ts"] - last[key] < 3: continue
    last[key] = e["ts"]
    toks[m]["tr"].append((e["ts"], e["mcap_sol"], k, e["sol_amount"], e["trader"], e["token_amount"]))
print(n, "events", len(toks), "tokens", file=sys.stderr)
pickle.dump({"toks": toks, "cc": dict(creator_count)}, open("toks.pkl", "wb"))
