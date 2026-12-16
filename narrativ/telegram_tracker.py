"""Telegram-Kanal-Tracker (nur Papier, kauft/verkauft nie).

Liest öffentliche Kanäle über die Web-Vorschau t.me/s/<kanal> (kein Login, kein API-Schlüssel),
erfasst jeden genannten Coin (Pump.fun-CA) beim ersten Auftauchen als «Call» und misst danach den Kurs
nach 5 Min / 30 Min / 4 h / 24 h (GeckoTerminal). Daraus entsteht pro Kanal eine Trefferquote.
Jeder neue Call löst in der Testwoche eine ntfy-Mitteilung aus, klar als «TEST, Kanal unbewährt» markiert (NTFY_TOPIC setzen).

  python -m narrativ.telegram_tracker --kanal kanalname1 --kanal kanalname2
  python -m narrativ.telegram_tracker --bericht
Jeder Call -> ntfy «TEST, Kanal unbewährt». Kanäle auch in narrativ/kanaele.json: {"kanaele": ["name1", "name2"]}
"""
from __future__ import annotations

import argparse
import asyncio
import html
import json
import os
import re
import statistics
import time

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "tg_state.json")
CFG = os.path.join(HERE, "kanaele.json")
HORIZONTE = {"5m": 300, "30m": 1800, "4h": 14400, "24h": 86400}
CA_RE = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
MSG_RE = re.compile(r'data-post="([^"]+)".*?<div class="tgme_widget_message_text[^>]*>(.*?)</div>.*?datetime="([^"]+)"', re.S)
MIN_CALLS, MIN_QUOTE_2X, MAX_RUG_QUOTE, MIN_TAGE = 20, 0.15, 0.40, 7
GT = "https://api.geckoterminal.com/api/v2/networks/solana/tokens/"


def parse_calls(page: str) -> list[tuple[str, float, str]]:
    """(Coin-CA, Zeitpunkt, Beitrag-ID) aus der Vorschau-Seite. Nur CAs mit Endung 'pump' (Pump.fun)."""
    out = []
    for post, body, dt in MSG_RE.findall(page):
        text = html.unescape(re.sub(r"<[^>]+>", " ", body))
        try:
            ts = time.mktime(time.strptime(dt[:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            continue
        for ca in set(CA_RE.findall(text)):
            if ca.endswith("pump"):
                out.append((ca, ts, post))
    return out


async def price(http, ca: str):
    try:
        r = await http.get(GT + ca, timeout=10)
        a = r.json()["data"]["attributes"]
        return float(a["price_usd"]), float(a.get("total_reserve_in_usd") or 0)
    except Exception:
        return None


async def info(http, ca: str) -> dict:
    """Marktwert und Pool-Alter von GeckoTerminal (Halter-Daten gibt es dort nicht)."""
    try:
        d = (await http.get(GT + ca + "/pools?page=1", timeout=10)).json()["data"][0]["attributes"]
        created = time.mktime(time.strptime(d["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
        return {"mcap": float(d.get("fdv_usd") or d.get("market_cap_usd") or 0), "alter_min": (time.time() - created) / 60}
    except Exception:
        return {}


def schnellcheck(i: dict) -> tuple[str, list[str], list[str]]:
    """Nur was ohne Halter-Daten geht. Urteil nie JA. Rot = NEIN."""
    rot, fehlt = [], ["Dev/Top10/Snipers/Insiders/Bundler", "NoMint/Burnt", "X-Account", "bubblemaps/zachxbt"]
    if not i:
        return "UNKLAR", rot, fehlt + ["Marktwert und Alter (keine Daten)"]
    if i["alter_min"] > 30:
        rot.append(f"älter als 30 Min ({i['alter_min']:.0f} Min), nur ok bei echtem Projekt")
    if i["mcap"] < 10_000:
        rot.append(f"Marktwert {i['mcap']:,.0f} $ unter 10K $")
    return ("NEIN" if rot else "UNKLAR"), rot, fehlt


def load() -> dict:
    return json.load(open(STATE)) if os.path.exists(STATE) else {"calls": {}, "start": time.time()}


def save(st: dict):
    json.dump(st, open(STATE, "w"))


def kanal_statistik(st: dict, now: float) -> dict:
    """Pro Kanal: Anzahl Calls, Anteil 2x (Peak nach 5m/30m/4h über 2x Callpreis), Rug-Quote (Kurs 24h < 10 % oder Liquidität weg)."""
    per: dict[str, list] = {}
    for key, c in st["calls"].items():
        per.setdefault(c["kanal"], []).append(c)
    res = {}
    for k, cs in per.items():
        done = [c for c in cs if "24h" in c["m"]]
        if not done:
            res[k] = {"calls": len(cs), "bewertet": 0}
            continue
        mult = lambda c: max((v["p"] / c["p0"] for v in c["m"].values() if v.get("p") and c["p0"]), default=0)
        rug = lambda c: c["m"]["24h"].get("p") is None or c["m"]["24h"]["p"] < 0.1 * c["p0"] or c["m"]["24h"].get("liq", 1) < 1000
        res[k] = {"calls": len(cs), "bewertet": len(done),
                  "quote_2x": sum(mult(c) >= 2 for c in done) / len(done),
                  "rug_quote": sum(rug(c) for c in done) / len(done),
                  "median_peak": statistics.median(mult(c) for c in done)}
    return res


def bewaehrt(s: dict, tage: float) -> bool:
    return (tage >= MIN_TAGE and s.get("bewertet", 0) >= MIN_CALLS
            and s["quote_2x"] >= MIN_QUOTE_2X and s["rug_quote"] <= MAX_RUG_QUOTE)


def bericht(st: dict) -> str:
    now = time.time()
    tage = (now - st["start"]) / 86400
    lines = [f"Beobachtet seit {tage:.1f} Tagen, {len(st['calls'])} Calls."]
    for k, s in sorted(kanal_statistik(st, now).items()):
        if not s.get("bewertet"):
            lines.append(f"{k}: {s['calls']} Calls, noch nichts bewertet")
            continue
        lines.append(f"{k}: {s['bewertet']}/{s['calls']} bewertet, 2x {s['quote_2x']:.0%}, Rug {s['rug_quote']:.0%}, "
                     f"Median-Peak {s['median_peak']:.2f}x -> {'BEWÄHRT' if bewaehrt(s, tage) else 'noch nicht bewährt'}")
    return "\n".join(lines)


async def runde(http, st: dict, kanaele: list[str]):
    now = time.time()
    for k in kanaele:
        try:
            page = (await http.get(f"https://t.me/s/{k}", timeout=15)).text
        except httpx.HTTPError as e:
            print(f"[tg] {k}: {e}")
            continue
        for ca, ts, post in parse_calls(page):
            if ca in st["calls"] or now - ts > 600:      # nur frische Calls, Preis muss zum Call passen
                continue
            p = await price(http, ca)
            if p:
                st["calls"][ca] = {"kanal": k, "post": post, "ts": ts, "p0": p[0], "m": {}}
                print(f"[tg] Call {k}: {ca} @ {p[0]:.3e}")
                u, rot, fehlt = schnellcheck(await info(http, ca))
                from narrativ.scanner import push
                await push(http, f"TEST, Kanal unbewährt: Call von {k}",
                           f"CA: {ca}\nSchnellcheck: {u}\nRote Signale: {', '.join(rot) or 'keine'}\n"
                           f"Fehlende Daten: {', '.join(fehlt)}\nKein Kaufsignal. Erst Sicherheitscheck in Axiom/GMGN.")
    for ca, c in st["calls"].items():
        for h, sek in HORIZONTE.items():
            if h not in c["m"] and now - c["ts"] >= sek:
                p = await price(http, ca)
                c["m"][h] = {"p": p[0] if p else None, "liq": p[1] if p else 0}
    save(st)


async def main_async(a):
    kanaele = a.kanal or (json.load(open(CFG))["kanaele"] if os.path.exists(CFG) else [])
    if not kanaele:
        raise SystemExit("Keine Kanäle: --kanal name oder narrativ/kanaele.json")
    st = load()
    async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0"}, follow_redirects=True) as http:
        end = time.time() + a.dauer * 60 if a.dauer else None
        while True:
            await runde(http, st, kanaele)
            if end and time.time() > end:
                break
            await asyncio.sleep(min(a.intervall, max(1, end - time.time())) if end else a.intervall)
    print(bericht(st))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kanal", action="append", default=[])
    ap.add_argument("--intervall", type=int, default=60)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--state", help="Pfad der Zustandsdatei (Standard: narrativ/tg_state.json)")
    ap.add_argument("--bericht", action="store_true")
    a = ap.parse_args()
    if a.state:
        global STATE
        STATE = a.state
    if a.bericht:
        print(bericht(load()))
    else:
        try:
            asyncio.run(main_async(a))
        except KeyboardInterrupt:
            print(bericht(load()))


if __name__ == "__main__":
    main()
