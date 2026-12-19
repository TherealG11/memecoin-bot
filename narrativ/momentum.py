"""Kurven-Momentum: beobachtet neue Pump.fun-Coins live (PumpPortal-Start-Stream) in den ersten Minuten und meldet, solange der Coin
noch auf der Kurve ist, sobald viele Käufe in 5 Min passieren (Zahlen von DexScreener). Nur Coins mit X-Link in den Metadaten. Strenge Schwellen, höchstens
MAX_PRO_STUNDE Meldungen pro Stunde. Titel «[KURVE n %] Momentum: NAME» (eigene Art fürs Paper-Konto). Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.momentum --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from dataclasses import dataclass, field

import httpx
import websockets

from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.kurve import tag_von
from narrativ.scanner import PP, load_meta, push

BEOBACHTEN_S = 10 * 60      # jeden Coin 10 Min nach dem Start beobachten
TAKT_S = 30                 # DexScreener alle 30 s (bis 30 Coins pro Aufruf)
from narrativ.params import lade as _lade
_P = _lade()
MIN_KAEUFE_5M, MIN_VOL_5M, MIN_MC = _P["momentum_min_kaeufe_5m"], float(_P["momentum_min_vol_5m"]), 4_000.0
MAX_VERKAUF_ANTEIL = 0.45
MAX_PRO_STUNDE = 6
# PumpPortal-Trade-Stream braucht einen bezahlten API-Key, darum Kurvenzahlen über DexScreener (Paar dexId=pumpfun).


@dataclass
class Stat:
    name: str
    twitter: str
    website: str
    start: float
    gemeldet: bool = False


def bewerte(pair: dict) -> str | None:
    """pair = DexScreener-Paar eines Coins auf der Kurve. None = kein Momentum, sonst Begründung."""
    if pair.get("dexId") != "pumpfun":
        return None
    t = (pair.get("txns") or {}).get("m5") or {}
    kauf, verk = int(t.get("buys") or 0), int(t.get("sells") or 0)
    vol = float((pair.get("volume") or {}).get("m5") or 0)
    mc = float(pair.get("marketCap") or pair.get("fdv") or 0)
    if kauf < MIN_KAEUFE_5M or vol < MIN_VOL_5M or mc < MIN_MC or verk > kauf * MAX_VERKAUF_ANTEIL:
        return None
    return f"letzte 5 Min: {kauf} Käufe, {verk} Verkäufe, Volumen {vol/1000:,.1f}K $"


async def melde_momentum(http, ca: str, s: Stat, grund: str, vergangen: float):
    ktag, auf_kurve, mc = await tag_von(http, ca)
    if not auf_kurve:
        print(f"[momentum] schon migriert, nicht gemeldet: {s.name}", flush=True)
        return False
    h_rot, h_info = await holder_pruefen(http, ca)
    if h_rot:
        print(f"[momentum] Holder rot, nicht gemeldet: {s.name} {h_rot}", flush=True)
        return False
    cl = await cluster_pruefen(http, ca)
    await push(http, f"{ktag} Momentum: {s.name}",
               f"{ca}\n{vergangen/60:.1f} Min nach Start (beobachtet), MC {mc/1000:,.1f}K $\n{grund}\nX: {s.twitter}\nWebsite: {s.website or '-'}\n"
               f"Holder: {h_info}\nUNSICHER: reines Kaufmomentum, Ursprung/Anlass nicht geprüft{chr(10) + cl if cl else ''}", ca)
    return True


async def main_async(a):
    stats: dict[str, Stat] = {}
    gemeldet_t: list[float] = []
    end = time.time() + a.dauer * 60 if a.dauer else None

    async def neu(http, m):
        meta = await load_meta(http, m["uri"])
        if meta and meta["twitter"]:
            stats[m["mint"]] = Stat(m.get("name") or m.get("symbol") or "?", meta["twitter"], meta["website"], time.time())

    async def takt(http):
        while not end or time.time() < end:
            await asyncio.sleep(TAKT_S)
            now = time.time()
            for ca in [c for c, s in stats.items() if now - s.start > BEOBACHTEN_S or s.gemeldet]:
                del stats[ca]
            cas = list(stats)
            for i in range(0, len(cas), 30):
                try:
                    r = await http.get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(cas[i:i + 30]), timeout=15)
                    paare = r.json() if r.status_code == 200 else []
                except Exception:
                    continue
                for p in paare:
                    ca = (p.get("baseToken") or {}).get("address")
                    s = stats.get(ca)
                    grund = bewerte(p) if s and not s.gemeldet else None
                    gemeldet_t[:] = [t for t in gemeldet_t if now - t < 3600]
                    if grund and len(gemeldet_t) < MAX_PRO_STUNDE:
                        s.gemeldet = True
                        gemeldet_t.append(now)
                        asyncio.create_task(melde_momentum(http, ca, s, grund, now - s.start))

    async with httpx.AsyncClient() as http:
        asyncio.create_task(takt(http))
        while not end or time.time() < end:
            try:
                async with websockets.connect(PP, ping_interval=20, max_size=2**22) as ws:
                    await ws.send(json.dumps({"method": "subscribeNewToken"}))
                    async for raw in ws:
                        if end and time.time() > end:
                            return
                        m = json.loads(raw)
                        if m.get("mint") and m.get("uri"):
                            asyncio.create_task(neu(http, m))
            except (OSError, websockets.WebSocketException) as e:
                print(f"[momentum] Verbindung weg ({e}), neu in 5 s", flush=True)
                await asyncio.sleep(5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
