"""X-Vertrauen (kostenlos über fxtwitter, vxtwitter und X-Einbettung, funktioniert auch nachts): wirkt das X-Konto/der X-Post zum Coin echt und hat es genug Verbindungen?
Amen: nur Coins melden, die auf X vertrauenswürdig wirken."""
from __future__ import annotations

import asyncio
import re
import time


MIN_FOLLOWER, MIN_ALTER_TAGE, MIN_TWEETS = 100, 0, 10   # Echte Projekte starten klein (Munara 145 Follower am ersten Tag, Qavvi 242)
GROSS_FOLLOWER = 5_000      # Autor eines verlinkten Posts mit so vielen Followern gilt als vertrauenswürdig
MAX_FOLGT_QUOTE = 3.0       # folgt mehr als 3x so vielen Konten, wie Follower: Follow-Farm


def handle_orig(url: str) -> str:
    """Handle mit Gross-/Kleinschreibung (fxtwitter unterscheidet sie: lower-case liefert oft 404)."""
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", url or "")
    h = m.group(1) if m else ""
    return "" if h.lower() in {"i", "home", "search", "share", "intent"} else h


ZAHLEN_MAX_ALTER_S = 6 * 3600   # ältere Zahlen der zweiten Quelle sagen bei einem neuen Konto nichts mehr aus


def _zahlen(followers, following, tweets, joined, verifiziert, beschreibung) -> dict:
    j = time.mktime(time.strptime(joined, "%a %b %d %H:%M:%S +0000 %Y")) if joined else 0
    return {"followers": int(followers or 0), "following": int(following or 0), "tweets": int(tweets or 0),
            "alter_tage": (time.time() - j) / 86400 if j else 0, "verifiziert": bool(verifiziert), "beschreibung": beschreibung or ""}


async def _fxtwitter(http, handle: str) -> dict | None:
    try:
        for versuch in range(3):   # fxtwitter liefert gelegentlich fälschlich 404 (Zetch): erst nach 3 Versuchen als «fehlt» werten
            r = await http.get(f"https://api.fxtwitter.com/{handle}", timeout=12)
            if r.status_code != 404:
                break
            await asyncio.sleep(1.5)
        if r.status_code == 404:
            return {"fehlt": True}
        u = r.json()["user"]
        return _zahlen(u.get("followers"), u.get("following"), u.get("tweets"), u.get("joined"), (u.get("verification") or {}).get("verified"), u.get("description"))
    except Exception:
        return None


async def _zweite_quelle(http, handle: str) -> dict | None:
    """vxtwitter liefert Zahlen, das offizielle Einbett-Verzeichnis von X nur, ob es das Konto gibt. Beide kostenlos und ohne Schlüssel."""
    try:
        u = (await http.get(f"https://api.vxtwitter.com/{handle}", timeout=12)).json()
        if u.get("followers_count") is not None:
            p = _zahlen(u["followers_count"], u.get("following_count"), u.get("tweet_count"), u.get("created_at"), False, u.get("description"))
            if konto_ok(p)[0] or time.time() - float(u.get("fetched_on") or 0) < ZAHLEN_MAX_ALTER_S:
                return p
    except Exception:
        pass
    try:
        r = await http.get("https://publish.x.com/oembed", params={"url": f"https://x.com/{handle}"}, timeout=12, follow_redirects=True)
        return {200: {"unlesbar": True}, 404: {"fehlt": True}}.get(r.status_code)
    except Exception:
        return None


async def profil(http, handle: str):
    """dict (followers, following, tweets, alter_tage, verifiziert, beschreibung) oder None, wenn nicht lesbar. 'fehlt': True, wenn es das Konto nicht gibt,
    'unlesbar': True, wenn es das Konto gibt, aber keine Quelle Zahlen liefert.
    fxtwitter meldet neue und kleine Konten oft fälschlich als gelöscht (21.-26.12.: 29 von 33, darunter TAPP), deshalb entscheidet dann die zweite Quelle."""
    p = await _fxtwitter(http, handle)
    if p and not p.get("fehlt"):
        return p
    return await _zweite_quelle(http, handle) or p


def konto_ok(p: dict) -> tuple[bool, str]:
    if p is None:
        return False, "X-Konto nicht lesbar"
    if p.get("fehlt"):
        return False, "X-Konto existiert nicht (gesperrt/gelöscht)"
    if p.get("unlesbar"):
        return False, "X-Konto existiert, Follower nicht lesbar"
    f, g = p["followers"], p["following"]
    txt = f"{f:,} Follower, folgt {g:,}, {p['tweets']:,} Posts, {p['alter_tage']:.0f} Tage alt" + ""
    if f < MIN_FOLLOWER:
        return False, txt + " (zu wenig Follower)"
    if p["alter_tage"] < MIN_ALTER_TAGE:
        return False, txt + " (Konto zu neu)"
    if p["tweets"] < MIN_TWEETS:
        return False, txt + " (zu wenig Posts)"
    if g > f * MAX_FOLGT_QUOTE:
        return False, txt + " (folgt viel mehr, als es Follower hat)"
    return True, txt


def konto_urteil(p: dict) -> tuple[str, str]:
    """('ok' | 'klein' | 'unlesbar' | 'nein', Text). klein = echtes Konto mit zu wenig Followern oder Posts, unlesbar = Konto gibt es, Zahlen fehlen."""
    ok, txt = konto_ok(p)
    if ok:
        return "ok", txt
    if p and p.get("unlesbar"):
        return "unlesbar", txt
    if p and not p.get("fehlt") and p["following"] <= max(p["followers"], MIN_FOLLOWER) * MAX_FOLGT_QUOTE:
        return "klein", txt
    return "nein", txt


async def x_urteil(http, links: list[str]) -> tuple[str, str]:
    """links = X-/Website-URLs des Coins. Bestes Urteil über alle verlinkten X-Konten (oder Autoren verlinkter Posts), dazu der Text."""
    gesehen, urteile = set(), []
    for u in links:
        h = handle_orig(u or "")
        if not h or h.lower() in gesehen:
            continue
        gesehen.add(h.lower())
        urteil, txt = konto_urteil(await profil(http, h))
        if urteil == "ok":
            return "ok", f"@{h}: {txt}"
        urteile.append((urteil, f"@{h}: {txt}"))
    if not urteile:
        return "nein", "kein X-Konto/-Post verlinkt"
    return min((u for u, _ in urteile), key=["klein", "unlesbar", "nein"].index), "; ".join(t for _, t in urteile)


async def x_vertrauen(http, links: list[str]) -> tuple[bool, str]:
    """True, wenn ein verlinktes X-Konto (oder der Autor eines verlinkten Posts) vertrauenswürdig wirkt."""
    urteil, txt = await x_urteil(http, links)
    return urteil == "ok", txt


MARKT_MIN_MC, MARKT_JUNG_H = 50_000, 24


def markt_ersetzt_x(urteil: str, mc: float, alter_h: float) -> bool:
    """TAPP (25.12.): 7 Follower beim Start, vier Stunden später 1,3 Mio. MC. Ein kleines Konto ist bei einem Coin unter 24 h normal, und fehlende Zahlen
    sind kein Beweis gegen das Konto. Ab 50.000 $ MC wird deshalb trotzdem gemeldet, mit Warnung im Text. Die Bundler-Checks gelten unverändert."""
    return mc >= MARKT_MIN_MC and (urteil == "unlesbar" or (urteil == "klein" and alter_h < MARKT_JUNG_H))


async def markt_von(http, ca: str) -> tuple[float, float]:
    """(MC in $, Alter des ältesten Pools in Stunden) laut DexScreener. Nicht lesbar = (0, unendlich)."""
    try:
        d = (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=12)).json()
        b = max(d, key=lambda x: (x.get("liquidity") or {}).get("usd", 0))
        seit = min(x["pairCreatedAt"] for x in d if x.get("pairCreatedAt"))
        return float(b.get("marketCap") or b.get("fdv") or 0), (time.time() - seit / 1000) / 3600
    except Exception:
        return 0.0, float("inf")


def x_links_aus(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"https?://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]+(?:/status/\d+)?", text or "")))


async def stark(http, links: list[str]) -> bool:
    """Starkes X-Konto (>=1000 Follower, sonst vertrauenswürdig): Momentum-Schwelle darf niedriger liegen, damit die Meldung früher kommt."""
    for u in links:
        h = handle_orig(u or "")
        if h:
            p = await profil(http, h)
            if konto_ok(p)[0] and p["followers"] >= 1000:
                return True
    return False
