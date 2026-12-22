"""X-Vertrauen (kostenlos über fxtwitter, funktioniert auch nachts): wirkt das X-Konto/der X-Post zum Coin echt und hat es genug Verbindungen?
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


async def profil(http, handle: str):
    """dict (followers, following, tweets, alter_tage, verifiziert, beschreibung) oder None, wenn nicht gefunden/nicht lesbar. 'fehlt': True bei 404."""
    try:
        for versuch in range(3):   # fxtwitter liefert gelegentlich fälschlich 404 (Zetch): erst nach 3 Versuchen als «fehlt» werten
            r = await http.get(f"https://api.fxtwitter.com/{handle}", timeout=12)
            if r.status_code != 404:
                break
            await asyncio.sleep(1.5)
        if r.status_code == 404:
            return {"fehlt": True}
        u = r.json()["user"]
        j = time.mktime(time.strptime(u["joined"], "%a %b %d %H:%M:%S +0000 %Y")) if u.get("joined") else 0
        return {"followers": int(u.get("followers") or 0), "following": int(u.get("following") or 0), "tweets": int(u.get("tweets") or 0),
                "alter_tage": (time.time() - j) / 86400 if j else 0, "verifiziert": bool((u.get("verification") or {}).get("verified")),
                "beschreibung": u.get("description") or ""}
    except Exception:
        return None


def konto_ok(p: dict) -> tuple[bool, str]:
    if p is None:
        return False, "X-Konto nicht lesbar"
    if p.get("fehlt"):
        return False, "X-Konto existiert nicht (gesperrt/gelöscht)"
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


async def x_vertrauen(http, links: list[str]) -> tuple[bool, str]:
    """links = X-/Website-URLs des Coins. True, wenn ein verlinktes X-Konto (oder der Autor eines verlinkten Posts) vertrauenswürdig wirkt."""
    gesehen, gruende = set(), []
    for u in links:
        h = handle_orig(u or "")
        if not h or h.lower() in gesehen:
            continue
        gesehen.add(h.lower())
        p = await profil(http, h)
        ok, txt = konto_ok(p)
        if ok:
            return True, f"@{h}: {txt}"
        gruende.append(f"@{h}: {txt}")
    return False, "; ".join(gruende) if gruende else "kein X-Konto/-Post verlinkt"


def x_links_aus(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"https?://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]+(?:/status/\d+)?", text or "")))


async def stark(http, links: list[str]) -> bool:
    """Starkes X-Konto (>=1000 Follower, sonst vertrauenswürdig): Momentum-Schwelle darf niedriger liegen, damit die Meldung früher kommt."""
    for u in links:
        h = handle_orig(u or "")
        if h:
            p = await profil(http, h)
            if p and not p.get("fehlt") and konto_ok(p)[0] and p["followers"] >= 1000:
                return True
    return False
