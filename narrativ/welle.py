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
MIN_VOL_GATE = 50_000   # Vorfilter: junge Projekte ab 50K, alte Revival-Coins ab 100K (siehe pruefe_coin)


def ist_welle(vol_1h: float, fdv: float) -> bool:
    return vol_1h >= MIN_VOL_GATE and MIN_MC <= fdv <= MAX_MC


MIN_ALTER_H, MIN_FALL = 24, 0.5


def ist_revival(candles: list) -> bool:
    """candles: [ts, o, h, l, c, v] aufsteigend. Revival = ATH gemacht, danach mind. 50 % gefallen (vor den letzten 2 h)."""
    if len(candles) < 6:
        return False
    hi = max(range(len(candles)), key=lambda i: candles[i][2])
    rest = candles[hi + 1:-2]
    return bool(rest) and min(c[3] for c in rest) <= candles[hi][2] * MIN_FALL


async def revival(http, pool: str) -> bool:
    try:
        r = await http.get(f"{GT}/pools/{pool}/ohlcv/hour?aggregate=1&limit=168", timeout=20)
        if r.status_code != 200:
            return False
        c = sorted(r.json()["data"]["attributes"]["ohlcv_list"], key=lambda x: x[0])
        return ist_revival([[float(v) for v in x] for x in c])
    except Exception:
        return False


MIN_VOL_PROJEKT = 50_000


async def halterzahl(http, ca: str, gt: dict) -> int | None:
    """GeckoTerminal kennt die Halter neuer Coins oft noch nicht (21.-26.12.: bei 581 von 595 Ablehnungen stand 0). Dann zählt Jupiter (kostenlos).
    None = keine Quelle hat eine Zahl. Nur zur Anzeige."""
    n = int((gt.get("holders") or {}).get("count") or 0)
    for versuch in range(3):
        if n:
            return n
        try:
            j = (await http.get("https://lite-api.jup.ag/tokens/v2/search", params={"query": ca}, timeout=15)).json()
            n = int(next(t for t in j if t["id"] == ca).get("holderCount") or 0)
        except Exception:   # meist Ratenlimit: kurz warten
            await asyncio.sleep(2 * (versuch + 1))
    return n or None


async def projekt_jung(http, ca: str, name: str, vol: float, fdv: float, alter_h: float, min_vol: float = MIN_VOL_PROJEKT) -> bool:
    """Junger migrierter Coin (<24 h) nur als Projekt: echte Website oder X-Konto, führender Coin des Namens.
    Bots, die mitkaufen, sind bei einem echten Projekt kein Ausschlussgrund (Amen), nur Kopien ohne Beleg."""
    from narrativ.profile import echte_website, projekt_frei
    from narrativ.race import fuehrender
    from narrativ.kurve import tag_von
    if vol < min_vol:
        return False
    try:
        d = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
        b = max(d, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)) if d else {}
        info = b.get("info") or {}
        x = next((s["url"] for s in info.get("socials", []) if s.get("type") == "twitter"), "")
        web = next((w["url"] for w in info.get("websites", [])), "")
        gt = ((await http.get(f"{GT}/tokens/{ca}/info", timeout=15)).json().get("data") or {}).get("attributes") or {}   # fehlt bei neuen Coins manchmal
        # Website/X stehen oft nur in den Pump.fun-Metadaten (GeckoTerminal), nicht im DexScreener-Profil
        if not web:
            web = next((w_ for w_ in (gt.get("websites") or []) if w_), "")
        if not x and gt.get("twitter_handle") and gt["twitter_handle"].lower() not in ("search", "home", "i"):
            x = f"https://x.com/{gt['twitter_handle']}"
        holders = await halterzahl(http, ca, gt)
        top10 = float(((gt.get("holders") or {}).get("distribution_percentage") or {}).get("top_10") or 100)   # nur zur Anzeige: GT zählt Pools mit (SOLC: 92-100 %)
        rang, anzahl = await fuehrender(http, name)
    except Exception as e:
        print(f"[welle] Projekt-Prüfung fehlgeschlagen {name}: {type(e).__name__}", flush=True)
        return False
    if not (x or echte_website(web)):   # die Halterzahl ist kein Ausschlussgrund mehr (Amen 27.12.)
        print(f"[welle] junges Projekt nicht gemeldet: {name} X={bool(x)} Web={echte_website(web)} Holder={holders} Top10={top10:.0f} {ca}", flush=True)
        return False
    if anzahl > 1 and rang and rang[0][1]["baseToken"]["address"] != ca:
        print(f"[welle] {name}: nicht der führende Coin dieses Namens, nicht gemeldet", flush=True)
        return False
    h_rot, h_info = await holder_pruefen(http, ca)   # Top 10 ohne den grössten Eintrag (Pool/Kurve), statt GT-Wert mit Pools
    if h_rot and not await projekt_frei(http, ca):
        print(f"[welle] junges Projekt, Holder rot, nicht gemeldet: {name} {h_rot} {ca}", flush=True)
        return False
    cl = await cluster_pruefen(http, ca)
    ktag = (await tag_von(http, ca))[0]
    pc = b.get("priceChange") or {}
    await push(http, f"{ktag} Projekt{' (wieder im Fokus)' if alter_h >= MIN_ALTER_H else ''}: {name}",
               f"{ca}\nMC {fdv/1000:,.0f}K $, Volumen 1 h {vol/1000:,.0f}K $, 1h {pc.get('h1', '?')} %, Pool-Alter {alter_h:.0f} h\n"
               f"X: {x}\nWebsite: {web}\nHolder: {f'{holders:,}' if holders else 'Zahl unbekannt'}, Top 10 {f'{top10:.0f} %' if gt.get('holders') else 'unbekannt'}"
               f"\nUNSICHER: junges Projekt mit Website und X-Konto; Anlass/Echtheit nicht geprüft{chr(10) + 'HINWEIS ' + '; '.join(h_rot) if h_rot else ''}{chr(10) + cl if cl else ''}", ca)
    return True


async def pruefe_coin(http, ca: str, name: str, vol: float, fdv: float, alter_h: float, pool: str = ""):
    if alter_h < MIN_ALTER_H:
        await projekt_jung(http, ca, name, vol, fdv, alter_h)
        return
    if vol < MIN_VOL_1H:
        return
    # Älteres Projekt (jede Plattform), das wieder Aufmerksamkeit bekommt: Website + X + viele Holder reichen, kein ATH-Fall nötig (Amen)
    if await projekt_jung(http, ca, name, vol, fdv, alter_h, min_vol=MIN_VOL_1H):
        return
    try:
        d = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
        b = max(d, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)) if d else {}
        info = b.get("info") or {}
        x = next((s["url"] for s in info.get("socials", []) if s.get("type") == "twitter"), "")
        web = next((w["url"] for w in info.get("websites", [])), "")
    except Exception:
        return
    # Aufmerksamkeits-Sprung: Volumen dieser Stunde mindestens das 3-Fache des Stundenschnitts der 23 Stunden davor (Amen: jeder ältere Coin, Meme oder Projekt)
    v24 = float((b.get("volume") or {}).get("h24") or 0)
    schnitt = max(v24 - vol, 0) / 23
    if schnitt and vol < 3 * schnitt:
        print(f"[welle] kein Sprung (Volumen {vol:,.0f} vs Schnitt {schnitt:,.0f}/h), nicht gemeldet: {name} {ca}", flush=True)
        return
    # Echter Coin statt Kopie: bei gleichnamigen Coins nur der führende (Marktwert ohne X-Konto gedeckelt)
    try:
        from narrativ.race import fuehrender
        rang, anzahl = await fuehrender(http, name)
        if anzahl > 1 and rang and rang[0][1]["baseToken"]["address"] != ca and not x:
            print(f"[welle] {name}: Kopie-Verdacht (nicht der führende Coin), nicht gemeldet", flush=True)
            return
    except Exception:
        pass
    fall = bool(pool) and await revival(http, pool)
    h_rot, h_info = await holder_pruefen(http, ca)
    if h_rot:
        print(f"[welle] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
        return
    cl = await cluster_pruefen(http, ca)
    pc = b.get("priceChange") or {}
    await push(http, f"[REVIVAL] Welle: {name}",
               f"{ca}\nMC {fdv/1000:,.0f}K $, Volumen 1 h {vol/1000:,.0f}K $, 1h {pc.get('h1', '?')} %, 24h {pc.get('h24', '?')} %, "
               f"Pool-Alter {alter_h:.0f} h\nX: {x or '-'}\nWebsite: {web or '-'}\nHolder: {h_info}"
               f"\nUNSICHER: älterer Coin{' (ATH und Fall)' if fall else ''}, plötzlich viel mehr Volumen; Anlass nicht geprüft{chr(10) + cl if cl else ''}", ca)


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
                        asyncio.create_task(pruefe_coin(http, ca, (at["name"] or "?").split(" / ")[0], vol, fdv, (now - t) / 3600, at.get("address", "")))
            except Exception as e:
                print(f"[welle] Fehler {type(e).__name__} {e}", flush=True)
            await asyncio.sleep(60)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
