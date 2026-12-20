"""Tägliche Selbstprüfung des Radars (kauft/verkauft nie).
1) Jede Meldung aus daten/radar_alarme.jsonl wird nach 1 h und 24 h bewertet (Preis zum Zeitpunkt aus GeckoTerminal-Kerzen).
   Treffer = >= +25 %, Fehlalarm = <= -30 %, dazwischen neutral.
2) Verpasste Gewinner: Coins der letzten 24 h mit >= 100K $ MC (GeckoTerminal trending 24 h), die nie gemeldet wurden, mit dem Grund.
3) Schwellen des Momentum-Melders werden innerhalb fester Grenzen (params.GRENZEN) angepasst und in daten/params_log.md geloggt.
4) Kurze ntfy-Zusammenfassung an Amen.
  NTFY_TOPIC=... python -m narrativ.selbst"""
from __future__ import annotations

import asyncio
import calendar
import json
import os
import time
from collections import Counter, defaultdict

import httpx

from narrativ.params import GRENZEN, PFAD, lade

DAT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "daten")
ALARME, BEW, PLOG = (os.path.join(DAT, n) for n in ("radar_alarme.jsonl", "bewertung.json", "params_log.md"))
GT = "https://api.geckoterminal.com/api/v2/networks/solana"
DS = "https://api.dexscreener.com"
TREFFER, FEHL = 0.25, -0.30


def klasse(change: float | None) -> str:
    if change is None:
        return "keine Daten"
    return "Treffer" if change >= TREFFER else "Fehlalarm" if change <= FEHL else "neutral"


def art(titel: str) -> str:
    for k in ("Kopie-Welle", "Welle", "Revival", "auf Kurve", "Momentum", "Meme", "Projekt", "Call"):
        if k in titel:
            return "Welle" if k == "Revival" else "Momentum" if k == "auf Kurve" else k
    return "Sonstige"


async def _get(http, url, tries=3):
    for i in range(tries):
        r = await http.get(url, timeout=20)
        if r.status_code == 429:
            await asyncio.sleep(10 * (i + 1))
            continue
        await asyncio.sleep(2.2)
        return r.json() if r.status_code == 200 else None
    return None


async def pool_von(http, ca: str) -> str | None:
    j = await _get(http, f"{GT}/tokens/{ca}/pools")
    d = (j or {}).get("data") or []
    return d[0]["attributes"]["address"] if d else None


async def preis_bei(http, pool: str, ts: float) -> float | None:
    j = await _get(http, f"{GT}/pools/{pool}/ohlcv/minute?aggregate=15&before_timestamp={int(ts) + 900}&limit=1")
    try:
        k = j["data"]["attributes"]["ohlcv_list"][0]
        return float(k[4])
    except (TypeError, KeyError, IndexError):
        return None


async def bewerte_alarme(http, alarme: list, bew: dict, jetzt: float):
    pools: dict[str, str | None] = {}
    for a in alarme:
        key = f"{a['ca']}:{a['t']}"
        b = bew.setdefault(key, {"titel": a["titel"], "t": a["t"], "ca": a["ca"]})
        for tag, dt in (("h1", 3600), ("h24", 86400)):
            if tag in b or jetzt < a["t"] + dt + 900:
                continue
            if a["ca"] not in pools:
                pools[a["ca"]] = await pool_von(http, a["ca"])
            pool = pools[a["ca"]]
            p0 = a.get("preis") or (await preis_bei(http, pool, a["t"]) if pool else None)
            p1 = await preis_bei(http, pool, a["t"] + dt) if pool else None
            b[tag] = (p1 / p0 - 1) if p0 and p1 else None


async def verpasste(http, gemeldet: set[str], jetzt: float) -> list[dict]:
    out = []
    for page in (1, 2, 3):
        j = await _get(http, f"{GT}/trending_pools?duration=24h&page={page}")
        for p in (j or {}).get("data", []):
            at = p["attributes"]
            ca = (p["relationships"]["base_token"]["data"]["id"] or "").replace("solana_", "")
            fdv = float(at.get("fdv_usd") or 0)
            t = calendar.timegm(time.strptime(at["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
            if ca in gemeldet or fdv < 100_000 or jetzt - t > 86400 or any(o["ca"] == ca for o in out):
                continue
            pump = ca.endswith("pump")
            d = await _get(http, f"{DS}/tokens/v1/solana/{ca}")
            info = (max(d, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)).get("info") or {}) if d else {}
            x = any(s.get("type") == "twitter" for s in info.get("socials", []))
            grund = ("nicht von Pump.fun gestartet" if not pump else "kein X-Link/Profil bei DexScreener" if not x
                     else "Filter-Schwelle (Post-Likes, Momentum oder Holder)")
            out.append({"ca": ca, "name": (at["name"] or "?").split(" / ")[0], "mc": fdv, "grund": grund})
    return out


def passe_an(bew: dict, verp: list[dict]) -> list[str]:
    """Momentum-Schwellen anpassen (nur Momentum, nur in GRENZEN). Gibt Änderungsprotokoll zurück."""
    m = [b for b in bew.values() if art(b["titel"]) == "Momentum" and "h1" in b and b["h1"] is not None]
    log, p = [], lade()
    if len(m) >= 5:
        fehl = sum(klasse(b["h1"]) == "Fehlalarm" for b in m) / len(m)
        if fehl >= 0.6:
            for k in ("momentum_min_kaeufe_5m", "momentum_min_vol_5m"):
                neu = min(GRENZEN[k][2], p[k] + GRENZEN[k][3])
                if neu != p[k]:
                    log.append(f"{k}: {p[k]} -> {neu} (Fehlalarm-Anteil {fehl:.0%} bei {len(m)} Momentum-Meldungen)")
                    p[k] = neu
        elif fehl <= 0.3 and sum(v["grund"].startswith("Filter-Schwelle") for v in verp) >= 3:
            for k in ("momentum_min_kaeufe_5m", "momentum_min_vol_5m"):
                neu = max(GRENZEN[k][1], p[k] - GRENZEN[k][3])
                if neu != p[k]:
                    log.append(f"{k}: {p[k]} -> {neu} (Fehlalarm-Anteil {fehl:.0%}, aber {sum(v['grund'].startswith('Filter') for v in verp)} verpasste Gewinner)")
                    p[k] = neu
    if log:
        json.dump(p, open(PFAD, "w"))
        with open(PLOG, "a") as f:
            f.write(f"## {time.strftime('%Y-%m-%d', time.gmtime())}\n" + "".join(f"- {l}\n" for l in log))
    return log


def bericht(bew: dict, verp: list[dict], aend: list[str], jetzt: float) -> str:
    neu = [b for b in bew.values() if jetzt - b["t"] < 2 * 86400]
    z = defaultdict(Counter)
    for b in neu:
        for tag in ("h1", "h24"):
            if tag in b:
                z[tag][klasse(b[tag])] += 1
    zeilen = []
    for tag, n in (("h1", "nach 1 h"), ("h24", "nach 24 h")):
        c = z[tag]
        zeilen.append(f"Meldungen {n}: {c['Treffer']} Treffer, {c['Fehlalarm']} Fehlalarme, {c['neutral']} neutral, {c['keine Daten']} ohne Daten")
    heute = sum(klasse(b.get("h1")) == "Treffer" for b in bew.values() if jetzt - b["t"] < 86400)
    zeilen.append(f"Ziel: 4-5 gute frische Coins pro Tag. Letzte 24 h: {heute} Treffer (nach 1 h)")
    grund = Counter(v["grund"] for v in verp)
    zeilen.append(f"Verpasst (>=100K MC, nie gemeldet): {len(verp)}" + ("".join(f"\n- {n}x {g}" for g, n in grund.most_common(3))))
    top = sorted(verp, key=lambda v: -v["mc"])[:3]
    if top:
        zeilen.append("Grösste verpasste: " + ", ".join(f"{v['name']} {v['mc']/1000:,.0f}K" for v in top))
    zeilen.append("Geändert: " + ("; ".join(aend) if aend else "nichts"))
    zeilen.append("Keine Kaufempfehlung.")
    return "\n".join(zeilen)


async def main_async():
    jetzt = time.time()
    alarme = []
    if os.path.exists(ALARME):
        alarme = [json.loads(l) for l in open(ALARME) if l.strip()]
    bew = json.load(open(BEW)) if os.path.exists(BEW) else {}
    async with httpx.AsyncClient() as http:
        await bewerte_alarme(http, [a for a in alarme if jetzt - a["t"] < 3 * 86400], bew, jetzt)
        verp = await verpasste(http, {a["ca"] for a in alarme}, jetzt)
        aend = passe_an(bew, verp)
        text = bericht(bew, verp, aend, jetzt)
        print(text)
        json.dump(bew, open(BEW, "w"))
        topic = os.environ.get("NTFY_TOPIC")
        if topic:
            await http.post(f"https://ntfy.sh/{topic}", content=text.encode(), headers={"Title": "Radar Tagesbericht"})


if __name__ == "__main__":
    asyncio.run(main_async())
