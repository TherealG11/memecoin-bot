"""Wie viel ändern Scam-Filter am Paper-Sniper? Alle Merkmale sind beim Kauf (Block nach dem Launch)
schon bekannt, es wird nur in die Vergangenheit geschaut.

Scam-Merkmale:
  serien_name  derselbe Name oder dasselbe Kürzel wurde im Mitschnitt schon vorher gestartet
  serien_dev   derselbe Dev hat im Mitschnitt schon vorher einen Coin gestartet
  dev_gross    der Dev kauft im Launch 5 % des Angebots oder mehr
  bundle       fremde Käufer im Launch-Block halten zusammen 20 % oder mehr
  kein_pump    die Mint-Adresse endet nicht auf "pump" (mit eigenem Skript statt über pump.fun erstellt)
  offiziell    "official"/"offical" im Namen (gibt sich als offizielles Projekt aus)

Aufruf: python3 scam_filter.py <ordner_lauf1> <ordner_lauf2>
"""
import importlib.util
import os
import statistics as st
import sys

_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sniper_eval.py")
_spec = importlib.util.spec_from_file_location("sniper_eval", _p)
se = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(se)

EXITS = {"amen": ("amen", 0.2, 10, 120), "einfach+dev": ("einfach", 0.3, 0.2, 600, True)}


def markers(L, seen_names, seen_devs):
    cs, cr, tr = L["cslot"], L["creator"], L["tr"]
    name = (L.get("name") or "").strip().lower()
    sym = (L.get("symbol") or "").strip().lower()
    dev_tok = sum(x[6] for x in tr if x[0] == cs and x[3] == 1 and x[4] == cr)
    bundle_tok = sum(x[6] for x in tr if x[0] == cs and x[3] == 1 and x[4] != cr)
    return {
        "serien_name": bool((name and name in seen_names) or (sym and sym in seen_names)),
        "serien_dev": cr in seen_devs,
        "dev_gross": dev_tok >= 0.05e9,
        "bundle": bundle_tok >= 0.20e9,
        "kein_pump": not L["mint"].endswith("pump"),
        "offiziell": "official" in name or "offical" in name,
    }


def run(d):
    launches, slots, _ = se.load([d], 1800.0)
    clk = se.Clock(slots)
    seen_names, seen_devs, rows = set(), set(), []
    for L in launches:
        m = markers(L, seen_names, seen_devs)
        seen_names.update(v for v in ((L.get("name") or "").strip().lower(), (L.get("symbol") or "").strip().lower()) if v)
        seen_devs.add(L["creator"])
        es = se.entry_slot(L, clk, "alle_b1", {})
        r = {"m": m}
        for k, ex in EXITS.items():
            for vor in (False, True):
                for good in (True, False):
                    x = se.simulate(L, clk, es, ex, 0.1, 0.001, good, 1800.0, vorsichtig=vor)
                    r[(k, vor, good)] = x["ret"] if x else None
        if all(v is not None for kk, v in r.items() if kk != "m"):
            rows.append(r)
    return rows


def show(label, rows):
    if not rows:
        print(f"  {label:34s} keine Coins")
        return
    parts = []
    for k in EXITS:
        g = st.mean(r[(k, True, True)] for r in rows)
        b = st.mean(r[(k, True, False)] for r in rows)
        o = st.mean(r[(k, False, False)] for r in rows)
        parts.append(f"{k}: {100 * g:+5.1f} bis {100 * b:+5.1f} % (optimistisch {100 * o:+5.1f} %)")
    print(f"  {label:34s} {len(rows):4d} Coins | " + " | ".join(parts))


def main(d1, d2):
    for lauf, d in (("Lauf 1", d1), ("Lauf 2", d2)):
        rows = run(d)
        print(f"\n{lauf}: {len(rows)} Coins. Ergebnis pro Trade, 0,1 SOL Einsatz, vorsichtige Rechnung bei voller Kurve")
        keys = list(rows[0]["m"].keys())
        for k in keys:
            n = sum(r["m"][k] for r in rows)
            print(f"  Merkmal {k:12s}: {n:4d} Coins ({100 * n / len(rows):.0f} %)")
        show("alle Coins", rows)
        for k in keys:
            show(f"nur Coins MIT {k}", [r for r in rows if r["m"][k]])
        show("mindestens ein Scam-Merkmal", [r for r in rows if any(r["m"].values())])
        show("kein einziges Scam-Merkmal", [r for r in rows if not any(r["m"].values())])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
