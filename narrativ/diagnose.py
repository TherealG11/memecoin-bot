"""Diagnose eines Coins mit den echten Schlüsseln (GitHub-Lauf): welche Filter würden ihn durchlassen oder stoppen?
  python -m narrativ.diagnose <CA>"""
from __future__ import annotations

import asyncio
import os
import sys

import httpx

from narrativ.holdercheck import breit_cluster, breit_tor, pruefe
from narrativ.momentum import bewerte


async def ntfy_verlauf():
    """Letzte Meldungen aus dem ntfy-Verlauf (Titel + CA-Zeilen), damit klar ist, was der Radar wirklich gesendet hat."""
    import json
    t = os.environ.get("NTFY_TOPIC")
    if not t:
        print("kein NTFY_TOPIC")
        return
    async with httpx.AsyncClient() as http:
        r = await http.get(f"https://ntfy.sh/{t}/json?poll=1&since=3h", timeout=30)
    import time
    for l in r.text.splitlines():
        try:
            m = json.loads(l)
        except ValueError:
            continue
        if m.get("event") != "message":
            continue
        txt = (m.get("message") or "").replace("\n", " | ")
        print(time.strftime("%H:%M", time.gmtime(m.get("time", 0))), (m.get("title") or "")[:70], "::", txt[:700], flush=True)


async def main(ca: str):
    if ca == "ntfy":
        return await ntfy_verlauf()
    print(f"Helius-Schlüssel gesetzt: {bool(os.environ.get('HELIUS_API_KEY'))}, STRENG={os.environ.get('STRENG', 'an')}", flush=True)
    async with httpx.AsyncClient() as http:
        paare = (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=20)).json()
        for p in paare[:3]:
            print("Paar:", p.get("dexId"), "MC", p.get("marketCap"), "Liq", (p.get("liquidity") or {}).get("usd"), "txns", p.get("txns"), "socials", (p.get("info") or {}).get("socials"), flush=True)
            print("  Momentum:", bewerte({**p, "dexId": "pumpfun"}), flush=True)
        info = (await http.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{ca}/info", timeout=20)).json()
        a = (info.get("data") or {}).get("attributes") or {}
        print("GT-Info: X", a.get("twitter_handle"), "Web", a.get("websites"), "Holder", (a.get("holders") or {}).get("count"), flush=True)
        rot, hinfo = await pruefe(http, ca)
        print("Holder-Prüfung:", rot, hinfo, flush=True)
        if os.environ.get("HELIUS_API_KEY"):
            print("Breit:", await breit_cluster(http, ca, "https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"]), flush=True)
        print("Tor (strenger Modus):", await breit_tor(http, ca), flush=True)


async def alle(cas):
    for c in cas:
        print(f"\n##### {c}", flush=True)
        await main(c)


if __name__ == "__main__":
    asyncio.run(alle(sys.argv[1].split()))
