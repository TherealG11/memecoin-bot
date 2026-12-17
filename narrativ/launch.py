"""Launch-Radar: liest NEUE Pump.fun-Coins direkt beim Start (PumpPortal-Websocket), holt die Metadaten (Website, X)
und meldet sofort, sobald die Website die CA nennt (GUT). Rechtzeitig vor jedem DexScreener-Profil.
Coins mit Website+X ohne CA auf der Seite werden nach 10 Min einmal als UNSICHER gemeldet (max. 1 pro 2 Min).
Klare Kopie = gleiches X-Konto wie ein früherer Coin -> nicht gemeldet. Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.launch --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import time

import httpx
import websockets

from narrativ.profile import handle_von
from narrativ.scanner import PP, load_meta, push, push_ca

CHECKS = (20, 60, 180, 600)   # Sekunden nach dem Start: Website auf CA prüfen


def web_ok(url: str) -> bool:
    return bool(url) and not any(x in url for x in ("x.com", "twitter.com", "t.me", "linktr.ee", "pump.fun", "youtu"))


async def site_hat_ca(http, url: str, ca: str) -> bool:
    try:
        return ca in (await http.get(url, timeout=10, follow_redirects=True)).text
    except Exception:
        return False


async def post_check(http, tw: str) -> tuple[bool, str]:
    """X-Post, den der Coin verlinkt: existiert er und hat er Zuspruch? (kostenlos über Syndication, kein API-Geld)"""
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)/status/(\d+)", tw or "")
    if not m:
        return False, ""
    try:
        r = await http.get(f"https://cdn.syndication.twimg.com/tweet-result?id={m.group(2)}&token=a", timeout=10)
        d = r.json()
        likes = int(d.get("favorite_count") or 0)
        user = (d.get("user") or {}).get("screen_name", "")
        if not d.get("text") or user.lower() != m.group(1).lower():
            return False, "verlinkter X-Post nicht lesbar"
        return likes >= 30, f"X-Post von @{user}: {likes} Likes"
    except Exception:
        return False, "verlinkter X-Post nicht prüfbar"


async def beobachte(http, st: dict, coin: dict, meta: dict):
    ca, web, tw = coin["mint"], meta["website"], meta["twitter"]
    t0 = time.time()
    for s in CHECKS:
        await asyncio.sleep(max(0, t0 + s - time.time()))
        if await site_hat_ca(http, web, ca):
            await push(http, f"GUT: {coin.get('symbol')} (Start vor {s} s)",
                       f"{ca}\nWebsite: {web}\nX: {tw or '-'}\nCA steht auf der Website, {coin.get('name')}", ca)
            await push_ca(http, ca)
            return
    if tw and time.time() - st["letzte_unsicher"] > 120:
        st["letzte_unsicher"] = time.time()
        await push(http, f"UNSICHER: {coin.get('symbol')} (Start vor 10 Min)",
                   f"{ca}\nWebsite: {web}\nX: {tw}\nUNSICHER: Website und X, aber CA nicht auf der Website", ca)
        await push_ca(http, ca)


async def main_async(a):
    st = {"x": {}, "letzte_unsicher": 0.0}
    end = time.time() + a.dauer * 60 if a.dauer else None
    n = 0
    async with httpx.AsyncClient() as http:
        while not end or time.time() < end:
            try:
                async with websockets.connect(PP, ping_interval=20, max_size=2**22) as ws:
                    await ws.send(json.dumps({"method": "subscribeNewToken"}))
                    async for raw in ws:
                        if end and time.time() > end:
                            return
                        m = json.loads(raw)
                        if not m.get("mint") or not m.get("uri"):
                            continue
                        n += 1
                        if n % 200 == 0:
                            print(f"[launch] {n} Launches gelesen", flush=True)
                        asyncio.create_task(verarbeite(http, st, m))
            except (OSError, websockets.WebSocketException) as e:
                print(f"[launch] Verbindung weg ({e}), neu in 5 s", flush=True)
                await asyncio.sleep(5)


async def verarbeite(http, st, m):
    try:
        meta = await load_meta(http, m["uri"])
        if not meta:
            return
        if re.search(r"status/\d+", meta["twitter"]):   # Coin verlinkt einen X-Post: sofort prüfen
            ok, txt = await post_check(http, meta["twitter"])
            if ok:
                await push(http, f"GUT: {m.get('symbol')} (X-Post vor Launch)",
                           f"{meta['twitter']}\n{m['mint']}\n{txt}", m["mint"])
                await push_ca(http, m["mint"])
                return
        if not web_ok(meta["website"]):
            return
        h = handle_von(meta["twitter"])
        if h:
            if h in st["x"] and st["x"][h] != m["mint"]:
                print(f"[launch] Kopie {m['mint']} (@{h})", flush=True)
                return
            st["x"][h] = m["mint"]
        await beobachte(http, st, m, meta)
    except Exception as e:
        print(f"[launch] Fehler {type(e).__name__} {e}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
