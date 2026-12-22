"""Früh-Melder für Coins auf ALLEN Solana-Plattformen ausser pump.fun (Raydium Launchlab, Meteora DBC, usw.).
Quelle: GeckoTerminal new_pools (alle ca. 12 s, 2 Seiten), pump.fun-Pools werden übersprungen (dafür gibt es launch/momentum).
Jeder neue Coin wird bis 2 Std. beobachtet; DexScreener liefert alle 30 s Käufe, Verkäufe, Volumen und Market Cap (gleiche Schwellen wie
momentum.bewerte). Löst ein Coin aus und hat Website oder X-Link (GeckoTerminal-Info), laufen Holder-, Funding- und Cluster-Check, dann die Meldung.
Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.plattformen --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import calendar
import time
from dataclasses import dataclass

import httpx

from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.momentum import bewerte, MAX_PRO_STUNDE
from narrativ.profile import echte_website, tweet_info
from narrativ.scanner import push

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
DS = "https://api.dexscreener.com/tokens/v1/solana/"
# Übersprungen: pump.fun (eigene Melder) und Pumpswap-Pools von pump.fun-Coins (CA endet auf "pump" = migriert, Welle).
# Pumpswap-Pools anderer CA (z. B. OBLIT, anderswo gestartet) bleiben im Blick.
BEOBACHTEN_S = 2 * 3600
MAX_BEOBACHTET = 400
MAX_POOL_ALTER_MIN = 30        # nur wirklich neue Pools aufnehmen


@dataclass
class Kandidat:
    name: str
    dex: str
    start: float
    gemeldet: bool = False
    max_kauf: int = 0
    max_vol: float = 0.0
    liq: float = 0.0


def pool_zu_kandidat(pool: dict, now: float) -> tuple[str, Kandidat] | None:
    """GeckoTerminal-Pool -> (CA, Kandidat) oder None (pump.fun, zu alt, keine CA)."""
    try:
        dex = pool["relationships"]["dex"]["data"]["id"]
        ca = pool["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
        a = pool["attributes"]
        created = calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
    except (KeyError, ValueError, IndexError):
        return None
    if dex == "pump-fun" or (now - created) / 60 > MAX_POOL_ALTER_MIN:
        return None
    return ca, Kandidat((a.get("name") or "?").split(" / ")[0], dex, created)


async def hole(http, url: str):
    for _ in range(3):
        r = await http.get(url, timeout=15)
        if r.status_code != 429:
            return r.json() if r.status_code == 200 else {}
        await asyncio.sleep(15)
    return {}


async def melde(http, ca: str, k: Kandidat, grund: str, pair: dict, kopien: int = 0, fuehrt: bool = True):
    info = ((await hole(http, f"{GT}/tokens/{ca}/info")).get("data") or {}).get("attributes") or {}
    web = next((w for w in (info.get("websites") or []) if w), "")
    tw = info.get("twitter_handle") or ""
    tw = f"https://x.com/{tw}" if tw else ""
    ohne_link = not (tw or echte_website(web))
    beleg = ""
    if kopien >= 1:   # gleichnamige Kopien: nur melden, wenn X-Konto/Website des Projekts diese CA selbst nennt
        from narrativ.belegt import ca_belegt
        ok, beleg = await ca_belegt(http, ca, [tw, web])
        if not ok:
            print(f"[plattformen] {kopien} gleichnamige, CA nicht beim Projekt belegt, nicht gemeldet: {k.name} {ca}", flush=True)
            return False
    elif ohne_link and not fuehrt:
        print(f"[plattformen] kein X/Website, nicht gemeldet: {k.name} {ca} ({k.dex})", flush=True)
        return False
    h_rot, h_info = await holder_pruefen(http, ca)
    if h_rot:
        print(f"[plattformen] Holder rot, nicht gemeldet: {k.name} {ca} {h_rot}", flush=True)
        return False
    cl = await cluster_pruefen(http, ca)
    ti = await tweet_info(http, tw)
    mc = float(pair.get("marketCap") or pair.get("fdv") or 0)
    liq = float((pair.get("liquidity") or {}).get("usd") or 0)
    mig = k.dex == "pumpswap" and ca.endswith("pump")
    zusatz = "\nOHNE X/Website: reines Handels-Signal (Amen: egal auf welchem Launchpad), selbst prüfen" if ohne_link else ""
    await push(http, f"{'[NACH MIGRATION] Läufer' if mig else f'[{k.dex}] Neu'}: {k.name}",
               f"{ca}\n{(time.time() - k.start) / 60:.0f} Min nach Pool-Start, MC {mc/1000:,.1f}K $, Liquidität {liq/1000:,.1f}K $\n{grund}\n"
               f"X: {tw or '-'}\nWebsite: {web or '-'}\n{ti + chr(10) if ti else ''}Holder: {h_info}"
               f"{zusatz}\nUNSICHER: {'migrierter pump.fun-Coin' if mig else f'früher Coin auf {k.dex} (nicht pump.fun)'}; Echtheit nicht geprüft{chr(10) + cl if cl else ''}" + (f"\nBELEGT: {beleg}" if beleg else ""), ca)
    return True


async def main_async(a):
    kand: dict[str, Kandidat] = {}
    gemeldet_t: list[float] = []
    end = time.time() + a.dauer * 60 if a.dauer else None

    async def neue_pools(http):
        while not end or time.time() < end:
            now = time.time()
            for seite in (1, 2, 3, 4, 5):   # der Feed dreht sich ~1 Pool/s (zu 95 % pump.fun): 5 Seiten = ~100 s Rückblick, Abfrage alle ~40 s
                try:
                    for p in (await hole(http, f"{GT}/new_pools?include=base_token&page={seite}")).get("data", []):
                        r = pool_zu_kandidat(p, now)
                        if r and r[0] not in kand and len(kand) < MAX_BEOBACHTET:
                            kand[r[0]] = r[1]
                except Exception as e:
                    print(f"[plattformen] {type(e).__name__}", flush=True)
                await asyncio.sleep(2.5)
            await asyncio.sleep(20)

    async def takt(http):
        while not end or time.time() < end:
            await asyncio.sleep(30)
            now = time.time()
            for ca in [c for c, k in kand.items() if now - k.start > BEOBACHTEN_S or k.gemeldet]:
                kand.pop(ca, None)
            cas = list(kand)
            for i in range(0, len(cas), 30):
                try:
                    r = await http.get(DS + ",".join(cas[i:i + 30]), timeout=15)
                    paare = r.json() if r.status_code == 200 else []
                except Exception:
                    continue
                for p in paare:
                    ca = (p.get("baseToken") or {}).get("address")
                    k = kand.get(ca)
                    if not k:
                        continue
                    k.liq = max(k.liq, float((p.get("liquidity") or {}).get("usd") or 0))
                    if k.gemeldet:
                        continue
                    grund = bewerte({**p, "dexId": "pumpfun"})   # Schwellen wie bei der Kurve
                    gemeldet_t[:] = [t for t in gemeldet_t if now - t < 3600]
                    if grund and len(gemeldet_t) < MAX_PRO_STUNDE:
                        k.gemeldet = True
                        gemeldet_t.append(now)
                        gleich = [o for o in kand.values() if o.name.lower() == k.name.lower()]
                        fuehrt = k.liq >= 10_000 and len(gleich) == 1   # Amen: Liquidität/MC/Holder sind per Bots manipulierbar, bei gleichnamigen Kopien ist der echte nicht belegbar -> ohne Link keiner
                        asyncio.create_task(melde(http, ca, k, grund, p, len(gleich) - 1, fuehrt))

    async with httpx.AsyncClient() as http:
        await asyncio.gather(neue_pools(http), takt(http))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
