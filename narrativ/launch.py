"""Launch-Radar: liest NEUE Pump.fun-Coins direkt beim Start (PumpPortal-Websocket), holt die Metadaten (Website, X)
und meldet sofort, sobald die Website die CA nennt (GUT). Rechtzeitig vor jedem DexScreener-Profil.
Mindestbasis: Projekt = echte Website + X-Konto >=1000 Follower (>=30 Tage); Meme = X-Post des Urhebers mit >=500 Likes. Sonst keine Meldung.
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

from narrativ.dipwatch import DipWatch
from narrativ.kurve import tag_von
from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.race import Rennen, melde
from narrativ.profile import echte_website, handle_von, post_likes
from narrativ.xcheck import MIN_LIKES_MEME, konto, konto_gecacht, projekt_ok, streamer_clip, post_alter_h
from narrativ.scanner import PP, load_meta, push, push_ca

DIP = DipWatch()
RACE = Rennen()
CHECKS = (20, 60, 180, 600)   # Sekunden nach dem Start: Website auf CA prüfen


def web_ok(url: str) -> bool:
    return bool(url) and not any(x in url for x in ("x.com", "twitter.com", "t.me", "linktr.ee", "pump.fun", "youtu"))


async def site_hat_ca(http, url: str, ca: str) -> bool:
    try:
        return ca in (await http.get(url, timeout=10, follow_redirects=True)).text
    except Exception:
        return False


async def beobachte(http, st: dict, coin: dict, meta: dict):
    ca, web, tw = coin["mint"], meta["website"], meta["twitter"]
    t0 = time.time()
    for s in CHECKS:
        await asyncio.sleep(max(0, t0 + s - time.time()))
        if await site_hat_ca(http, web, ca):
            ohne_x = not handle_von(tw)
            if (await holder_pruefen(http, ca))[0]:
                print(f"[launch] Holder rot, nicht gemeldet: {ca}", flush=True)
                return
            x_hinweis = ""
            h = handle_von(tw)
            if h and "/status/" not in tw:   # X-Konto erst NACH dem Holder-Check prüfen (spart X-API-Guthaben für Scam-Coins)
                ko = await konto(http, h)
                if not projekt_ok(ko):
                    if ko is None and not konto_gecacht(h):
                        x_hinweis = f"\nX NICHT GEPRÜFT (kein API-Guthaben/Limit): Follower und Alter von @{h} von Hand prüfen"
                    else:
                        print(f"[launch] X-Konto @{h} zu schwach, nicht gemeldet: {ca}", flush=True)
                        return
            await push(http, f"{'UNSICHER' if ohne_x else 'GUT'}: {coin.get('symbol')} (Start vor {s} s)",
                       f"{ca}\nWebsite: {web}\nX: {tw or '-'}\nProjekt, CA steht auf der Website, {coin.get('name')}"
                       + ("\nUNSICHER: kein X-Konto, Ursprung nur die Website" if ohne_x else "") + x_hinweis, ca)
            await push_ca(http, ca)
            DIP.add(ca, coin.get("symbol") or "?", handle_von(tw))
            return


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
                        rn = RACE.sehe(m.get("name") or m.get("symbol"))
                        if rn:   # >=5 Coins mit gleichem Namen in 15 Min = heisses Thema (Amen): Kopie-Welle, Führenden melden
                            asyncio.create_task(melde(http, rn, m.get("name") or rn))
                        if n % 200 == 0:
                            print(f"[launch] {n} Launches gelesen", flush=True)
                        asyncio.create_task(verarbeite(http, st, m))
                if n % 100 == 0:
                    asyncio.create_task(DIP.tick(http))
            except (OSError, websockets.WebSocketException) as e:
                print(f"[launch] Verbindung weg ({e}), neu in 5 s", flush=True)
                await asyncio.sleep(5)


async def verarbeite(http, st, m):
    try:
        meta = await load_meta(http, m["uri"])
        if not meta:
            return
        h = handle_von(meta["twitter"])
        pl = await post_likes(http, meta["twitter"])
        st_name = streamer_clip(meta["website"])
        fremd = bool(pl and meta["website"] and post_alter_h(meta["twitter"]) <= 6)   # Thema-Coin eines Fremden: frischer Post + Themen-Link, nur UNSICHER
        if pl and (pl[0] >= MIN_LIKES_MEME or st_name or fremd):   # (oder Clip eines grossen Streamers) Meme: viraler Post des Urhebers (>=500 Likes)
            # Qualitätsbremse (Amen: Müll in der Nacht): 5 Min warten, dann muss der Coin echten Handel haben (MC >= 8K)
            # und die Holder müssen prüfbar und sauber sein; sonst nur Log.
            # Mehrfach prüfen (60 s, dann alle 60 s bis 15 Min): ein einziger Check nach 60 s verpasst Coins, die erst später Handel/Holder-Daten
            # haben (CHEPE: Post 15:53, Migration 16:03). Meldung, sobald MC >= 3K und Holder prüfbar und nicht rot; roter Holder = Abbruch.
            ok = False
            for _ in range(15):
                await asyncio.sleep(60)
                ktag, auf_kurve, mc_jetzt = await tag_von(http, m["mint"])
                h_rot, h_info = await holder_pruefen(http, m["mint"])
                if h_rot:
                    print(f"[launch] Meme verworfen {m['mint']} Holder rot: {h_rot}", flush=True)
                    return
                if mc_jetzt >= 3000 and "nicht prüfbar" not in h_info:
                    ok = True
                    break
            if not ok:
                print(f"[launch] Meme nie gemeldet {m['mint']} MC {mc_jetzt:.0f} Holder: {h_info}", flush=True)
                return
            cl = await cluster_pruefen(http, m["mint"])
            await push(http, f"{ktag} Meme: {m.get('symbol')} (X-Post vor Launch)",
                       f"{meta['twitter']}\n{m['mint']}\nX-Post von @{pl[1]} mit {pl[0]} Likes{' (Streamer-Clip: ' + st_name + ')' if st_name else ''}{chr(10) + 'UNSICHER: Thema-Coin, Urheber des Coins unbelegt (Post von ' + pl[1] + ', Link ' + meta['website'][:60] + ')' if (fremd and pl[0] < MIN_LIKES_MEME and not st_name) else ''}\nMC {mc_jetzt/1000:,.1f}K $ Holder: {h_info}{chr(10) + cl if cl else ''}", m["mint"])
            await push_ca(http, m["mint"])
            DIP.add(m["mint"], m.get("symbol") or "?", pl[1])
            return
        if not echte_website(meta["website"]):
            return
        if h:
            if h in st["x"] and st["x"][h] != m["mint"]:
                print(f"[launch] Kopie {m['mint']} (@{h})", flush=True)
                return
            st["x"][h] = m["mint"]
        else:   # kein X-Konto: Quelle ist egal, aber nur melden wenn die eigene Website die CA nennt (beobachte), dann UNSICHER
            dom = re.sub(r"^https?://(www\.)?", "", meta["website"]).split("/")[0].lower()
            if dom in st["x"] and st["x"][dom] != m["mint"]:
                return
            st["x"][dom] = m["mint"]
        await beobachte(http, st, m, meta)
    except Exception as e:
        print(f"[launch] Fehler {type(e).__name__} {e}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
