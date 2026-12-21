"""Kopie-Rennen: starten >=5 Coins mit gleichem Namen innerhalb von 15 Min, steckt meist ein viraler Post/Video dahinter.
Nach ~3 Min wird der führende Coin (höchstes Volumen/MC) gesucht, sein X-Post (Likes, Alter) und YouTube-Link geprüft,
und er wird einmal gemeldet: «Kopie-Rennen, führend». Kauft/verkauft nie."""
from __future__ import annotations

import re
import time
from collections import defaultdict, deque

from narrativ.holdercheck import pruefe as holder_pruefen
from narrativ.profile import post_likes
from narrativ.scanner import push, push_ca

DS = "https://api.dexscreener.com"
FENSTER, MIN_ANZAHL, WARTE = 900, 5, 150


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


class Rennen:
    def __init__(self):
        self.launches: dict[str, deque] = defaultdict(deque)
        self.gemeldet: set[str] = set()

    def sehe(self, name: str, now: float | None = None) -> str | None:
        """Gibt den normierten Namen zurück, wenn jetzt das 5. Mal in 10 Min erreicht ist (nur einmal pro Name)."""
        now = now or time.time()
        n = norm(name)
        if len(n) < 3 or n in self.gemeldet:
            return None
        q = self.launches[n]
        q.append(now)
        while q and now - q[0] > FENSTER:
            q.popleft()
        if len(q) >= MIN_ANZAHL:
            self.gemeldet.add(n)
            return n
        return None


async def fuehrender(http, name: str):
    """Bestes Solana-Paar mit diesem Namen aus den letzten 3 Std: nach Volumen/MC."""
    pairs = (await http.get(f"{DS}/latest/dex/search?q={name}", timeout=15)).json().get("pairs", [])
    now = time.time() * 1000
    best = {}
    for p in pairs:
        if p.get("chainId") != "solana" or norm(p["baseToken"]["name"]) != norm(name) and norm(p["baseToken"]["symbol"]) != norm(name):
            continue
        if now - (p.get("pairCreatedAt") or 0) > 3 * 3600_000:
            continue
        ca = p["baseToken"]["address"]
        score = p.get("marketCap") or 0   # Volumen ist leicht aufzublasen, deshalb zählt der Marktwert
        if any(x.get("type") == "twitter" for x in (p.get("info") or {}).get("socials", [])):
            score *= 1.6   # Coin mit X-Link vor gleich grossem Coin ohne Beleg
        else:
            score = min(score, 50_000) * 0.5   # ohne X-Konto zählt der Marktwert nur gedeckelt (Fake-Preise mit Mio-MC)
        if ca not in best or score > best[ca][0]:
            best[ca] = (score, p)
    return sorted(best.values(), key=lambda x: -x[0]), len(best)


def fuehrer_problem(rang: list) -> str:
    """'' wenn der Erste klar der echte ist, sonst der Grund, warum NICHT gemeldet wird (lieber keiner als der falsche)."""
    if not rang:
        return "keine Coins gefunden"
    p = rang[0][1]
    info = p.get("info") or {}
    if not any(x.get("type") == "twitter" for x in info.get("socials", [])):
        return "kein X-Link auf dem führenden Coin (Namens-Wellen ohne Beleg sind meist Bots)"
    if len(rang) >= 2 and rang[0][0] < 2 * rang[1][0]:
        return "kein klarer Führender (der zweite Coin ist weniger als doppelt so schwach)"
    mc = float(p.get("marketCap") or 0)
    liq = float((p.get("liquidity") or {}).get("usd") or 0)
    if mc and liq < 0.10 * mc:
        return f"Liquidität {liq:,.0f} $ unter 10 % der Market Cap {mc:,.0f} $ (Fake-Preis möglich)"
    return ""


async def melde(http, name: str, anzeige: str):
    import asyncio
    await asyncio.sleep(WARTE)
    rang, anzahl = await fuehrender(http, anzeige)
    if not rang:
        return
    grund = fuehrer_problem(rang)
    if grund:
        print(f"[race] «{anzeige}»: nicht gemeldet, {grund}", flush=True)
        return
    p = rang[0][1]
    ca = p["baseToken"]["address"]
    info = p.get("info") or {}
    tw = next((s["url"] for s in info.get("socials", []) if s.get("type") == "twitter"), "")
    yt = next((w["url"] for w in info.get("websites", []) if "youtu" in w["url"]), "")
    pl = await post_likes(http, tw) if tw else None
    mc = p.get("marketCap") or 0
    # Mindestbasis gegen Spam-Namen: belegter X-Ursprung oder grosser Marktwert (>=100K $)
    if not (pl or tw) and mc < 10000:
        print(f"[race] «{anzeige}»: Führender {ca} ohne X-Link und nur {mc:,.0f} $ MC, nicht gemeldet", flush=True)
        return
    h_rot, h_info = await holder_pruefen(http, ca)
    if h_rot:
        print(f"[race] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
        return
    from narrativ.holdercheck import cluster as cluster_pruefen
    from narrativ.kurve import tag_von
    ktag = (await tag_von(http, ca))[0]
    web = next((w["url"] for w in info.get("websites", [])), "")
    zeilen = [tw or "(kein X-Link auf dem Coin)", ca, f"Website: {web or '-'}", f"Holder: {h_info}"]
    cl = await cluster_pruefen(http, ca)
    zeilen.append(f"Kopie-Rennen, führend: {anzahl} Coins «{anzeige}» in 15 Min. MC {(p.get('marketCap') or 0)/1000:,.1f}K $, "
                  f"Volumen 1 h {(p.get('volume') or {}).get('h1', 0)/1000:,.0f}K $")
    if pl:
        zeilen.append(f"Ursprungspost: @{pl[1]} mit {pl[0]} Likes (72-Std-Grenze erfüllt)")
    elif tw:
        zeilen.append("X-Post nicht lesbar oder älter als 72 Std")
    if yt:
        try:
            o = (await http.get("https://www.youtube.com/oembed", params={"url": yt, "format": "json"}, timeout=10)).json()
            zeilen.append(f"YouTube: «{o.get('title')}» von {o.get('author_name')} {yt}")
        except Exception:
            zeilen.append(f"YouTube-Link: {yt}")
    zeilen.append("UNSICHER: viele Coins mit gleichem Namen = Thema ist gerade heiss; der Führende ist der mit X-Konto/Website/MC, nicht automatisch der echte" + (chr(10) + cl if cl else ""))
    await push(http, f"{ktag} Kopie-Welle: {anzeige}", "\n".join(zeilen), ca)
    await push_ca(http, ca)
