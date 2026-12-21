"""Projekt-Radar: findet junge Coins mit echtem Produkt-Auftritt, die gerade Aufmerksamkeit bekommen.
Quelle: GeckoTerminal (trending + neue Pools, Token-Info mit Website, X-Handle, Beschreibung, Mint/Freeze, Dev-Anteil).
Kein Kauf, kein Verkauf. Meldung per ntfy (NTFY_TOPIC).

  python -m narrativ.radar --dauer 300
"""
from __future__ import annotations

import argparse
import asyncio
import calendar
import json
import os
import time

import httpx

from narrativ.core import kategorie
from narrativ.scanner import push, push_ca
from narrativ.xcheck import pruefe

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
GRUPPEN: dict = {}
WARTE: dict = {}
SEEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "radar_gesehen.json")


def to_meta(attr: dict) -> dict:
    webs = [w for w in (attr.get("websites") or []) if w]
    tw = attr.get("twitter_handle")
    return {"website": webs[0] if webs else "", "twitter": f"https://x.com/{tw}" if tw else "",
            "description": attr.get("description") or ""}


def bewerte(pool: dict, info: dict, max_alter_min: float, min_mcap: float, now: float, max_mcap: float = 0) -> dict | None:
    """None = uninteressant. Sonst Dict mit Kategorie, roten Signalen, fehlenden Daten."""
    pa = pool["attributes"]
    try:
        created = calendar.timegm(time.strptime(pa["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
    except (KeyError, ValueError):
        return None
    alter = (now - created) / 60
    mcap = float(pa.get("market_cap_usd") or pa.get("fdv_usd") or 0)
    if alter > max_alter_min or mcap < min_mcap or (max_mcap and mcap > max_mcap):
        return None
    meta = to_meta(info)
    kat = kategorie(meta)
    rot, fehlt = [], ["Insiders/Bundler", "Alter/Umbenennung des X-Kontos", "bubblemaps/zachxbt", "Snipers"]
    if info.get("mint_authority") not in ("no", None):
        rot.append("Mint-Recht nicht entzogen")
    if info.get("freeze_authority") not in ("no", None):
        rot.append("Freeze-Recht nicht entzogen")
    if info.get("is_honeypot") == "yes":
        rot.append("Honeypot")
    try:
        dev = float(info.get("developer_holding_percentage"))
        if dev >= 5:
            rot.append(f"Dev {dev:.1f} % (max 5 %)")
    except (TypeError, ValueError):
        fehlt.append("Dev-Anteil")
    h = (info.get("holders") or {}).get("distribution_percentage")
    if h and h.get("top_10") is not None:
        if float(h["top_10"]) >= 30:
            rot.append(f"Top 10 {float(h['top_10']):.0f} % (max 30 %)")
    else:
        fehlt.append("Top 10")
    if not meta["twitter"]:
        rot.append("kein X-Account hinterlegt")
    sym = (info.get("symbol") or "").lower()
    handle_passt = bool(meta["twitter"]) and len(sym) >= 3 and sym in meta["twitter"].lower()
    return {"created": created, "xkey": x_key(info.get("twitter_handle") or ""), "kat": kat, "rot": rot, "fehlt": fehlt, "mcap": mcap, "alter": alter, "meta": meta,
            "handle_passt": handle_passt, "urteil": "NEIN" if rot else "UNKLAR"}


def x_key(link: str) -> str:
    """Schlüssel für «gleicher X-Auftritt»: Post-ID, sonst Handle."""
    import re
    m = re.search(r"status/(\d+)", link or "")
    if m:
        return "post:" + m.group(1)
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", link or "")
    if m and m.group(1).lower() not in {"i", "home", "search", "share", "intent"}:
        return "acc:" + m.group(1).lower()
    h = re.sub(r"[^A-Za-z0-9_].*", "", (link or "").replace("https://", ""))
    return "acc:" + h.lower() if h else ""


def original_oder_kopie(ca: str, created: float, key: str, gruppen: dict) -> tuple[bool, int]:
    """Trägt den Coin ein. Original = frühester Coin mit demselben X-Auftritt. Gibt (ist_original, Anzahl Kopien) zurück."""
    if not key:
        return False, 0
    lst = gruppen.setdefault(key, {})
    lst[ca] = created
    erster = min(lst, key=lst.get)
    return erster == ca, len(lst) - 1


def text(ca: str, info: dict, b: dict) -> str:
    m = b["meta"]
    return (f"{info.get('name')} ({info.get('symbol')})\nCA:\n{ca}\n"
            f"Original-Prüfung: {'ERSTER Coin mit diesem X-Auftritt' if b.get('original') else 'kein Original erkennbar'}"
            f"{', ' + str(b['kopien']) + ' Kopie(n) gesehen' if b.get('kopien') else ''}\n"
            f"Kategorie: {b['kat']}{' (X-Handle passt zum Namen)' if b['handle_passt'] else ''}\n"
            f"Alter {b['alter']:.0f} Min, Marktwert {b['mcap']:,.0f} $\n"
            f"Website: {m['website'] or '-'}  X: {m['twitter'] or '-'}\n"
            f"Beschreibung: {m['description'][:160] or '-'}\n"
            f"X-Prüfung: {'; '.join(b.get('xinfo', ['nicht geprüft (Coin hatte schon rote Signale)']))}\n"
            f"Urteil: {b['urteil']}\nRote Signale: {', '.join(b['rot']) or 'keine'}\n"
            f"Fehlende Daten: {', '.join(b['fehlt'])}\n"
            f"Ob das Produkt live ist und ob der X-Account echt, alt und gross ist, prüfst du von Hand (X-Alter und Follower kann ich ohne bezahlte API nicht lesen). Kein Kaufsignal.")


async def hole(http, url: str):
    """GET mit Pause gegen das Limit von GeckoTerminal (ca. 30 Abfragen pro Minute)."""
    for versuch in range(3):
        r = await http.get(url, timeout=15)
        if r.status_code != 429:
            await asyncio.sleep(2.5)
            return r.json()
        await asyncio.sleep(20)
    raise RuntimeError("Limit erreicht")


async def runde(http, gesehen: dict, a):
    now = time.time()
    pools = {}
    for url in (f"{GT}/trending_pools?duration=1h&include=base_token", f"{GT}/new_pools?include=base_token"):
        try:
            for p in (await hole(http, url)).get("data", []):
                pools[p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]] = p
        except Exception as e:
            print(f"[radar] {e}")
    for ca, p in pools.items():
        if ca in gesehen:
            continue
        try:
            info = (await hole(http, f"{GT}/tokens/{ca}/info"))["data"]["attributes"]
        except Exception:
            continue
        b = bewerte(p, info, a.max_alter, a.min_mcap, now, a.max_mcap)
        gesehen[ca] = now
        if b:
            ist_orig, kopien = original_oder_kopie(ca, b["created"], b["xkey"], GRUPPEN)
            b["original"], b["kopien"] = ist_orig, kopien
            if kopien and not ist_orig:
                b["rot"].append("Kopie: ein früherer Coin nutzt denselben X-Auftritt")
                b["urteil"] = "NEIN"
        if b and (b["kat"] == "Projekt" or a.auch_memes or (a.originale and b.get("original") and b["xkey"])):
            if not b["rot"]:   # X kostet Geld: nur für Coins, die alle anderen Filter bestanden haben
                x = await pruefe(http, ca, info.get("twitter_handle") or "", alter_min=b["alter"])
                b["xinfo"] = x["info"]
                b["rot"] += x["rot"]
                b["x_ok"] = x["ok"]
                b["x_offen"] = not x["ok"] and not x["rot"]   # X nicht prüfbar (Guthaben/Limit): trotzdem melden, mit Hinweis
                b["x_warn"] = any("WARNUNG" in i for i in x["info"])
                if x["rot"]:
                    b["urteil"] = "NEIN"
                if b["x_warn"] and WARTE.get(ca, 0) < 4:   # später nochmal prüfen, Konto postet die CA vielleicht noch
                    WARTE[ca] = WARTE.get(ca, 0) + 1
                    gesehen.pop(ca, None)
            # Aufs Handy nur, was wirklich passt: keine roten Signale, X erfolgreich geprüft, keine offene Warnung
            if not b["rot"] and (b.get("x_ok") or b.get("x_offen")) and not b.get("x_warn"):
                await push(http, f"Radar-Treffer: {info.get('name')}", text(ca, info, b), ca)
                await push_ca(http, ca)
            else:
                print(f"[radar] nicht gemeldet: {info.get('name')} {ca} rot={b['rot']} x_ok={b.get('x_ok')}", flush=True)
    json.dump(gesehen, open(SEEN, "w"))


async def main_async(a):
    gesehen = json.load(open(SEEN)) if os.path.exists(SEEN) else {}
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        while True:
            await runde(http, gesehen, a)
            if end and time.time() > end:
                return
            await asyncio.sleep(a.intervall)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--intervall", type=int, default=120)
    ap.add_argument("--max-alter", type=float, default=90, help="Minuten seit Pool-Start")
    ap.add_argument("--min-mcap", type=float, default=10_000)
    ap.add_argument("--max-mcap", type=float, default=0, help="obere Grenze Marktwert in $ (0 = keine)")
    ap.add_argument("--originale", action="store_true", help="auch Memes melden, die als ERSTER Coin zu einem X-Konto/Post gehören")
    ap.add_argument("--auch-memes", action="store_true")
    a = ap.parse_args()
    try:
        asyncio.run(main_async(a))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
