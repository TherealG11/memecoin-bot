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
from narrativ.profile import echte_website, handle_von, tweet_info
from narrativ.race import norm
from narrativ.scanner import PP, load_meta, push
from narrativ.xcheck import konto

BEOBACHTEN_S = 60 * 60      # jeden Kandidaten (Website/X) 60 Min beobachten: Gewinner starten oft langsam (Messung: nur ca. 1 von 10 Starts hat Website/X, kaum einer erreicht in 5 Min viele Käufe)
BEOBACHTEN_TWEET_S = 12 * 3600   # Meme mit verlinktem X-Post: bis zur Migration beobachten (Cheese: 11 Std. auf der Kurve, Meldung kam erst nach der Migration)
TAKT_S = 30                 # DexScreener alle 30 s (bis 30 Coins pro Aufruf)
from narrativ.params import lade as _lade
_P = _lade()
MIN_KAEUFE_5M, MIN_VOL_5M, MIN_MC = _P["momentum_min_kaeufe_5m"], float(_P["momentum_min_vol_5m"]), 4_000.0
MAX_VERKAUF_ANTEIL = 0.45
MAX_PRO_STUNDE = 8
DEV_FENSTER, DEV_SERIE = 24 * 3600, 3    # >=3 Starts desselben Dev-Wallets in 24 Std. = Serien-Starter, nicht melden
KOPIE_FENSTER, KOPIE_ANZAHL = 900, 5   # >=5 gleichnamige Coins in 15 Min = Kopie-Welle (eigener Melder), hier nicht
# PumpPortal-Trade-Stream braucht einen bezahlten API-Key, darum Kurvenzahlen über DexScreener (Paar dexId=pumpfun).


@dataclass
class Stat:
    name: str
    twitter: str
    website: str
    start: float
    projekt: bool = False   # eigenes X-Konto (kein Post-Link) oder echte erreichbare Website
    gemeldet: bool = False
    dev: str = ""
    max_kauf: int = 0
    max_vol: float = 0.0
    frist: float = BEOBACHTEN_S   # Beobachtungsdauer in Sekunden


def bewerte(pair: dict) -> str | None:
    """pair = DexScreener-Paar eines Coins auf der Kurve. None = kein Momentum, sonst Begründung."""
    if pair.get("dexId") != "pumpfun":
        return None
    t = (pair.get("txns") or {}).get("m5") or {}
    kauf, verk = int(t.get("buys") or 0), int(t.get("sells") or 0)
    vol = float((pair.get("volume") or {}).get("m5") or 0)
    mc = float(pair.get("marketCap") or pair.get("fdv") or 0)
    if verk > kauf * MAX_VERKAUF_ANTEIL or mc < MIN_MC:
        return None
    spaet_stark = mc >= 15_000 and kauf >= 30 and vol >= 3_000    # langsamer Start, aber jetzt ca. 35 % der Kurve und regelmässig Käufer
    if not spaet_stark and (kauf < MIN_KAEUFE_5M or vol < MIN_VOL_5M):
        return None
    return f"letzte 5 Min: {kauf} Käufe, {verk} Verkäufe, Volumen {vol/1000:,.1f}K $"


async def melde_momentum(http, ca: str, s: Stat, grund: str, vergangen: float, kopien: int, dev_starts: int = 1):
    ktag, auf_kurve, mc = await tag_von(http, ca)
    if not auf_kurve:
        print(f"[momentum] schon migriert, nicht gemeldet: {s.name}", flush=True)
        return False
    mit_post = "/status/" in (s.twitter or "")
    if kopien >= KOPIE_ANZAHL and not mit_post:
        print(f"[momentum] Kopie-Welle ({kopien} gleichnamige), hier nicht gemeldet: {s.name}", flush=True)
        return False
    if dev_starts >= DEV_SERIE:
        print(f"[momentum] Dev-Serie ({dev_starts} Starts in 24 Std.), nicht gemeldet: {s.name}", flush=True)
        return False
    h_rot, h_info = await holder_pruefen(http, ca)
    if h_rot:
        print(f"[momentum] Holder rot, nicht gemeldet: {s.name} {h_rot}", flush=True)
        return False
    h = handle_von(s.twitter)
    kt = await konto(http, h) if (h and "/status/" not in s.twitter) else None
    konto_txt = f"X-Konto @{h}: {kt[0]:,} Follower, {kt[1]:.0f} Tage alt" if kt else f"X: {s.twitter or '-'}"
    ti = await tweet_info(http, s.twitter)
    if ti:
        konto_txt += f"\n{ti}"
    cl = await cluster_pruefen(http, ca)
    art = "Projekt" if s.projekt else "Meme"
    await push(http, f"{ktag} {art} auf Kurve: {s.name}",
               f"{ca}\n{vergangen/60:.1f} Min nach Start (beobachtet), MC {mc/1000:,.1f}K $\n{grund}\n{konto_txt}\nWebsite: {s.website or '-'}\n"
               f"Holder: {h_info}\nUNSICHER: frühes Kaufinteresse bei Coin mit {'eigener Website/eigenem X-Konto' if s.projekt else 'X-Link'}; Echtheit nicht geprüft{chr(10) + cl if cl else ''}", ca)
    return True


async def main_async(a):
    stats: dict[str, Stat] = {}
    gemeldet_t: list[float] = []
    end = time.time() + a.dauer * 60 if a.dauer else None

    namen: dict[str, list] = {}
    devs: dict[str, list] = {}

    async def neu(http, m):
        dev = m.get("traderPublicKey") or ""
        if dev:
            q = devs.setdefault(dev, [])
            q.append(time.time())
            q[:] = [t for t in q if time.time() - t < DEV_FENSTER]
        meta = await load_meta(http, m["uri"])
        if not meta:
            return
        nm = m.get("name") or m.get("symbol") or "?"
        q = namen.setdefault(norm(nm), [])
        q.append(time.time())
        q[:] = [t for t in q if time.time() - t < KOPIE_FENSTER]
        web = meta["website"] if echte_website(meta["website"]) else ""
        eigenes_konto = bool(handle_von(meta["twitter"])) and "/status/" not in meta["twitter"]
        if not (meta["twitter"] or web):
            return
        site_ok = False
        if web:
            try:
                site_ok = (await http.get(web, timeout=8, follow_redirects=True)).status_code < 400
            except Exception:
                site_ok = False
        frist = BEOBACHTEN_TWEET_S if "/status/" in (meta["twitter"] or "") else BEOBACHTEN_S
        stats[m["mint"]] = Stat(nm, meta["twitter"], web, time.time(), projekt=eigenes_konto or site_ok, frist=frist, dev=dev)

    async def takt(http):
        while not end or time.time() < end:
            await asyncio.sleep(TAKT_S)
            now = time.time()
            for ca in [c for c, s in stats.items() if now - s.start > s.frist or s.gemeldet]:
                s = stats.pop(ca)
                if not s.gemeldet:
                    print(f"[momentum] nie ausgelöst: {s.name} {ca} max Käufe/5 Min {s.max_kauf}, max Volumen/5 Min {s.max_vol:,.0f} $", flush=True)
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
                    if s and p.get("dexId") == "pumpfun":
                        t5 = (p.get("txns") or {}).get("m5") or {}
                        s.max_kauf = max(s.max_kauf, int(t5.get("buys") or 0))
                        s.max_vol = max(s.max_vol, float((p.get("volume") or {}).get("m5") or 0))
                    grund = bewerte(p) if s and not s.gemeldet else None
                    gemeldet_t[:] = [t for t in gemeldet_t if now - t < 3600]
                    if grund and len(gemeldet_t) < MAX_PRO_STUNDE:
                        s.gemeldet = True
                        gemeldet_t.append(now)
                        asyncio.create_task(melde_momentum(http, ca, s, grund, now - s.start, len(namen.get(norm(s.name), [])), len(devs.get(s.dev, []))))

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
