"""Projekt-Radar: meldet neue Pump.fun-Coins mit einem echten Projekt so früh wie möglich, meistens noch vor der Migration (Amen, 27.12.).
Zuerst zählt das Projekt: eigene Website, die etwas erklärt, und ein eigenes X-Konto, das zum Namen passt. Halterzahl und Bundler sind kein
Ausschlussgrund, Bundler stehen als Hinweis in der Meldung. Raus fliegt nur klarer Scam (Dev-Anteil, Startkauf aus einer Hand, Serien-Dev, Kopie).
Jede Ablehnung steht mit Grund und CA im Log. Kauft/verkauft nie.
  NTFY_TOPIC=... HELIUS_API_KEY=... python -m narrativ.projekte --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import html
import os
import re
import time
from datetime import datetime
from urllib.parse import urlparse

import httpx

from narrativ.holdercheck import bubblemap_link, wallet_check
from narrativ.papiertest import Netz, _bewegung
from narrativ.profile import handle_von
from narrativ.scanner import push
from narrativ.vertrauen import konto_ok, profil

GEMS = "https://datapi.jup.ag/v1/pools/gems"
SUCHE = "https://lite-api.jup.ag/tokens/v2/search"

# Schwellen aus allen Pump.fun-Starts vom 26.12. 00:25 bis 27.12. 00:15 (1.624 Coins mit eigener Domain und eigenem X-Konto von höchstens 2-mal aktiven Devs),
# Kauf bei der Marke, Verkauf bei der Migration oder bei -35 %, 6 % Kosten, höchstens 6 Min nach dem Start:
#   ab  8.000 $: 72 am Tag, 14 von 72 im Plus, Schnitt  +2 % (Unsicherheit -26 bis +33 %), Median -41 %
#   ab 12.500 $: 29 am Tag, 12 von 28 im Plus, Schnitt +17 % (Unsicherheit -18 bis +52 %), Median -41 %, ohne die besten 2 noch +2 %
# Regeln und Zahlen stammen aus denselben 24 Stunden, ein unabhängiger Test fehlt noch (in den November-Aufnahmen passt nur 1 Coin). Kein Beweis.
MIN_MC = float(os.environ.get("PROJEKT_MIN_MC") or 12_500)
MAX_ALTER_MIN = 6
BESTAETIGT_S = 12          # so lange muss die Marke halten, ein einzelner Ausschlag zählt nicht
# Scam-Grenze (gleiche Daten): Ab 12.500 $ brachten die damit aussortierten Coins im Schnitt -44 % (8 Trades), ab 8.000 $ -45 % (20 Trades), keiner lief 5x.
MAX_DEV = 0.08
MAX_DEV_GRUPPE = 0.20      # Dev und Wallets, die er bezahlt hat, zusammen
MAX_START = 0.70
MAX_DEV_COINS = 2
MIN_ERKLAERUNG = 40        # Zeichen, die die Website über das Projekt sagen muss

FREMDE_SEITE = re.compile(
    r"(^|\.)(x|twitter|t|telegram|instagram|tiktok|youtube|youtu|facebook|fb|reddit|threads|twitch|kick|linktr|github|gitlab|medium|substack|wikipedia|"
    r"fandom|knowyourmeme|tenor|giphy|imgur|pinterest|google|goo|bit|tinyurl|pump|dexscreener|dextools|solscan|birdeye|axiom|jup|raydium|discord|spotify|"
    r"soundcloud|amazon|ebay|etsy|gofundme|change|archive|ycombinator|arxiv|biorxiv|nytimes|cnn|bbc|forbes|yahoo|apple|steampowered|roblox|openai|chatgpt|"
    r"claude|anthropic|nasa|bags|bonk|letsbonk|truthsocial|bsky|weibo|bilibili|douyin|snapchat|quora|imdb|netflix|suno|polymarket|kalshi|coinmarketcap|"
    r"coingecko|binance|coinbase|notion|carrd|4plebs|4chan)\.[a-z.]{2,6}$")
BAUKASTEN = {"vercel", "netlify", "pages", "replit", "lovable", "web", "framer", "github"}


# ---------- Regeln (ohne Netz) ----------

def domain(url: str) -> str:
    try:
        return re.sub(r"^www\.", "", (urlparse(url if "//" in url else "https://" + url).hostname or "").lower())
    except ValueError:
        return ""


def _norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def eigenes_projekt(asset: dict) -> bool:
    """Eigene Domain und ein X-Konto, das zur Domain oder zum Namen passt. Links auf fremde Seiten (Nachrichten, GitHub, YouTube) zählen nicht."""
    d, x = domain(asset.get("website") or ""), _norm(handle_von(asset.get("twitter") or ""))
    if not d or not x or FREMDE_SEITE.search(d):
        return False
    teile = d.split(".")
    seite = _norm(teile[0] if len(teile) > 2 and teile[-2] in BAUKASTEN else teile[-2] if len(teile) > 1 else d)

    def nah(a: str, b: str) -> bool:
        return len(a) >= 3 and len(b) >= 3 and (a in b or b in a or (len(a) >= 5 and a[:5] == b[:5]))
    return nah(seite, x) or any(nah(n, x) and nah(n, seite) for n in (_norm(asset.get("symbol")), _norm(asset.get("name"))))


def start_analyse(txs: list[dict], ca: str, dev: str | None) -> tuple[float, float]:
    """(Startkauf aller Wallets, davon Dev) als Anteil am Supply, aus den ersten 5 Slots (rund 2 Sekunden). txs = älteste zuerst."""
    if not txs:
        return 0.0, 0.0
    erste = _bewegung(txs[0], ca)      # hier wird der ganze Supply geprägt, den grössten Teil bekommt die Kurve
    kurve = max(erste, key=lambda o: erste[o]) if erste else None
    w: dict[str, float] = {}
    for tx in txs:
        if tx["slot"] > txs[0]["slot"] + 4:
            break
        for o, v in _bewegung(tx, ca).items():
            if o != kurve and v > 0:
                w[o] = w.get(o, 0) + v
    return sum(w.values()), w.get(dev, 0.0)


def dev_gruppe(holders: list[dict], dev: str | None, supply: float) -> float:
    """Anteil der Wallets, die ihr erstes Geld direkt vom Dev bekommen haben (Jupiter, Top 100). Pools zählen nicht."""
    if not dev or not supply:
        return 0.0
    return sum(float(h.get("amount") or 0) for h in holders
               if not h.get("tags") and h.get("address") != dev and (h.get("addressInfo") or {}).get("fundingAddress") == dev) / supply


def scam_grund(m: dict) -> str:
    """'' = kein klarer Scam. m: dev_coins, start, dev_kauf, dev_haelt, dev_gruppe (Anteile 0..1, None = nicht lesbar)."""
    if (m.get("dev_coins") or 0) > MAX_DEV_COINS:
        return f"Serien-Dev: hat schon {m['dev_coins']} Coins gestartet"
    dev = max(m.get("dev_kauf") or 0, m.get("dev_haelt") or 0)
    if dev >= MAX_DEV:
        return f"Dev hatte {dev:.0%} des Supplys (Grenze {MAX_DEV:.0%})"
    if (m.get("dev_haelt") or 0) + (m.get("dev_gruppe") or 0) >= MAX_DEV_GRUPPE:
        return f"Dev und von ihm bezahlte Wallets halten {(m.get('dev_haelt') or 0) + m['dev_gruppe']:.0%} (Grenze {MAX_DEV_GRUPPE:.0%})"
    if (m.get("start") or 0) >= MAX_START:
        return f"{m['start']:.0%} des Supplys in den ersten 2 Sekunden gekauft (Grenze {MAX_START:.0%})"
    return ""


def erklaerung(seite: str) -> str:
    """Was die Website über das Projekt sagt: Beschreibung, sonst der sichtbare Text."""
    for name in ("description", "og:description", "twitter:description"):
        for tag in re.findall(r"<meta[^>]*>", seite):
            if re.search(rf"""(?:name|property)=["']{name}["']""", tag) and (t := re.search(r"""content=(?:"([^"]*)"|'([^']*)')""", tag)):
                txt = html.unescape(t.group(1) or t.group(2) or "").strip()
                if len(txt) >= MIN_ERKLAERUNG:
                    return txt
    t = re.sub(r"<(script|style|noscript)[\s\S]*?</\1>", " ", seite)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def alter_min(asset: dict, pool: dict | None = None) -> float:
    seit = (asset.get("firstPool") or {}).get("createdAt") or (pool or {}).get("createdAt")
    return (time.time() - datetime.fromisoformat(seit.replace("Z", "+00:00")).timestamp()) / 60 if seit else float("inf")


# ---------- Abfragen ----------

async def website_lesen(http: httpx.AsyncClient, url: str, ca: str) -> tuple[str, str, bool]:
    """('ok' | 'tot' | 'leer' | 'gesperrt', Erklärung, nennt die CA). gesperrt = Schutzseite lässt Programme nicht durch, das ist kein Beweis gegen das Projekt.
    Einzelne Aussetzer kommen vor (dex.market), deshalb bis zu 3 Versuche."""
    for pause in (1, 2, 0):
        r = await _website_einmal(http, url, ca)
        if r[0] != "tot" or not pause:
            break
        await asyncio.sleep(pause)
    return r


async def _website_einmal(http: httpx.AsyncClient, url: str, ca: str) -> tuple[str, str, bool]:
    try:
        async with http.stream("GET", url if "//" in url else "https://" + url, timeout=10, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as r:
            teile, n = [], 0
            async for c in r.aiter_bytes():
                teile.append(c)
                n += len(c)
                if n > 1_500_000:
                    break
        seite = b"".join(teile).decode("utf-8", "replace")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        return "tot", "", False
    if r.status_code in (401, 403, 429, 503):
        return "gesperrt", "", False
    if r.status_code >= 400:
        return "tot", "", False
    txt = erklaerung(seite)
    return ("ok" if len(txt) >= MIN_ERKLAERUNG else "leer"), txt[:220], ca in seite


def original_aus(asset: dict, treffer: list[dict]) -> str:
    """CA eines anderen Coins mit derselben Website, der grösser ist als dieser oder früher gestartet und schon migriert, sonst ''. Ein zweiter Start desselben
    Projekts zählt nicht als Kopie, solange der erste kleiner ist. Jupiters «iconReused» taugt nicht als Merkmal: So markierte Coins liefen besser als andere."""
    d, mc = domain(asset.get("website") or ""), float(asset.get("mcap") or 0)

    def start(t: dict) -> str:
        return (t.get("firstPool") or {}).get("createdAt") or "9"
    for t in treffer:
        if t.get("id") != asset["id"] and domain(t.get("website") or "") == d and (
                float(t.get("mcap") or 0) > mc or (t.get("graduatedAt") and start(t) < start(asset))):
            return t["id"]
    return ""


async def groesseres_original(http: httpx.AsyncClient, asset: dict) -> str:
    try:
        return original_aus(asset, (await http.get(SUCHE, params={"query": asset.get("symbol") or ""}, timeout=12)).json())
    except (httpx.HTTPError, ValueError, AttributeError, TypeError):
        return ""


async def dev_lesen(http: httpx.AsyncClient, ca: str, dev: str | None, supply: float) -> dict:
    """Startkauf, Dev-Kauf und heutiger Dev-Bestand (Helius, rund 11 Credits), dazu die vom Dev bezahlten Wallets (Jupiter, kostenlos)."""
    m: dict = {"start": None, "dev_kauf": None, "dev_haelt": None, "dev_gruppe": 0.0}
    try:
        n = Netz(http)
        m["start"], m["dev_kauf"] = start_analyse(await n.txs(ca, "asc", 100, status="succeeded"), ca, dev)
        if dev:
            k = await n.rpc("getTokenAccountsByOwner", [dev, {"mint": ca}, {"encoding": "jsonParsed"}])
            m["dev_haelt"] = sum(float(z["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0) for z in k["value"]) / supply
    except (RuntimeError, KeyError, TypeError, IndexError) as e:
        print(f"[projekt] Dev-Prüfung unvollständig {type(e).__name__}: {ca}", flush=True)
    try:
        r = await http.get(f"https://datapi.jup.ag/v1/holders/{ca}", timeout=12)
        m["dev_gruppe"] = dev_gruppe(r.json().get("holders") or [], dev, supply)
    except (httpx.HTTPError, ValueError, AttributeError):
        pass
    return m


async def urteil(http: httpx.AsyncClient, ca: str, asset: dict | None = None) -> tuple[bool, str, dict]:
    """(melden, Grund gegen den Coin, Angaben für die Meldung). Ohne asset werden die Daten des Coins bei Jupiter geholt."""
    if asset is None:
        try:
            asset = next(t for t in (await http.get(SUCHE, params={"query": ca}, timeout=12)).json() if t["id"] == ca)
        except (httpx.HTTPError, ValueError, StopIteration, TypeError, KeyError):
            return False, "Coin-Daten nicht lesbar", {}
    if asset.get("launchpad") != "pump.fun":
        return False, "nicht von Pump.fun", {}
    if not eigenes_projekt(asset):
        return False, "kein eigenes Projekt (Website und X-Konto gehören nicht zusammen)", {}
    a = asset.get("audit") or {}
    m = {"dev_coins": a.get("devMints")}
    if grund := scam_grund(m):
        return False, grund, m
    if original := await groesseres_original(http, asset):
        return False, f"Kopie (gleiche Website wie der grössere Coin {original})", m
    handle = handle_von(asset["twitter"])
    (stand, text, ca_drauf), dev, konto = await asyncio.gather(
        website_lesen(http, asset["website"], ca), dev_lesen(http, ca, asset.get("dev"), float(asset.get("totalSupply") or 1e9)), profil(http, handle))
    m |= dev | {"website": stand, "text": text, "ca_drauf": ca_drauf, "handle": handle, "x": konto_ok(konto)[1]}
    if grund := scam_grund(m):
        return False, grund, m
    if stand in ("tot", "leer"):
        return False, "Website nicht erreichbar" if stand == "tot" else "Website erklärt nichts", m
    if konto and konto.get("fehlt"):
        return False, f"X-Konto @{handle} existiert nicht", m
    return True, "", m


def hinweise(m: dict, bundler: list[str]) -> str:
    z = []
    if m.get("dev_kauf") is None or m.get("dev_haelt") is None:
        z.append("WARNUNG: Dev-Anteil NICHT GEPRÜFT (Abfrage ausgefallen), von Hand prüfen")
    elif m["dev_kauf"] >= 0.001 and m["dev_haelt"] < 0.5 * m["dev_kauf"]:
        z.append(f"Dev: hat {m['dev_kauf']:.1%} gekauft und schon verkauft")
    else:
        z.append(f"Dev: hält {m['dev_haelt']:.1%}")
    if m.get("start"):
        z.append(f"Startkauf in den ersten 2 Sekunden: {m['start']:.0%}")
    if bundler:
        z.append("HINWEIS " + "; ".join(bundler))
    return "\n".join(z)


async def melden(http: httpx.AsyncClient, asset: dict, mc: float, alter: float, m: dict):
    ca = asset["id"]
    try:
        bundler, _ = await asyncio.wait_for(wallet_check(http, ca, asset.get("totalSupply")), 10)
    except asyncio.TimeoutError:
        bundler = []
    migriert = bool(asset.get("graduatedAt"))
    text = (f"{ca}\nMC {mc / 1000:.1f}K $, {alter:.0f} Min nach dem Start, {'schon migriert' if migriert else 'noch vor der Migration'}\n"
            f"Projekt: {m['text'] or 'Website lässt sich nicht automatisch lesen, bitte öffnen'}\n"
            f"{'GUT: CA steht auf der Website' if m['ca_drauf'] else 'CA steht nicht direkt auf der Website'}\n"
            f"Website: {asset['website']}\nX: {asset['twitter']}\n@{m['handle']}: {m['x']}\n{hinweise(m, bundler)}\n{bubblemap_link(ca)}")
    await push(http, f"PROJEKT {'NACH' if migriert else 'VOR'} MIGRATION: {asset.get('symbol')} ({mc / 1000:.1f}K)", text, ca, geprueft=True)


# ---------- Ablauf ----------

class Radar:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http
        self.zuerst: dict[str, float] = {}    # CA -> wann die Marke zum ersten Mal überschritten war
        self.fertig: dict[str, float] = {}

    async def runde(self):
        f = {"timeframe": "24h", "launchpads": ["pump.fun"], "hasSocials": True, "minMcap": MIN_MC, "maxTokenAge": MAX_ALTER_MIN + 1}
        r = await self.http.post(GEMS, json={"recent": f, "graduated": f}, timeout=15)
        r.raise_for_status()
        pools = [p for v in r.json().values() for p in v.get("pools") or []]
        jetzt, da = time.time(), set()
        for p in pools:
            b = p["baseAsset"]
            ca, mc = b["id"], float(b.get("mcap") or 0)
            if ca in self.fertig or mc < MIN_MC or not eigenes_projekt(b):
                continue
            da.add(ca)
            seit = self.zuerst.setdefault(ca, jetzt)
            if jetzt - seit < BESTAETIGT_S:
                continue
            self.fertig[ca] = jetzt
            asyncio.create_task(self.pruefen(b, mc, alter_min(b, p)))
        for ca in set(self.zuerst) - da:      # wieder unter die Marke gefallen: von vorn zählen
            del self.zuerst[ca]
        self.fertig = {c: t for c, t in self.fertig.items() if jetzt - t < 3600}

    async def pruefen(self, b: dict, mc: float, alter: float):
        ca, name = b["id"], b.get("symbol")
        try:
            if alter > MAX_ALTER_MIN:
                grund, m = f"zu spät ({alter:.0f} Min nach dem Start)", {}
            else:
                _, grund, m = await urteil(self.http, ca, b)
            if grund.startswith("Website"):   # beim Start manchmal noch nicht oben: nach BESTAETIGT_S neu prüfen, bis der Coin zu alt ist
                self.fertig.pop(ca, None)
                self.zuerst.pop(ca, None)
            if grund:
                print(f"[projekt] nicht gemeldet: {name} ({grund}), MC {mc:,.0f} $, {alter:.1f} Min alt {ca}", flush=True)
                return
            await melden(self.http, b, mc, alter, m)
        except Exception as e:
            print(f"[projekt] Fehler {type(e).__name__} {e}: {name} {ca}", flush=True)


async def main_async(a):
    ende = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        radar, fehler = Radar(http), 0
        while not ende or time.time() < ende:
            try:
                await radar.runde()
                fehler = 0
            except (httpx.HTTPError, ValueError, KeyError, AttributeError) as e:
                fehler += 1
                if fehler in (1, 10, 100):
                    print(f"[projekt] Abfrage fehlgeschlagen ({fehler}x) {type(e).__name__} {e}", flush=True)
            await asyncio.sleep(4 + min(fehler, 10) * 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
