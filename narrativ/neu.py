"""Neu-Radar für Coins anderer Plattformen (CA endet nicht auf «pump»): GeckoTerminal new_pools alle ~45 s.
Gleiche Regeln wie der Launch-Radar: Meme = verlinkter X-Post mit >=500 Likes (oder Clip eines grossen Streamers);
Fremd-Coin = frischer Post (<=6 h) + Themen-Link, nur UNSICHER. Danach MC >= 5K, Holder nicht rot, Cluster-Warnung im Text.
Kopien (gleiches X-Konto wie ein früherer Coin) fallen weg. Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.neu --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import time

import httpx

from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.profile import handle_von, post_likes
from narrativ.scanner import push
from narrativ.xcheck import MIN_LIKES_MEME, post_alter_h, streamer_clip

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
DS = "https://api.dexscreener.com"


async def pruefe_coin(http, st, ca: str, name: str):
    await asyncio.sleep(120)   # GeckoTerminal braucht etwas, bis die Token-Infos da sind
    try:
        r = await http.get(f"{GT}/tokens/{ca}/info", timeout=15)
        if r.status_code != 200:
            return
        a = r.json()["data"]["attributes"]
    except Exception:
        return
    tw, web = a.get("twitter_handle") or "", (a.get("websites") or [""])[0]
    tw_url = f"https://x.com/{tw}" if tw and not tw.startswith("http") else tw
    pl = await post_likes(http, tw_url)
    if not pl:
        return
    clip = streamer_clip(web)
    fremd = bool(web and post_alter_h(tw_url) <= 6)
    if not (pl[0] >= MIN_LIKES_MEME or clip or fremd):
        return
    h = handle_von(tw_url)
    if h and st["x"].setdefault(h, ca) != ca:
        print(f"[neu] Kopie {ca} (@{h})", flush=True)
        return
    await asyncio.sleep(60)
    try:
        prs = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
        mc = max((x.get("marketCap") or x.get("fdv") or 0) for x in prs) if prs else 0
    except Exception:
        mc = 0
    h_rot, h_info = await holder_pruefen(http, ca)
    if mc < 5000 or h_rot:
        print(f"[neu] verworfen {ca} MC {mc:.0f} Holder: {h_rot or h_info}", flush=True)
        return
    cl = await cluster_pruefen(http, ca)
    unsicher = "" if pl[0] >= MIN_LIKES_MEME or clip else "\nUNSICHER: Thema-Coin, Urheber des Coins unbelegt"
    if unsicher:   # Amen: keine UNSICHER-Flut, nur klare Fälle (>=500 Likes oder Streamer-Clip)
        print(f"[neu] unsicher, nicht gemeldet: {ca}", flush=True)
        return
    await push(http, f"[ANDERE PLATTFORM] Meme: {name}",
               f"{tw_url}\n{ca}\nX-Post von @{pl[1]} mit {pl[0]} Likes{' (Streamer-Clip: ' + clip + ')' if clip else ''}\n"
               f"MC {mc/1000:,.1f}K $. Holder: {h_info}\nLink: {web or '-'}{unsicher}{chr(10) + cl if cl else ''}", ca)


async def main_async(a):
    st = {"ca": set(), "x": {}}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while not end or time.time() < end:
            for page in (1, 2):
                try:
                    r = await http.get(f"{GT}/new_pools?page={page}", timeout=20)
                    if r.status_code != 200:
                        continue
                    for p in r.json().get("data", []):
                        ca = (p["relationships"]["base_token"]["data"]["id"] or "").replace("solana_", "")
                        if not ca or ca.endswith("pump") or ca in st["ca"]:
                            continue
                        st["ca"].add(ca)
                        asyncio.create_task(pruefe_coin(http, st, ca, (p["attributes"]["name"] or "?").split(" / ")[0]))
                except Exception as e:
                    print(f"[neu] Fehler {type(e).__name__} {e}", flush=True)
                await asyncio.sleep(3)
            await asyncio.sleep(40)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
