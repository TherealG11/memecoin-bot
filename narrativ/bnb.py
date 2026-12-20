"""BNB-Chain-Radar (four.meme und PancakeSwap), nur beobachten und melden, kauft/verkauft nie.
Quelle: GeckoTerminal (bsc): new_pools, trending_pools, pools/multi (Käufer/Verkäufer je Pool), tokens/info (Website, X, Holder).
 1) four.meme-Kurve: Coin mit Website oder X, >=20 verschiedene Käufer in 15 Min, höchstens 45 % Verkäufer, MC >= 12K $, Holder >= 80.
 2) Nach Migration / älter: Trending 1 h, Website oder X, >=150 Holder, Volumen 1 h >= 50K $ (jung) bzw. >= 100K $ und >= 3x Stundenschnitt (älter als 24 h).
Titel «[BNB KURVE] ...» bzw. «[BNB] ...», immer UNSICHER. Doppelmeldungen unterdrückt push() über den ntfy-Verlauf.
  NTFY_TOPIC=... python -m narrativ.bnb --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import calendar
import time

import httpx

from narrativ.scanner import push

GT = "https://api.geckoterminal.com/api/v2/networks/bsc"
BEOBACHTEN_S = 60 * 60
MIN_KAEUFER, MAX_VERK_ANTEIL, MIN_MC_KURVE, MIN_HOLDER_KURVE = 20, 0.45, 12_000, 80
MIN_HOLDER, MIN_VOL_JUNG, MIN_VOL_ALT = 150, 50_000, 100_000


def kurve_signal(at: dict) -> str | None:
    """at = GeckoTerminal-Pool-Attribute eines four.meme-Pools. Gibt Begründung oder None."""
    t = ((at.get("transactions") or {}).get("m15")) or {}
    k, v = int(t.get("buyers") or 0), int(t.get("sellers") or 0)
    mc = float(at.get("fdv_usd") or 0)
    if k < MIN_KAEUFER or v > k * MAX_VERK_ANTEIL or mc < MIN_MC_KURVE:
        return None
    return f"{k} verschiedene Käufer und {v} Verkäufer in 15 Min, MC {mc/1000:,.1f}K $"


def alter_h(at: dict) -> float:
    t = calendar.timegm(time.strptime(at["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
    return (time.time() - t) / 3600


async def _get(http, url):
    r = await http.get(url, timeout=20)
    if r.status_code == 429:
        await asyncio.sleep(8)
        return None
    return r.json() if r.status_code == 200 else None


async def info(http, ca: str):
    j = await _get(http, f"{GT}/tokens/{ca}/info")
    a = ((j or {}).get("data") or {}).get("attributes") or {}
    h = a.get("holders") or {}
    web = next((w for w in (a.get("websites") or []) if w), "")
    tw = a.get("twitter_handle") or ""
    if tw.lower() in ("search", "home", "i"):
        tw = ""
    return {"web": web, "x": f"https://x.com/{tw}" if tw else "", "holders": int(h.get("count") or 0),
            "top10": float((h.get("distribution_percentage") or {}).get("top_10") or 100)}, a.get("name") or "?"


async def melde(http, ca: str, name: str, at: dict, tag: str, grund: str):
    i, _ = await info(http, ca)
    if not (i["web"] or i["x"]):
        print(f"[bnb] kein Website/X, nicht gemeldet: {name} {ca}", flush=True)
        return
    if i["holders"] < (MIN_HOLDER_KURVE if "KURVE" in tag else MIN_HOLDER) or i["top10"] >= 60:
        print(f"[bnb] Holder zu schwach, nicht gemeldet: {name} {ca} {i}", flush=True)
        return
    art = "Projekt" if i["web"] else "Meme"
    pc = at.get("price_change_percentage") or {}
    await push(http, f"{tag} {art}: {name}",
               f"{ca}\nBNB Chain, MC {float(at.get('fdv_usd') or 0)/1000:,.1f}K $, Volumen 1 h {float((at.get('volume_usd') or {}).get('h1') or 0)/1000:,.0f}K $, 1h {pc.get('h1', '?')} %\n"
               f"{grund}\nX: {i['x'] or '-'}\nWebsite: {i['web'] or '-'}\nHolder: {i['holders']:,}, Top 10 {i['top10']:.0f} %\n"
               f"UNSICHER: Echtheit und Cluster nicht geprüft (kein Cluster-Check auf BNB)", ca)


async def main_async(a):
    watch: dict[str, float] = {}      # four.meme-Pooladresse -> zuerst gesehen
    gemeldet: dict[str, float] = {}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while not end or time.time() < end:
            now = time.time()
            try:
                pools = []
                for page in (1, 2):
                    j = await _get(http, f"{GT}/new_pools?page={page}")
                    pools += (j or {}).get("data", [])
                for p in pools:
                    if p["relationships"]["dex"]["data"]["id"] == "four-meme":
                        watch.setdefault(p["attributes"]["address"], now)
                for k in [k for k, t in watch.items() if now - t > BEOBACHTEN_S]:
                    del watch[k]
                addrs = list(watch)
                for i in range(0, len(addrs), 30):
                    j = await _get(http, f"{GT}/pools/multi/{','.join(addrs[i:i + 30])}")
                    for p in (j or {}).get("data", []):
                        at = p["attributes"]
                        ca = p["relationships"]["base_token"]["data"]["id"].replace("bsc_", "")
                        g = kurve_signal(at)
                        if g and now - gemeldet.get(ca, 0) > 6 * 3600:
                            gemeldet[ca] = now
                            asyncio.create_task(melde(http, ca, (at["name"] or "?").split(" / ")[0], at, "[BNB KURVE]", g))
                j = await _get(http, f"{GT}/trending_pools?duration=1h")
                for p in (j or {}).get("data", []):
                    at = p["attributes"]
                    ca = p["relationships"]["base_token"]["data"]["id"].replace("bsc_", "")
                    vol, fdv, ah = float((at.get("volume_usd") or {}).get("h1") or 0), float(at.get("fdv_usd") or 0), alter_h(at)
                    if now - gemeldet.get(ca, 0) < 6 * 3600 or not (30_000 <= fdv <= 20_000_000):
                        continue
                    v24 = float((at.get("volume_usd") or {}).get("h24") or 0)
                    schnitt = max(v24 - vol, 0) / 23
                    if ah < 24 and vol >= MIN_VOL_JUNG:
                        grund = f"junger Coin ({ah:.0f} h), Volumen 1 h {vol/1000:,.0f}K $"
                    elif ah >= 24 and vol >= MIN_VOL_ALT and (not schnitt or vol >= 3 * schnitt):
                        grund = f"älterer Coin ({ah:.0f} h), Volumen-Sprung auf {vol/1000:,.0f}K $/h"
                    else:
                        continue
                    gemeldet[ca] = now
                    asyncio.create_task(melde(http, ca, (at["name"] or "?").split(" / ")[0], at, "[BNB]", grund))
            except Exception as e:
                print(f"[bnb] Fehler {type(e).__name__} {e}", flush=True)
            await asyncio.sleep(50)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
