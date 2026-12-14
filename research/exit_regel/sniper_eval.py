"""Paper-Sniper mit Amens Ausstiegsregeln, nachgespielt auf den Mitschnitten von rec_long.py.
Kein echtes Geld, keine Transaktionen.

Gerechnet wird wie in research/erste_sekunde/first_eval.py direkt auf der Bonding-Curve mit den echten
Reserven aus den Trade-Events, also mit eigener Preiswirkung, 1,25 % Gebühr pro Seite und einem festen
Tip pro Transaktion. Ein Verkauf landet frühestens im Block nach dem Moment, in dem wir das Signal
sehen (0,2 s Reaktionszeit). Die Reihenfolge im Block ist unbekannt, deshalb zwei Grenzen:
"gut" = wir sind die Ersten im Block, "schlecht" = wir sind die Letzten.

Einstiege (wann wir kaufen):
  alle_b1      jeder Launch, Kauf im Block nach dem Launch
  dev_kauf     nur Launches, bei denen der Dev im Launch selbst mindestens 1 SOL kauft
  keine_serie  nur Devs, die im Mitschnitt vorher noch keinen Coin gestartet haben
  sauber       keine Serie, Dev hält unter 5 % und Bundles im Launch-Block unter 20 % des Angebots
               (Schwellen aus der Recherche: Mobula-Doku zu Snipern und Bundlern, G-BOT-Scoring)
  nachfrage_N  wir warten N Sekunden und kaufen nur, wenn bis dahin mindestens 5 fremde Wallets
               gekauft haben und der Kurs höchstens verdoppelt ist
  sauber_nachfrage_10  beides zusammen
  aktiv_dip_N  "guter Coin, der schwingt": in den ersten 10 Minuten mindestens N fremde Käufer und
               mindestens doppelter Startwert, Kauf beim ersten Rücksetzer von 20 % unter das Hoch

Ausstiege:
  einfach      +30 % Gewinn oder -20 % Verlust oder nach 10 Minuten alles verkaufen
  amen_TP_W    Amens Regeln: bei -20 % drinbleiben, solange der Kurs schwingt; fällt er unter -25 %
               und kommt 60 Sekunden lang nicht über -20 % zurück, raus; kommt er auf -2 % an den
               Einstieg zurück, raus. Bei +TP %: sind weniger als W fremde Käufer im Coin, alles
               verkaufen (kleiner Gewinn), sonst 90 % verkaufen und 10 % bis zum Ende des Fensters
               (30 Minuten nach dem Launch) liegen lassen.
  amen_..._2min  zusätzlich Amens "wenig Leute, dann raus": hat der Coin 2 Minuten nach dem Launch
               weniger als W fremde Käufer, alles verkaufen.
  einfach+dev  wie einfach, aber sofort raus, sobald der Dev verkauft (Hinweis aus der Recherche).

Aufruf: python3 sniper_eval.py <ordner> [<ordner> ...] [--einstiege=alle_b1,aktiv_dip_30]
"""
import bisect
import json
import os
import random
import statistics as st
import sys

FEE = 0.0125
V0SOL, V0TOK = 30_000_000_000, 1_073_000_000_000_000
K0 = V0SOL * V0TOK
END_MCAP = 405.0                       # Kurve fast voll (Migration bei rund 410 SOL Marktwert)


def load(dirs, window):
    launches, slots, skipped = [], [], {"kein_trade": 0}
    for d in dirs:
        S = [json.loads(l) for l in open(os.path.join(d, "slots.jsonl")) if l.strip()]
        slots += S
        end = max(t for _, t in S)
        for line in open(os.path.join(d, "launches.jsonl")):
            L = json.loads(line)
            if L["crecv"] > end - window:
                continue                                   # Fenster nicht vollständig
            if not L["tr"]:
                skipped["kein_trade"] += 1                 # Kurvenart unbekannt
                continue
            L["tr"].sort(key=lambda x: (x[0], x[2]))
            launches.append(L)
    slots.sort(key=lambda x: x[1])
    launches.sort(key=lambda L: L["crecv"])
    return launches, slots, skipped


class Clock:
    """Welcher Slot war zur Zeit t schon bei uns angekommen?"""

    def __init__(self, slots):
        self.t = [t for _, t in slots]
        self.s, m = [], 0
        for s, _ in slots:
            m = max(m, s)
            self.s.append(m)

    def seen(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.s[i] if i >= 0 else None


def state(tr, slot, first):
    """Reserven direkt vor (first) bzw. nach allen Trades im Slot."""
    vs, vt = V0SOL, V0TOK
    for x in tr:
        if x[0] < slot or (x[0] == slot and not first):
            vs, vt = x[7], x[8]
        else:
            break
    return vs, vt


def mcap(vs, vt):
    return vs / vt * 1e6


def buy(vs, vt, sol):
    b = sol * (1 - FEE) * 1e9
    return vt - vs * vt / (vs + b)


def sell(vs, vt, tok):
    return (vs - vs * vt / (vt + tok)) / 1e9 * (1 - FEE)


def entry_slot(L, clk, rule, creators_seen):
    cs, cr, tr = L["cslot"], L["creator"], L["tr"]
    if rule in ("keine_serie", "sauber", "sauber_nachfrage_10") and creators_seen.get(cr, 0) > 0:
        return None
    if rule == "dev_kauf":
        dev = sum(x[5] for x in tr if x[0] == cs and x[3] == 1 and x[4] == cr)
        if dev < 1.0:
            return None
    if rule.startswith("sauber"):
        # Filter aus der Recherche (Mobula, G-BOT): Dev hält unter 5 % des Angebots, fremde Käufer im
        # Launch-Block (Bundles) zusammen unter 20 %. Angebot: 1 Mrd. Token.
        dev_tok = sum(x[6] for x in tr if x[0] == cs and x[3] == 1 and x[4] == cr)
        bundle_tok = sum(x[6] for x in tr if x[0] == cs and x[3] == 1 and x[4] != cr)
        if dev_tok >= 0.05e9 or bundle_tok >= 0.20e9:
            return None
    if rule.startswith("aktiv_dip_"):
        # "Guter Coin, der schwingt": in den ersten 10 Minuten mindestens N fremde Käufer und
        # mindestens doppelter Startwert, dann Kauf beim ersten Rücksetzer von 20 % unter das bisherige Hoch.
        n_min = int(rule.split("_")[-1])
        buyers, peak = set(), 0.0
        for x in tr:
            if x[1] > L["crecv"] + 600:
                return None
            if x[3] == 1 and x[4] != cr:
                buyers.add(x[4])
            p = x[7] / x[8]
            peak = max(peak, p)
            if len(buyers) >= n_min and mcap(x[7], x[8]) >= 2 * 27.96 and p <= 0.8 * peak:
                seen = clk.seen(x[1] + 0.05)
                return max(seen or x[0], x[0]) + 1
        return None
    if "nachfrage_" in rule:
        w = float(rule.split("_")[-1])
        t_dec = L["crecv"] + w
        buyers = {x[4] for x in tr if x[1] <= t_dec and x[3] == 1 and x[4] != cr}
        last = [x for x in tr if x[1] <= t_dec]
        if len(buyers) < 5 or not last or mcap(last[-1][7], last[-1][8]) > 2 * 27.96:
            return None
        seen = clk.seen(t_dec + 0.05)
        return max(seen or cs, cs) + 1
    seen = clk.seen(L["crecv"] + 0.05)
    return max(seen or cs, cs) + 1


def simulate(L, clk, es, exit_rule, stake, tip, good, window, vorsichtig=False):
    """vorsichtig=True: Ist die Kurve beim Landen unseres Verkaufs schon voll (Migration), kann auf der
    Kurve nicht mehr verkauft werden. Dann rechnen wir mit dem letzten Preis vor dem Block, in dem sie
    voll wurde. Ohne diese Option wird zum Endpreis der Kurve verkauft, das ist eher zu optimistisch."""
    tr, cs, cr = L["tr"], L["cslot"], L["creator"]
    vs, vt = state(tr, es, good)
    if mcap(vs, vt) >= END_MCAP:
        return None
    tok = buy(vs, vt, stake)
    ref = vs / vt                                  # Marktpreis beim Einstieg
    t_end = L["crecv"] + window
    out, n_tx, notes = 0.0, 1, []
    held = tok
    buyers = {x[4] for x in tr if x[0] <= es and x[3] == 1 and x[4] != cr}

    def sell_at(t, slot_hint, frac, why):
        nonlocal held, out, n_tx
        seen = clk.seen(t + 0.2)
        ls = max(seen or slot_hint, slot_hint) + 1
        v2s, v2t = state(tr, ls, good)
        if vorsichtig and mcap(v2s, v2t) >= END_MCAP:
            full = next(x[0] for x in tr if mcap(x[7], x[8]) >= END_MCAP)
            v2s, v2t = state(tr, full, True)
        q = held * frac
        out += sell(v2s, v2t, q)
        held -= q
        n_tx += 1
        notes.append(why)

    later = [x for x in tr if x[0] > es and x[1] <= t_end]
    if exit_rule[0] == "einfach":
        tp, sl, max_s = exit_rule[1:4]
        dev_exit = len(exit_rule) > 4 and exit_rule[4]
        t_max = min(t_end, L["crecv"] + max_s)
        for x in later:
            if x[1] > t_max:
                break
            p = x[7] / x[8]
            if dev_exit and x[3] == 0 and x[4] == cr:
                sell_at(x[1], x[0], 1.0, "dev_verkauft")
                break
            if p >= ref * (1 + tp) or p <= ref * (1 - sl) or mcap(x[7], x[8]) >= END_MCAP:
                sell_at(x[1], x[0], 1.0, "tp" if p >= ref * (1 + tp) else "sl")
                break
        if held > 0:
            sell_at(t_max, clk.seen(t_max) or es, 1.0, "zeit")
    else:
        tp, few = exit_rule[1], exit_rule[2]
        check_s = exit_rule[3] if len(exit_rule) > 3 else None
        t_check = L["crecv"] + check_s if check_s else None   # "wenig Leute, dann raus": Prüfung nach check_s
        watch, timer, done, partial, checked = False, None, False, False, False

        def due(t):
            """Zeitgesteuerte Ausstiege, die vor dem Zeitpunkt t fällig waren (frühester zuerst)."""
            ev = []
            if timer is not None and not partial and t - timer >= 60:
                ev.append((timer + 60, "weiter_gefallen"))
            if t_check is not None and not checked and not partial and t >= t_check:
                ev.append((t_check, "pruefung"))
            return sorted(ev)

        for x in later:
            t, p = x[1], x[7] / x[8]
            for te, kind in due(t):
                if kind == "pruefung":
                    checked = True
                    if len(buyers) >= few:
                        continue
                    kind = "wenig_leute_raus"
                sell_at(te, clk.seen(te) or x[0], 1.0, kind)
                done = True
                break
            if done:
                break
            if x[3] == 1 and x[4] != cr:
                buyers.add(x[4])
            if mcap(x[7], x[8]) >= END_MCAP:
                sell_at(t, x[0], 1.0, "kurve_voll")
                done = True
                break
            if not partial and p >= ref * (1 + tp):
                if len(buyers) < few:
                    sell_at(t, x[0], 1.0, "wenig_leute")
                    done = True
                    break
                sell_at(t, x[0], 0.9, "teilgewinn")
                partial = True
                continue
            if partial:
                continue                              # 10 % Rest bleibt bis zum Ende liegen
            if not watch and p <= ref * 0.8:
                watch = True
            if watch:
                if p >= ref * 0.98:
                    sell_at(t, x[0], 1.0, "zurueck_beim_einstieg")
                    done = True
                    break
                if p <= ref * 0.75 and timer is None:
                    timer = t
                elif p > ref * 0.8:
                    timer = None                      # schwingt wieder hoch
        if not done and held > 0:
            for te, kind in due(t_end):
                if kind == "pruefung":
                    checked = True
                    if len(buyers) >= few:
                        continue
                    kind = "wenig_leute_raus"
                sell_at(te, clk.seen(te) or es, 1.0, kind)
                done = True
                break
            if not done:
                sell_at(t_end, clk.seen(t_end) or es, 1.0, "rest_ende" if partial else "fensterende")
    pnl = out - stake - n_tx * tip
    return dict(ret=pnl / stake, pnl=pnl, why=notes[0] if notes else "?", t=L["crecv"])


def summarize(rows):
    if not rows:
        return None
    r = [x["ret"] for x in rows]
    random.seed(7)
    bs = sorted(st.mean(random.choices(r, k=len(r))) for _ in range(400))
    return dict(n=len(r), mean=st.mean(r), med=st.median(r), win=sum(v > 0 for v in r) / len(r),
                total=sum(x["pnl"] for x in rows), lo=bs[10], hi=bs[389])


def return_study(launches, clk, window):
    """Amens Annahme: kommt ein Coin nach -20 % meist zum Einstieg zurück? Einstieg im Block nach dem Launch."""
    hit, back = 0, {60: 0, 300: 0, 1800: 0}
    deeper_first = 0
    for L in launches:
        es = entry_slot(L, clk, "alle_b1", {})
        vs, vt = state(L["tr"], es, True)
        ref = vs / vt
        t_hit = None
        for x in L["tr"]:
            if x[0] <= es or x[1] > L["crecv"] + window:
                continue
            p = x[7] / x[8]
            if t_hit is None:
                if p <= ref * 0.8:
                    t_hit, low = x[1], p
                continue
            low = min(low, p)
            if p >= ref * 0.98:
                for k in back:
                    if x[1] - t_hit <= k:
                        back[k] += 1
                break
        if t_hit is not None:
            hit += 1
            if low <= ref * 0.5:
                deeper_first += 1
    return hit, back, deeper_first


def main(dirs, window=1800.0, only=None):
    launches, slots, skipped = load(dirs, window)
    clk = Clock(slots)
    print(f"Launches mit vollem 30-Minuten-Fenster auf der normalen SOL-Kurve: {len(launches)} "
          f"(ohne jeden Trade, Kurvenart unbekannt: {skipped['kein_trade']})")
    hit, back, deeper = return_study(launches, clk, window)
    n = len(launches)
    print(f"\nAmens Annahme, Einstieg im Block nach dem Launch: {hit} von {n} Coins fallen irgendwann 20 % unter den Einstieg.")
    for k, v in back.items():
        print(f"  davon wieder beim Einstieg (-2 %) innerhalb {k // 60 if k >= 60 else k} {'Min.' if k >= 60 else 's'}: {v} ({100 * v / max(hit, 1):.0f} %)")
    print(f"  davon fallen vorher oder stattdessen auf -50 % oder tiefer: {deeper} ({100 * deeper / max(hit, 1):.0f} %)")

    creators_seen, order = {}, []
    for L in launches:
        order.append(dict(creators_seen))
        creators_seen[L["creator"]] = creators_seen.get(L["creator"], 0) + 1
    entries = ["alle_b1", "dev_kauf", "keine_serie", "sauber", "nachfrage_3", "nachfrage_10", "sauber_nachfrage_10",
               "aktiv_dip_30", "aktiv_dip_60"]
    if only:
        entries = [e for e in entries if e in only]
    exits = [("einfach", 0.3, 0.2, 600, False), ("einfach", 0.3, 0.2, 600, True)] + \
        [("amen", tp, few, chk) for tp in (0.2, 0.5) for few in (10, 25) for chk in (None, 120)]
    half = launches[len(launches) // 2]["crecv"] if launches else 0
    for stake, tip in ((0.1, 0.001), (0.5, 0.005)):
        print(f"\nEinsatz {stake} SOL, Tip {tip} SOL pro Transaktion, Gebühr 1,25 % pro Seite")
        print(f"{'Einstieg':13s} {'Ausstieg':16s} {'Trades':>6s} {'gut: Schnitt':>12s} {'Median':>7s} {'Gew.':>5s} | "
              f"{'schlecht':>9s} {'Band':>15s} {'1. Hälfte':>10s} {'2. Hälfte':>10s} {'Summe SOL':>10s}")
        for en in entries:
            for ex in exits:
                res = {}
                for good in (True, False):
                    rows = []
                    for L, cseen in zip(launches, order):
                        es = entry_slot(L, clk, en, cseen)
                        if es is None:
                            continue
                        r = simulate(L, clk, es, ex, stake, tip, good, window)
                        if r:
                            rows.append(r)
                    res[good] = rows
                g, b = summarize(res[True]), summarize(res[False])
                if not g:
                    continue
                h1 = summarize([r for r in res[False] if r["t"] < half])
                h2 = summarize([r for r in res[False] if r["t"] >= half])
                if ex[0] == "einfach":
                    ex_s = "einfach+dev" if ex[4] else "einfach"
                else:
                    ex_s = f"amen +{int(ex[1] * 100)}% <{ex[2]}" + (" 2min" if ex[3] else "")
                print(f"{en:13s} {ex_s:16s} {g['n']:6d} {100 * g['mean']:+11.1f}% {100 * g['med']:+6.1f}% {100 * g['win']:4.0f}% | "
                      f"{100 * b['mean']:+8.1f}% {100 * b['lo']:+6.1f}..{100 * b['hi']:+5.1f}% "
                      f"{(100 * h1['mean'] if h1 else 0):+9.1f}% {(100 * h2['mean'] if h2 else 0):+9.1f}% {b['total']:+10.2f}")
                if stake == 0.1 and ex[0] == "amen" and ex[1] == 0.2 and ex[2] == 10 and en in ("alle_b1", "dev_kauf"):
                    why = {}
                    for r in res[False]:
                        why[r["why"]] = why.get(r["why"], 0) + 1
                    print(f"{'':31s}Ausstiegsgründe: {why}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--einstiege=")]
    sel = [a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--einstiege=")]
    main(args, only=sel[0] if sel else None)
