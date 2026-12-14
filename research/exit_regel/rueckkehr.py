import importlib.util, sys
spec = importlib.util.spec_from_file_location("se", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "sniper_eval.py"))
se = importlib.util.module_from_spec(spec); spec.loader.exec_module(se)
launches, slots, _ = se.load(sys.argv[1:], 1800.0)
clk = se.Clock(slots)
for rule in ("alle_b1", "aktiv_dip_30", "aktiv_dip_60"):
    n = hit = back = deeper = 0
    for L in launches:
        es = se.entry_slot(L, clk, rule, {})
        if es is None:
            continue
        vs, vt = se.state(L["tr"], es, True)
        ref = vs / vt
        n += 1
        t_hit, low, ret = None, None, False
        for x in L["tr"]:
            if x[0] <= es or x[1] > L["crecv"] + 1800:
                continue
            p = x[7] / x[8]
            if t_hit is None:
                if p <= ref * 0.8:
                    t_hit, low = x[1], p
                continue
            low = min(low, p)
            if p >= ref * 0.98:
                ret = True
                break
        if t_hit is not None:
            hit += 1
            back += ret
            deeper += (low <= ref * 0.5)
    print(f"{rule:13s} Einstiege {n:4d}, davon -20 % erreicht {hit:4d} ({100*hit/max(n,1):.0f} %), "
          f"danach zurück zum Einstieg {back} ({100*back/max(hit,1):.0f} %), auf -50 % oder tiefer {deeper} ({100*deeper/max(hit,1):.0f} %)")
