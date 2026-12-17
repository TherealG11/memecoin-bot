"""Sprung-Alarm: neue Coins mit plötzlichem Marktwert-Sprung (Standard: >=50K $ MC in <15 Min), auch ohne Links.
Quellen: GeckoTerminal new_pools + trending_pools (alle 30 s). Danach kurze Ursprungsprüfung (X-Post: Likes/Alter, YouTube: Titel/Kanal,
TikTok/Instagram: Link) über DexScreener-Infos. Nur klare Kopien (gleiches X-Konto wie früherer Coin) fallen weg. Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.sprung --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import calendar
import re
import time

import httpx

from narrativ.holdercheck import pruefe as holder_pruefen
from narrativ.profile import handle_von, post_likes
from narrativ.scanner import push, push_ca

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
DS = "https://api.dexscreener.com"


def alter_min(created: str, now: float) -> float:
    try:
        return (now - calendar.timegm(time.strptime(created[:19], "%Y-%m-%dT%H:%M:%S"))) / 60
    except (ValueError, TypeError):
        return 1e9


def ist_sprung(attrs: dict, now: float, min_mc: float, max_alter: float) -> bool:
    vol = float((attrs.get("volume_usd") or {}).get("h1") or 0)
    # Volumen-Mindestwert: filtert Pools, deren Marktwert nur ein Startwert ohne Handel ist
    return float(attrs.get("fdv_usd") or 0) >= min_mc and alter_min(attrs.get("pool_created_at", ""), now) <= max_alter and vol >= 15000


def holder_signal(count: int, alter: float, min_holder: int = 250, min_pro_min: float = 15.0) -> bool:
    """Schnelles Holder-Wachstum (George: 1.150 Holder in 15 Min = 77/Min) zählt als Signal, auch bei unsicherem Ursprung."""
    return count >= min_holder and count / max(alter, 1.0) >= min_pro_min


async def holder_von(http, ca: str):
    try:
        d = (await http.get(f"{GT}/tokens/{ca}/info", timeout=15)).json()["data"]["attributes"]
        return int((d.get("holders") or {}).get("count") or 0)
    except Exception:
        return 0


async def ursprung(http, ca: str):
    """(Text, X-Handle) zum Ursprung des Coins: X-Post, YouTube, TikTok/Instagram oder Hinweis, dass keiner gefunden wurde."""
    try:
        pairs = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
        info = max(pairs, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)).get("info") or {}
    except Exception:
        return "Ursprung: nicht prüfbar (keine DexScreener-Daten)", ""
    links = [s["url"] for s in info.get("socials", [])] + [w["url"] for w in info.get("websites", [])]
    zeilen, handle = [], ""
    for u in links:
        if (pl := await post_likes(http, u)):
            zeilen.append(f"X-Post von @{pl[1]}: {pl[0]} Likes ({u.split('?')[0]})")
            handle = pl[1].lower()
        elif re.search(r"(x|twitter)\.com/[A-Za-z0-9_]+/?$", u.split("?")[0]):
            handle = handle_von(u)
            zeilen.append(f"X-Konto: {u}")
        elif re.search(r"youtu", u):
            try:
                o = (await http.get("https://www.youtube.com/oembed", params={"url": u, "format": "json"}, timeout=10)).json()
                zeilen.append(f"YouTube «{o.get('title')}» von {o.get('author_name')}")
            except Exception:
                zeilen.append(f"YouTube-Link {u}")
        elif re.search(r"tiktok|instagram", u):
            zeilen.append(f"Link: {u.split('?')[0]}")
        else:
            zeilen.append(f"Website: {u}")
    return ("Ursprung: " + "; ".join(zeilen)) if zeilen else "Ursprung: kein Link, nichts belegt", handle


async def runde(http, st: dict, a):
    now = time.time()
    st["hq"] = 0
    for pfad in ("/new_pools?page=1", "/new_pools?page=2", "/new_pools?page=3", "/trending_pools?page=1", "/trending_pools?page=2"):
        r = await http.get(GT + pfad, timeout=20)
        if r.status_code != 200:
            await asyncio.sleep(20)
            continue
        for p in r.json().get("data", []):
            at = p["attributes"]
            ca = (p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id") or "").replace("solana_", "")
            if not ca or ca in st["ca"]:
                continue
            alter = alter_min(at.get("pool_created_at", ""), now)
            vol1 = float((at.get("volume_usd") or {}).get("h1") or 0)
            holder = 0
            # Holder-Wachstum: nur für Pools mit echtem Handel, höchstens 6 Abfragen pro Runde (GeckoTerminal-Limit)
            if ca not in st["h"] and alter <= 30 and float(at.get("fdv_usd") or 0) >= 20000 and vol1 >= 5000 and st["hq"] < 6:
                st["h"].add(ca)
                st["hq"] += 1
                holder = await holder_von(http, ca)
                await asyncio.sleep(2.5)
            h_sig = holder_signal(holder, alter)
            if not (h_sig or ist_sprung(at, now, a.min_mc, a.max_alter)):
                continue
            st["ca"][ca] = now
            text, h = await ursprung(http, ca)
            if not h and not h_sig:   # reines Handels-Signal ohne X-Ursprung: kein Alarm (nur Rauschen)
                print(f"[sprung] ohne Ursprung, nicht gemeldet: {ca}", flush=True)
                continue
            if h and st["x"].setdefault(h, ca) != ca:
                print(f"[sprung] Kopie {ca} (@{h})", flush=True)
                continue
            h_rot, h_info = await holder_pruefen(http, ca)
            if h_rot:   # gebündelte/vernetzte Top-Wallets: kein Call
                print(f"[sprung] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
                continue
            vol = (at.get("volume_usd") or {}).get("h1") or 0
            pc = at.get("price_change_percentage") or {}
            name = (at.get("name") or "?").split(" / ")[0]
            extra = f"\nHolder: {holder:,} nach {alter:.0f} Min ({holder/max(alter,1):.0f} pro Min)" if holder else ""
            await push(http, f"{'Holder-Wachstum' if h_sig else 'Sprung'}: {name}",
                       f"{ca}{extra}\nMC {float(at['fdv_usd'])/1000:,.0f}K $ in {alter_min(at['pool_created_at'], now):.0f} Min, Volumen 1 h {float(vol)/1000:,.0f}K $, "
                       f"5m {pc.get('m5', '?')} %, 1h {pc.get('h1', '?')} %\n{text}\nHolder: {h_info}\nUNSICHER: Ursprung nicht belegt, nur Handels-Signal", ca)
            await push_ca(http, ca)
        await asyncio.sleep(3)


async def main_async(a):
    st = {"ca": {}, "x": {}, "h": set(), "hq": 0}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while True:
            try:
                await runde(http, st, a)
            except Exception as e:
                print(f"[sprung] Fehler {type(e).__name__} {e}", flush=True)
            if not end or time.time() > end:
                return
            await asyncio.sleep(a.intervall)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--intervall", type=float, default=30)
    ap.add_argument("--min-mc", type=float, default=50000)
    ap.add_argument("--max-alter", type=float, default=15, help="Minuten seit Pool-Start")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
