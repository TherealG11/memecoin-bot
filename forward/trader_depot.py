#!/usr/bin/env python3
"""Trader-Depot im Paper-Modus: Handelspläne wie ein Trader, mit Einstieg, Stopp, Nachkäufen
und Gewinnmitnahmen. Kein echtes Geld, keine Wallet, kein Börsenkonto.

Jeder Plan steht VOR dem Handel in forward/trader_plans.json, mit Zeitpunkt, Kurs und Begründung.
Danach wird er Tag für Tag aus den öffentlichen Binance-Tageskerzen nachgespielt. So lässt sich
ehrlich messen, ob Trader-Gefühl und Kontext mehr bringen als die festen Trendregeln oder Halten.
Ein Plan darf später angepasst werden, aber nur durch einen neuen Eintrag mit eigenem Zeitpunkt,
nie rückwirkend.

Einstieg:
  - sofort: mit "kurs" wird zum Zeitpunkt des Festlegens zu diesem Kurs gekauft.
  - bedingt: mit "limit_kauf" liegt eine Kauforder, die zum Limit kauft, sobald das Tagestief es
    erreicht; mit "schluss_ueber" wird zum Schluss des ersten Tages gekauft, der darüber schliesst.
    Die Bedingung gilt erst ab dem ersten vollen Tag nach dem Festlegen und bis "gueltig_bis_utc"
    (ausschliesslich). Greift sie bis dahin nicht, verfällt der Plan ohne Kauf. Am Kauftag gilt nur
    noch der Stopp zum Schlusskurs, Ziele und Nachkäufe erst ab dem Tag danach, weil eine Tageskerze
    nicht zeigt, ob zuerst das Hoch oder das Tief kam.

Ablauf pro Tag, ab dem Tag des Einstiegs:
  1. Ziele: erreicht das Tageshoch eine Zielmarke, wird der angegebene Anteil des Bestands genau
     zur Zielmarke verkauft (liegender Verkaufsauftrag).
  2. Stopp: schliesst der Tag unter der Stoppmarke, wird alles zum Schlusskurs verkauft.
  3. Nach dem ersten Ziel: schliesst der Tag unter dem tiefsten Schluss der letzten N Tage,
     wird der Rest zum Schlusskurs verkauft.
  4. Nachkäufe, solange noch kein Ziel erreicht wurde: bei einem Schluss über der Marke bzw. über
     dem gleitenden Durchschnitt wird die Tranche zum Schlusskurs gekauft. Nach dem ersten
     Nachkauf rückt der Stopp nach, aber nie über den Kaufkurs.
Kosten 0,15 % je Kauf oder Verkauf, wie im Trendtest.

Aufruf: python3 forward/trader_depot.py --state-dir <ordner>
"""
import argparse, csv, datetime as dt, json, os, time, urllib.request

API = "https://data-api.binance.vision/api/v3/klines"
COST = 0.0015
D = 86400
PLANS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trader_plans.json")


def ts(iso):
    return int(dt.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp())


def day(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%d.%m.%Y")


def fetch_daily(symbol, start_s):
    """Abgeschlossene Tageskerzen ab start_s: Liste von (Tagesbeginn, Hoch, Tief, Schluss)."""
    rows, start = [], start_s * 1000
    while True:
        url = f"{API}?symbol={symbol}&interval=1d&limit=1000&startTime={start}"
        for attempt in range(6):
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    page = json.load(r)
                break
            except Exception:
                time.sleep(3 + 3 * attempt)
        else:
            raise RuntimeError(f"Kurse für {symbol} nicht ladbar")
        rows += page
        if len(page) < 1000:
            break
        start = page[-1][0] + 1
    now_ms = time.time() * 1000
    return [(int(x[0]) // 1000, float(x[2]), float(x[3]), float(x[4])) for x in rows if x[6] < now_ms]


def find_entry(e, days, t0):
    """Bedingter Einstieg: (Index, Kurs, Grund) am ersten vollen Tag nach dem Festlegen, an dem die
    Kauforder ausgeführt wird oder der Ausbruch schliesst, vor dem Verfall. Sonst None."""
    t_end = ts(e["gueltig_bis_utc"]) if "gueltig_bis_utc" in e else None
    for i, (start, hi, lo, c) in enumerate(days):
        if start < t0:
            continue                                         # Tag des Festlegens und davor
        if t_end is not None and start >= t_end:
            break
        if "limit_kauf" in e and lo <= e["limit_kauf"]:
            return i, e["limit_kauf"], "Einstieg (Kauforder)"
        if "schluss_ueber" in e and c > e["schluss_ueber"]:
            return i, c, "Einstieg (Ausbruch)"
    return None


def replay(plan, days):
    """Spielt einen Plan auf den Tageskerzen nach. days muss genug Vorlauf für Durchschnitte haben."""
    closes = [d[3] for d in days]
    e = plan["einstieg"]
    t0 = ts(e["zeit_utc"])
    e_usd = e["usd"]
    stop = plan["stopp_schluss_unter"]
    if "kurs" in e:                                          # sofort zum Festlegezeitpunkt
        first = next((i for i, d in enumerate(days) if d[0] + D > t0), len(days))
        e_px, e_day, e_why, bedingt = e["kurs"], day(t0), "Einstieg", False
    else:                                                    # Kauforder oder Ausbruch
        found = find_entry(e, days, t0)
        if found is None:
            full = [d for d in days if d[0] >= t0]           # volle Tage seit dem Festlegen
            t_end = ts(e["gueltig_bis_utc"]) if "gueltig_bis_utc" in e else None
            expired = bool(full) and t_end is not None and full[-1][0] + D >= t_end
            return dict(cash=0.0, qty=0.0, value=0.0, stop=stop, trades=[], last=None,
                        last_day=full[-1][0] if full else None, closed=None, invested=0.0,
                        entry_px=None, waiting=not expired, expired=expired)
        first, e_px, e_why = found
        e_day, bedingt = day(days[first][0]), True
    cash, qty = -e_usd, e_usd * (1 - COST) / e_px           # cash = Saldo dieses Plans
    trades = [(e_day, "kauf", e_px, e_usd, e_why)]
    pending = list(plan.get("nachkauf", []))
    goals = list(plan.get("ziele", []))
    n_trail = plan.get("rest_raus_unter_tief_tage", 10)
    hit, added, closed = 0, 0, None
    for i in range(first, len(days)):
        start, hi, lo, c = days[i]
        kauftag = bedingt and i == first                     # Reihenfolge von Hoch und Tief unbekannt
        while not kauftag and hit < len(goals) and qty > 0 and hi >= goals[hit]["hoch_ueber"]:
            g = goals[hit]
            sq = qty * g["verkauf_anteil"]
            cash += sq * g["hoch_ueber"] * (1 - COST)
            qty -= sq
            hit += 1
            trades.append((day(start), "verkauf", g["hoch_ueber"], sq * g["hoch_ueber"], f"Ziel {hit}"))
        reason = None
        if qty > 0 and c < stop:
            reason = "Stopp"
        elif qty > 0 and hit > 0 and i >= n_trail and c < min(closes[i - n_trail:i]):
            reason = f"Schluss unter {n_trail}-Tage-Tief"
        if reason:
            cash += qty * c * (1 - COST)
            trades.append((day(start), "verkauf", c, qty * c, reason))
            qty, closed = 0.0, day(start)
            break
        if hit == 0 and not kauftag:
            for a in list(pending):
                if "schluss_ueber" in a:
                    ok = c > a["schluss_ueber"]
                else:
                    n = a["schluss_ueber_sma"]
                    ok = i >= n - 1 and c > sum(closes[i - n + 1:i + 1]) / n
                if ok:
                    pending.remove(a)
                    cash -= a["usd"]
                    qty += a["usd"] * (1 - COST) / c
                    added += 1
                    trades.append((day(start), "kauf", c, a["usd"], f"Nachkauf {added}"))
                    if added == 1 and plan.get("stopp_nach_erstem_nachkauf", 0) < c:
                        stop = max(stop, plan.get("stopp_nach_erstem_nachkauf", 0))
    after = days[first:]                                     # abgeschlossene Tage ab dem Einstieg
    last = after[-1][3] if after else e_px                  # vorher: zum Einstiegskurs bewerten
    last_day = after[-1][0] if after else None
    return dict(cash=cash, qty=qty, value=cash + qty * last, stop=stop, trades=trades, last=last, last_day=last_day,
                closed=closed, invested=e_usd + sum(t[3] for t in trades[1:] if t[1] == "kauf"),
                entry_px=e_px, waiting=False, expired=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", required=True)
    ap.add_argument("--plans", default=PLANS)
    a = ap.parse_args()
    cfg = json.load(open(a.plans))
    depot = cfg["depot_usd"]
    os.makedirs(a.state_dir, exist_ok=True)
    pnl_total, pos_total, rows, sections, csv_rows, last_day = 0.0, 0.0, [], [], [], None
    for p in cfg["plaene"]:
        t0 = ts(p["einstieg"]["zeit_utc"])
        days = fetch_daily(p["coin"], t0 - 80 * D)
        r = replay(p, days)
        last_c = r["last"]
        if r["last_day"] is not None:
            last_day = max(last_day or 0, r["last_day"])
        coin = p["coin"].replace("USDT", "")
        pos_val = r["qty"] * last_c if r["qty"] else 0.0
        pnl_total += r["value"]
        pos_total += pos_val
        if r["waiting"]:
            status = "wartet auf Einstieg"
        elif r["expired"]:
            status = "verfallen ohne Kauf"
        else:
            status = f"geschlossen am {r['closed']}" if r["closed"] else "offen"
        stop = ("–" if r["closed"] or r["waiting"] or r["expired"]
                else f"Schluss unter {r['stop']:,.0f} $".replace(",", "."))
        rows.append(f"| {p['id']} | {status} | {pos_val:.2f} $ in {coin} | {r['value']:+.2f} $ | {stop} |")
        lines = [f"## Plan {p['id']} ({coin})", "",
                 f"Festgelegt am {p['einstieg']['zeit_utc'].replace('T', ' ').replace('Z', ' UTC')}, vor dem ersten Kauf.", "",
                 f"Begründung: {p['begruendung']}", "", "Regeln:"]
        lines += [f"- {x}" for x in p["regeln_text"]]
        if r["entry_px"] is None:
            lines += ["", "Noch kein Kauf." if r["waiting"] else "Die Bedingung für den Einstieg kam nicht, kein Kauf."]
        else:
            bh = depot * (1 - COST) * last_c / r["entry_px"]
            lines += ["", f"Zum Vergleich: dieselben {depot:.0f} $ beim Einstieg komplett in {coin} gekauft und gehalten "
                          f"wären jetzt {bh:.2f} $.", "",
                      "| Tag (UTC) | Aktion | Kurs | Betrag | Grund |", "|---|---|---|---|---|"]
            lines += [f"| {t[0]} | {t[1]} | {t[2]:,.0f} $ | {t[3]:.2f} $ | {t[4]} |".replace(",", ".") for t in r["trades"]]
        sections.append("\n".join(lines))
        csv_rows += [[p["id"], coin, t[0], t[1], f"{t[2]:.2f}", f"{t[3]:.2f}", t[4]] for t in r["trades"]]
    with open(os.path.join(a.state_dir, "trader_trades.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["plan", "coin", "tag_utc", "aktion", "kurs_usd", "betrag_usd", "grund"])
        w.writerows(csv_rows)
    stand = (f"Tagesschluss {day(last_day)} (UTC)" if last_day
             else "Einstieg, noch kein abgeschlossener Tag seit dem Kauf (bewertet zum Einstiegskurs)")
    value = depot + pnl_total
    head = ["# Trader-Depot (Paper, kein echtes Geld)", "",
            f"Stand: {stand}. Startgeld {depot:.0f} $, Kosten 0,15 % je Kauf oder Verkauf.", "",
            f"**Wert: {value:.2f} $ ({100 * (value / depot - 1):+.2f} %)**, davon {pos_total:.2f} $ in Coins und "
            f"{value - pos_total:.2f} $ in USDT.", "",
            "Hier handelt Claude wie ein Trader: mit Einschätzung der Lage, Einstieg in Teilen, festem Stopp und "
            "Gewinnmitnahmen. Jeder Plan wird vor dem Handel festgehalten und danach aus den Tageskursen nachgespielt. "
            "Die Trendregeln laufen getrennt und unverändert weiter (TREND_STATUS.md).", "",
            "| Plan | Status | Position | Ergebnis | Stopp |", "|---|---|---|---|---|"] + rows
    text = "\n".join(head + [""] + sections) + "\n"
    with open(os.path.join(a.state_dir, "TRADER_DEPOT.md"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
