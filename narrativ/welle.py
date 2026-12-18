"""Aufmerksamkeits-Alarm (auch für alte Coins): ein Coin mit X-Link bekommt plötzlich viel Volumen (>=100K $ in 1 h), egal wie alt.
Quelle: GeckoTerminal trending_pools (1 h), alle 60 s. Nur Coins mit X-Konto/-Post auf DexScreener (kein Link = kein Alarm, sonst reiner
Sprung-Müll). Holder nicht rot, Cluster-Warnung im Text, immer UNSICHER. Pro Coin höchstens 1 Meldung je 6 h. Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.welle --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import time

import httpx

from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.scanner import push

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
DS = "https://api.dexscreener.com"
MIN_VOL_1H, MIN_MC, MAX_MC = 100_000, 30_000, 20_000_000


def ist_welle(vol_1h: float, fdv: float) -> bool:
    return vol_1h >= MIN_VOL_1H and MIN_MC <= fdv <= MAX_MC


async def pruefe_coin(http, ca: str, name: str, vol: float, fdv: float, alter_h: float):
    try:
        d = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
        b = max(d, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)) if d else {}
        info = b.get("info") or {}
        x = next((s["url"] for s in info.get("socials", []) if s.get("type") == "twitter"), "")
        web = next((w["url"] for w in info.get("websites", [])), "")
    except Exception:
        return
    if not x:
        print(f"[welle] kein X-Link, nicht gemeldet: {name} {ca}", flush=True)
        return
    h_rot, h_info = await holder_pruefen(http, ca)
    if h_rot:
        print(f"[welle] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
        return
    cl = await cluster_pruefen(http, ca)
    pc = b.get("priceChange") or {}
    await push(http, f"[NACH MIGRATION] Welle: {name}",
               f"{ca}\nMC {fdv/1000:,.0f}K $, Volumen 1 h {vol/1000:,.0f}K $, 1h {pc.get('h1', '?')} %, 24h {pc.get('h24', '?')} %, "
               f"Pool-Alter {alter_h:.0f} h\nX: {x}\nWebsite: {web or '-'}\nHolder: {h_info}"
               f"\nUNSICHER: plötzliche Aufmerksamkeit, Ursprung/Anlass nicht geprüft{chr(10) + cl if cl else ''}", ca)


async def main_async(a):
    seen: dict[str, float] = {}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while not end or time.time() < end:
            now = time.time()
            try:
                r = await http.get(f"{GT}/trending_pools?duration=1h", timeout=20)
                if r.status_code == 200:
                    for p in r.json().get("data", []):
                        at = p["attributes"]
                        ca = (p["relationships"]["base_token"]["data"]["id"] or "").replace("solana_", "")
                        vol = float((at.get("volume_usd") or {}).get("h1") or 0)
                        fdv = float(at.get("fdv_usd") or 0)
                        if not ca or now - seen.get(ca, 0) < 6 * 3600 or not ist_welle(vol, fdv):
                            continue
                        seen[ca] = now
                        import calendar
                        t = calendar.timegm(time.strptime(at["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
                        asyncio.create_task(pruefe_coin(http, ca, (at["name"] or "?").split(" / ")[0], vol, fdv, (now - t) / 3600))
            except Exception as e:
                print(f"[welle] Fehler {type(e).__name__} {e}", flush=True)
            await asyncio.sleep(60)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
