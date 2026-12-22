"""Kurven-Momentum: beobachtet neue Pump.fun-Coins live (PumpPortal-Start-Stream) in den ersten Minuten und meldet, solange der Coin
noch auf der Kurve ist, sobald viele Käufe in 5 Min passieren (Zahlen von DexScreener). Nur Coins mit X-Link in den Metadaten. Strenge Schwellen, höchstens
MAX_PRO_STUNDE Meldungen pro Stunde. Titel «[KURVE n %] Momentum: NAME» (eigene Art fürs Paper-Konto). Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.momentum --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from collections import deque
from dataclasses import dataclass, field

import httpx
import websockets

from narrativ import devwatch
from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.kurve import tag_von
from narrativ.profile import echte_website, handle_von, tweet_info
from narrativ.race import norm
from narrativ.scanner import PP, load_meta, push, zeitspur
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
# Kurvenzahlen: mit PUMPPORTAL_API_KEY in Echtzeit über den PumpPortal-Trade-Stream (bezahlt: 0,01 SOL je 10'000 Nachrichten), sonst
# oder bei Fehler/leerem Guthaben über DexScreener alle 30 s (Paar dexId=pumpfun). Beide laufen parallel, wer zuerst auslöst, meldet.
PP_KEY_URL = "wss://pumpportal.fun/api/data?api-key="
RT_FENSTER = 300             # Sekunden: Käufe/Verkäufe der letzten 5 Min
RT_MAX_FEHLER = 3            # danach Rückfall auf DexScreener-Abfrage
MAX_ABOS = 300               # höchstens so viele Coins gleichzeitig im Trade-Stream (Kosten)


def live_paar(trades, sol_usd: float) -> dict:
    """trades = Einträge (Zeit, ist_kauf, sol, mc_sol) der letzten 5 Min. Baut ein DexScreener-ähnliches Paar für bewerte()."""
    kauf = sum(1 for t in trades if t[1])
    verk = len(trades) - kauf
    vol = sum(t[2] for t in trades) * sol_usd
    mc = trades[-1][3] * sol_usd if trades else 0.0
    return {"dexId": "pumpfun", "txns": {"m5": {"buys": kauf, "sells": verk}}, "volume": {"m5": vol}, "marketCap": mc}


@dataclass
class Stat:
    name: str
    twitter: str
    website: str
    start: float
    stark: bool = False     # X-Konto vertrauenswürdig und gross: lockere Schwelle
    projekt: bool = False   # eigenes X-Konto (kein Post-Link) oder echte erreichbare Website
    gemeldet: bool = False
    dev: str = ""
    max_kauf: int = 0
    max_vol: float = 0.0
    frist: float = BEOBACHTEN_S   # Beobachtungsdauer in Sekunden


def bewerte(pair: dict, nur_pumpfun: bool = True, locker: bool = False) -> str | None:
    """pair = DexScreener-Paar eines Coins auf der Kurve. None = kein Momentum, sonst Begründung.
    nur_pumpfun=False: auch Paare anderer Plattformen (Launchlab, Meteora usw.), siehe plattformen.py."""
    if nur_pumpfun and pair.get("dexId") != "pumpfun":
        return None
    t = (pair.get("txns") or {}).get("m5") or {}
    kauf, verk = int(t.get("buys") or 0), int(t.get("sells") or 0)
    vol = float((pair.get("volume") or {}).get("m5") or 0)
    mc = float(pair.get("marketCap") or pair.get("fdv") or 0)
    if verk > kauf * MAX_VERKAUF_ANTEIL or mc < MIN_MC:
        return None
    spaet_stark = mc >= 15_000 and kauf >= 30 and vol >= 3_000    # langsamer Start, aber jetzt ca. 35 % der Kurve und regelmässig Käufer
    min_k, min_v = (MIN_KAEUFE_5M // 2, MIN_VOL_5M / 2) if locker else (MIN_KAEUFE_5M, MIN_VOL_5M)   # starkes X-Konto: halbe Schwelle, damit früher gemeldet wird
    if not spaet_stark and (kauf < min_k or vol < min_v):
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
    beleg = ""
    if kopien >= 1:   # Amen: bei gleichnamigen Kopien nur der Coin, dessen CA das X-Konto/die Website des Projekts selbst nennt
        from narrativ.belegt import ca_belegt
        ok, beleg = await ca_belegt(http, ca, [s.twitter, s.website])
        if not ok:
            print(f"[momentum] {kopien} gleichnamige, CA nicht beim Projekt belegt, nicht gemeldet: {s.name} {ca}", flush=True)
            return False
    if dev_starts >= DEV_SERIE:
        print(f"[momentum] Dev-Serie ({dev_starts} Starts in 24 Std.), nicht gemeldet: {s.name}", flush=True)
        return False
    zeitspur(ca, "melde_start")
    h_rot, h_info = await holder_pruefen(http, ca)
    zeitspur(ca, "holder_fertig", rot=bool(h_rot))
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
               f"Holder: {h_info}\nUNSICHER: frühes Kaufinteresse bei Coin mit {'eigener Website/eigenem X-Konto' if s.projekt else 'X-Link'}; Echtheit nicht geprüft{chr(10) + cl if cl else ''}" + (f"\nBELEGT: {beleg}" if beleg else ""), ca)
    return True


async def main_async(a):
    stats: dict[str, Stat] = {}
    gemeldet_t: list[float] = []
    end = time.time() + a.dauer * 60 if a.dauer else None

    namen: dict[str, list] = {}
    devs: dict[str, list] = {}
    sol_usd = [float(os.environ.get("SOL_USD") or 150)]
    live: dict[str, deque] = {}
    markiert: set = set()
    dev_liste = devwatch.lade()

    def ausloesen(http, ca: str, s: Stat, grund: str, now: float):
        gemeldet_t[:] = [t for t in gemeldet_t if now - t < 3600]
        if len(gemeldet_t) >= MAX_PRO_STUNDE or s.gemeldet:
            return
        s.gemeldet = True
        gemeldet_t.append(now)
        zeitspur(ca, "ausgeloest", name=s.name, nach_s=round(now - s.start), grund=grund[:60])
        asyncio.create_task(melde_momentum(http, ca, s, grund, now - s.start, len(namen.get(norm(s.name), [])), len(devs.get(s.dev, []))))

    async def neu(http, m):
        dev = m.get("traderPublicKey") or ""
        d_ = devwatch.treffer(dev, dev_liste)
        if d_:   # gelisteter Dev: sofort melden, vor allen Filtern
            t_, x_ = devwatch.meldung(m, d_)
            print(f"[momentum] {t_} CA {m['mint']}", flush=True)
            await push(http, t_, x_, m["mint"])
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
        from narrativ.vertrauen import stark as x_stark
        stats[m["mint"]].stark = await x_stark(http, [meta["twitter"]])
        zeitspur(m["mint"], "beobachtet_ab", name=nm)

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
                    try:
                        sol_usd[0] = float(p["priceUsd"]) / float(p["priceNative"])
                    except (KeyError, ValueError, ZeroDivisionError, TypeError):
                        pass
                    grund = bewerte(p, locker=s.stark) if s and not s.gemeldet else None
                    if grund:
                        ausloesen(http, ca, s, grund, now)

    async def echtzeit(http):
        """Käufe/Verkäufe jedes beobachteten Coins live über PumpPortal (braucht PUMPPORTAL_API_KEY). Bei Fehler: Rückfall auf takt()."""
        key = os.environ.get("PUMPPORTAL_API_KEY", "").strip()
        if not key:
            print("[momentum] kein PUMPPORTAL_API_KEY, Kurvenzahlen nur über DexScreener (alle 30 s)", flush=True)
            return
        fehler = 0
        while (not end or time.time() < end) and fehler < RT_MAX_FEHLER:
            try:
                async with websockets.connect(PP_KEY_URL + key, ping_interval=20, max_size=2**22) as ws:
                    abos: set[str] = set()

                    async def abonnieren():
                        while True:
                            await asyncio.sleep(5)
                            neu_ = [c for c, s_ in stats.items() if c not in abos and not s_.gemeldet][:max(0, MAX_ABOS - len(abos))]
                            weg = [c for c in abos if c not in stats or stats[c].gemeldet]
                            for i in range(0, len(neu_), 50):
                                await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": neu_[i:i + 50]}))
                            for i in range(0, len(weg), 50):
                                await ws.send(json.dumps({"method": "unsubscribeTokenTrade", "keys": weg[i:i + 50]}))
                            abos.update(neu_)
                            abos.difference_update(weg)
                            for c in weg:
                                live.pop(c, None)
                    t = asyncio.create_task(abonnieren())
                    try:
                        print("[momentum] PumpPortal-Echtzeit verbunden", flush=True)
                        async for raw in ws:
                            if end and time.time() > end:
                                return
                            m = json.loads(raw)
                            if m.get("errors") or m.get("error") or (isinstance(m.get("message"), str) and "api" in m["message"].lower() and not m.get("txType")):
                                print(f"[momentum] PumpPortal-Echtzeit Fehler: {str(m)[:200]}", flush=True)
                                fehler += 1
                                break
                            ca, tx = m.get("mint"), m.get("txType")
                            s_ = stats.get(ca)
                            if not s_ or tx not in ("buy", "sell"):
                                continue
                            fehler = 0
                            now = time.time()
                            q = live.setdefault(ca, deque())
                            q.append((now, tx == "buy", float(m.get("solAmount") or 0), float(m.get("marketCapSol") or 0)))
                            while q and now - q[0][0] > RT_FENSTER:
                                q.popleft()
                            paar = live_paar(list(q), sol_usd[0])
                            t5 = paar["txns"]["m5"]
                            s_.max_kauf = max(s_.max_kauf, t5["buys"])
                            s_.max_vol = max(s_.max_vol, paar["volume"]["m5"])
                            if not s_.gemeldet:
                                if t5["buys"] >= MIN_KAEUFE_5M and paar["volume"]["m5"] >= MIN_VOL_5M and (ca, "kv") not in markiert:   # Menge erreicht: warum noch nicht gemeldet?
                                    markiert.add((ca, "kv"))
                                    zeitspur(ca, "menge_erreicht", kauf=t5["buys"], verk=t5["sells"], vol=round(paar["volume"]["m5"]), mc=round(paar["marketCap"]), nach_s=round(now - s_.start))
                                grund = bewerte(paar, locker=s_.stark)
                                if grund:
                                    ausloesen(http, ca, s_, grund + " (Echtzeit)", now)
                    finally:
                        t.cancel()
            except (OSError, websockets.WebSocketException, ValueError) as e:
                fehler += 1
                print(f"[momentum] PumpPortal-Echtzeit Verbindung weg ({type(e).__name__}), Versuch {fehler}/{RT_MAX_FEHLER}", flush=True)
                await asyncio.sleep(5)
        if fehler >= RT_MAX_FEHLER:
            print("[momentum] PumpPortal-Echtzeit aus (Schlüssel/Guthaben?), Rückfall auf DexScreener alle 30 s", flush=True)

    async with httpx.AsyncClient() as http:
        asyncio.create_task(takt(http))
        asyncio.create_task(echtzeit(http))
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
