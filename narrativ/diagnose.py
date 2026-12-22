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


async def wallets(ca: str):
    """Wallet-Profil der Stichprobe: Anzahl Transaktionen (max 1000), Alter der ersten Transaktion, Alter der letzten, Anteil am Supply."""
    import random
    import time
    url = "https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"]
    async with httpx.AsyncClient() as http:
        async def rpc(m, p):
            for i in range(5):
                r = await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=30)
                if r.status_code == 429:
                    await asyncio.sleep(1.5 * (i + 1))
                    continue
                return r.json().get("result")
        res = await rpc("getTokenAccounts", {"mint": ca, "limit": 1000, "page": 1})
        konten = sorted(((float(a.get("amount") or 0), a["owner"]) for a in res["token_accounts"]), reverse=True)
        gesamt = sum(a for a, _ in konten) or 1
        print(f"Konten gesamt {len(konten)}", flush=True)
        probe = konten[:15] + random.sample(konten[15:], min(25, max(0, len(konten) - 15)))
        zeilen = []
        for amt, o in probe:
            await asyncio.sleep(0.15)
            sigs = await rpc("getSignaturesForAddress", [o, {"limit": 1000}]) or []
            now = time.time()
            alt = (now - sigs[-1]["blockTime"]) / 86400 if sigs and sigs[-1].get("blockTime") else -1
            neu = (now - sigs[0]["blockTime"]) / 3600 if sigs and sigs[0].get("blockTime") else -1
            zeilen.append((len(sigs), alt, neu, amt / gesamt))
        for z in zeilen:
            print(f"  Tx {z[0]:4d}  erste Tx vor {z[1]:6.1f} Tagen  letzte Tx vor {z[2]:6.1f} Std  Anteil {z[3]:.2%}", flush=True)
        a = [z[1] for z in zeilen if z[1] >= 0]
        print(f"  Median Alter {sorted(a)[len(a)//2]:.1f} Tage; Wallets mit >=1000 Tx: {sum(1 for z in zeilen if z[0] >= 1000)}; jünger als 2 Tage: {sum(1 for x in a if x < 2)}; jünger als 14 Tage: {sum(1 for x in a if x < 14)}", flush=True)


async def main(ca: str):
    if ca == "ntfy":
        return await ntfy_verlauf()
    if ca.startswith("w:"):
        return await wallets(ca[2:])
    if ca.startswith("v:"):
        from narrativ.vertrauen import x_vertrauen, profil
        ca = ca[2:]
        async with httpx.AsyncClient() as http:
            links = []
            for p in (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=20)).json()[:3]:
                inf = p.get("info") or {}
                links += [x.get("url") for x in inf.get("socials") or []] + [x.get("url") for x in inf.get("websites") or []]
            info = (await http.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{ca}/info", timeout=20)).json()
            a = (info.get("data") or {}).get("attributes") or {}
            if a.get("twitter_handle"):
                links.append("https://x.com/" + a["twitter_handle"])
            links = list(dict.fromkeys(l for l in links if l))
            print("Links:", links, flush=True)
            print("X-Vertrauen:", await x_vertrauen(http, links), flush=True)
        return
    if ca.startswith("b:"):
        from narrativ.belegt import ca_belegt
        ca = ca[2:]
        async with httpx.AsyncClient() as http:
            links = []
            for p in (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=20)).json()[:3]:
                inf = p.get("info") or {}
                links += [x.get("url") for x in inf.get("socials") or []] + [x.get("url") for x in inf.get("websites") or []]
            info = (await http.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{ca}/info", timeout=20)).json()
            a = (info.get("data") or {}).get("attributes") or {}
            if a.get("twitter_handle"):
                links.append("https://x.com/" + a["twitter_handle"])
            links += a.get("websites") or []
            links = list(dict.fromkeys(l for l in links if l))
            print("Links:", links, flush=True)
            print("Beleg:", await ca_belegt(http, ca, links), flush=True)
        return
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
