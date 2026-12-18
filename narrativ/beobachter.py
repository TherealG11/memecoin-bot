"""Beobachter: überwacht Coins aus watchlist.json und schickt ntfy-Erinnerungen, jede Meldung nur einmal pro Schwelle:
 - neuer Post des X-Kontos (mit Link + CA)
 - Marktwert unter «mc_unter» oder über «mc_ueber» (Marken, die der Nutzer selbst gesetzt hat)
Kauft/verkauft nie. Neue Coins: einfach einen Eintrag in narrativ/watchlist.json ergänzen.
  NTFY_TOPIC=... X_BEARER_TOKEN=... python -m narrativ.beobachter --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import time

import httpx

from narrativ.scanner import push
from narrativ.xcheck import API, COST_POST, COST_USER, can_spend, record

HERE = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(HERE, "watchlist.json")
DS = "https://api.dexscreener.com"


def schwellen(mc: float, c: dict, gemeldet: set) -> list[tuple[str, str]]:
    """Gibt neue (Schlüssel, Text) zurück; Schlüssel wird vermerkt, damit jede Schwelle nur einmal kommt."""
    out = []
    if c.get("mc_unter") and mc < c["mc_unter"] and "unter" not in gemeldet:
        out.append(("unter", f"Marktwert {mc/1000:,.1f}K $ ist unter deiner Marke {c['mc_unter']/1000:,.0f}K $"))
    if c.get("mc_ueber") and mc > c["mc_ueber"] and "ueber" not in gemeldet:
        out.append(("ueber", f"Marktwert {mc/1000:,.1f}K $ ist über deiner Marke {c['mc_ueber']/1000:,.0f}K $"))
    return out


async def mc_von(http, ca: str):
    try:
        pairs = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
        b = max(pairs, key=lambda x: (x.get("liquidity") or {}).get("usd", 0))
        return float(b.get("marketCap") or b.get("fdv") or 0)
    except Exception:
        return None


async def neue_posts(http, c: dict, st: dict) -> list[dict]:
    tok = os.environ.get("X_BEARER_TOKEN")
    if not tok or not c.get("x"):
        return []
    head = {"Authorization": f"Bearer {tok}"}
    if not can_spend(COST_POST * 5):
        return []
    # Die Such-Schnittstelle (wie xsuche) statt Nutzer-Zeitleiste: sie liefert nachweislich Ergebnisse mit diesem Token
    params = {"query": f"from:{c['x']} -is:retweet -is:reply", "max_results": 10, "tweet.fields": "created_at"}
    if st.get("since_id"):
        params["since_id"] = st["since_id"]
    r = await http.get(f"{API}/tweets/search/recent", params=params, headers=head, timeout=20)
    if r.status_code != 200:
        print(f"[beobachter] X-Abfrage @{c['x']} HTTP {r.status_code}: {r.text[:100]}", flush=True)
        return []
    tw = r.json().get("data", [])
    record(COST_POST * len(tw))
    erst = "since_id" not in st
    if tw:
        st["since_id"] = max(t["id"] for t in tw)
    elif erst:
        st["since_id"] = "1"
    print(f"[beobachter] @{c['x']}: {len(tw)} neue Posts" + (" (Stand gemerkt)" if erst else ""), flush=True)
    return [] if erst else tw   # beim ersten Mal nur Stand merken


async def runde(http, coins: list[dict], st: dict, x_runde: bool):
    for c in coins:
        s = st.setdefault(c["ca"], {"gemeldet": set()})
        mc = await mc_von(http, c["ca"])
        if mc:
            for key, text in schwellen(mc, c, s["gemeldet"]):
                s["gemeldet"].add(key)
                await push(http, f"{c['name']}: {text.split(' ist ')[0]} {'unter' if key == 'unter' else 'über'} Marke",
                           f"{c['ca']}\n{text}", c["ca"])
        if x_runde:
            for t in await neue_posts(http, c, s):
                await push(http, f"{c['name']}: neuer Post von @{c['x']}",
                           f"https://x.com/{c['x']}/status/{t['id']}\n{c['ca']}\n{t['text'][:100]}", c["ca"])


async def main_async(a):
    st: dict = {}
    end = time.time() + a.dauer * 60 if a.dauer else None
    n = 0
    async with httpx.AsyncClient() as http:
        while True:
            coins = json.load(open(LISTE))["coins"]
            try:
                await runde(http, coins, st, n % max(1, int(a.x_alle / a.intervall)) == 0)
            except Exception as e:
                print(f"[beobachter] Fehler {type(e).__name__} {e}", flush=True)
            n += 1
            if not end or time.time() > end:
                return
            await asyncio.sleep(a.intervall)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--intervall", type=float, default=30, help="Sekunden zwischen Preis-Prüfungen")
    ap.add_argument("--x-alle", type=float, default=300, help="Sekunden zwischen Prüfungen auf neue X-Posts")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
