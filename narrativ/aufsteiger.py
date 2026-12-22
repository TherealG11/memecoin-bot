"""Aufsteiger-Alarm für ÄLTERE Coins (Pool älter als 12 h): plötzlicher Volumen- und Preissprung, z. B. ZOL (31 Tage alt, +2'200 %).
Quelle: GeckoTerminal trending_pools (1 h und 5 min, je 2 Seiten), alle ~60 s. Danach Ursprungsprüfung (DexScreener-Links), Holder-/Funding-Check, push().
Kein Link ist kein Ausschluss (bei älteren Coins ist oft kein Anlass bekannt), steht dann aber als UNSICHER in der Meldung. Kauft/verkauft nie.
  NTFY_TOPIC=... python -m narrativ.aufsteiger --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import time

import httpx

from narrativ.holdercheck import pruefe as holder_pruefen
from narrativ.scanner import push
from narrativ.sprung import GT, alter_min, ursprung

MIN_ALTER_MIN = 12 * 60
MIN_MC, MAX_MC = 20_000, 10_000_000
MIN_LIQ = 10_000
MIN_VOL_H1 = 20_000
VOL_FAKTOR = 3.0        # Volumen der letzten Stunde gegen den Stundenschnitt der 23 Stunden davor
MIN_H1, MIN_H6 = 50.0, 150.0
MIN_KAEUFER = 100
MIN_KAUF_ANTEIL = 0.55
SPERRE = 12 * 3600


def f(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def ist_aufsteiger(at: dict, now: float) -> tuple[bool, list[str]]:
    """(ja/nein, Gründe) aus den Pool-Zahlen von GeckoTerminal."""
    alter = alter_min(at.get("pool_created_at", ""), now)
    if alter < MIN_ALTER_MIN:
        return False, []
    mc = f(at.get("market_cap_usd")) or f(at.get("fdv_usd"))
    vol = at.get("volume_usd") or {}
    h1, h24 = f(vol.get("h1")), f(vol.get("h24"))
    pc = at.get("price_change_percentage") or {}
    tx = (at.get("transactions") or {}).get("h1") or {}
    kauf, verk = int(tx.get("buys") or 0), int(tx.get("sells") or 0)
    if not (MIN_MC <= mc <= MAX_MC) or f(at.get("reserve_in_usd")) < MIN_LIQ or h1 < MIN_VOL_H1:
        return False, []
    if int(tx.get("buyers") or 0) < MIN_KAEUFER or kauf < MIN_KAUF_ANTEIL * max(kauf + verk, 1):
        return False, []
    schnitt = max(h24 - h1, 0) / 23
    faktor = h1 / schnitt if schnitt > 0 else 99.0
    preis = f(pc.get("h1")) >= MIN_H1 or f(pc.get("h6")) >= MIN_H6
    if not (preis and faktor >= VOL_FAKTOR):
        return False, []
    return True, [f"Volumen 1 h {h1/1000:,.0f}K $ = {faktor:.0f}x Stundenschnitt", f"Preis 1 h {f(pc.get('h1')):+.0f} %, 6 h {f(pc.get('h6')):+.0f} %, 24 h {f(pc.get('h24')):+.0f} %"]


async def runde(http, st: dict):
    now = time.time()
    for k, t in list(st.items()):
        if now - t > SPERRE:
            del st[k]
    for pfad in ("/trending_pools?duration=1h&page=1", "/trending_pools?duration=1h&page=2", "/trending_pools?duration=5m&page=1", "/trending_pools?duration=5m&page=2"):
        r = await http.get(GT + pfad, timeout=20)
        if r.status_code != 200:
            await asyncio.sleep(20)
            continue
        for p in r.json().get("data", []):
            at = p["attributes"]
            ca = (p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id") or "").replace("solana_", "")
            if not ca or ca in st:
                continue
            ok, gruende = ist_aufsteiger(at, now)
            if not ok:
                continue
            st[ca] = now
            text, _h = await ursprung(http, ca)
            h_rot, h_info = await holder_pruefen(http, ca)
            if h_rot:
                print(f"[aufsteiger] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
                continue
            name = (at.get("name") or "?").split(" / ")[0]
            tage = alter_min(at["pool_created_at"], now) / 1440
            mc = f(at.get("market_cap_usd")) or f(at.get("fdv_usd"))
            await push(http, f"Älterer Coin springt: {name}",
                       f"{ca}\nPool {tage:.0f} Tage alt, MC {mc/1000:,.0f}K $, Liquidität {f(at.get('reserve_in_usd'))/1000:,.0f}K $\n" + "\n".join(gruende)
                       + f"\n{text}\nHolder: {h_info}\nUNSICHER: Auslöser des Sprungs nicht belegt, nur Handels-Signal; kann schon am Ende der Bewegung sein", ca)
        await asyncio.sleep(3)


async def main_async(a):
    st: dict[str, float] = {}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while True:
            try:
                await runde(http, st)
            except Exception as e:
                print(f"[aufsteiger] Fehler {type(e).__name__} {e}", flush=True)
            if not end or time.time() > end:
                return
            await asyncio.sleep(a.intervall)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--intervall", type=float, default=60)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
