"""CA-Beleg: Nennt das X-Konto oder die Website des Projekts selbst diese Contract-Adresse?
Bei gleichnamigen Kopien zählt nur das (Amen: Liquidität, MC und Holder sind per Bots manipulierbar).
Geprüft werden: Profil-Beschreibung/Website des X-Kontos, der verlinkte X-Post, die Website (HTML), alles über kostenlose Quellen."""
from __future__ import annotations

import re

from narrativ.profile import echte_website
from narrativ.vertrauen import handle_orig as handle_von

MAX_SEITE = 400_000


def enthaelt_ca(text: str, ca: str) -> bool:
    return bool(text) and ca in text


async def _get(http, url: str, **kw):
    try:
        r = await http.get(url, timeout=12, follow_redirects=True, **kw)
        return r
    except Exception:
        return None


async def ca_belegt(http, ca: str, links: list[str]) -> tuple[bool, str]:
    """links: alle bekannten X-/Website-URLs des Coins. Rückgabe (belegt, Quelle)."""
    handles, seiten = [], []
    for u in links:
        if not u:
            continue
        m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)/status/(\d+)", u)
        if m:
            r = await _get(http, f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}")
            try:
                t = r.json()["tweet"]
                if enthaelt_ca((t.get("text") or "") + " " + str((t.get("raw_text") or {}).get("text", "")), ca):
                    return True, f"CA steht im X-Post von @{(t.get('author') or {}).get('screen_name', m.group(1))}"
            except Exception:
                pass
        h = handle_von(u)
        if h and h not in handles:
            handles.append(h)
        elif echte_website(u) and u not in seiten:
            seiten.append(u)
    for h in handles[:2]:
        r = await _get(http, f"https://api.fxtwitter.com/{h}")
        try:
            usr = r.json()["user"]
            if enthaelt_ca((usr.get("description") or "") + " " + (usr.get("website") or "") + " " + str(usr.get("location") or ""), ca):
                return True, f"CA steht im Profil von @{h}"
            site = ((usr.get("website") or "") if isinstance(usr.get("website"), str) else "")
            if site and echte_website(site) and site not in seiten:
                seiten.append(site if site.startswith("http") else "https://" + site)
        except Exception:
            pass
        # angeheftete/jüngste Posts liefert fxtwitter nicht; Profilzeilen reichen hier
    for u in seiten[:3]:
        r = await _get(http, u)
        if r is not None and r.status_code == 200 and enthaelt_ca(r.text[:MAX_SEITE], ca):
            return True, f"CA steht auf der Website {u}"
    return False, "CA bei X-Konto/Website des Projekts nicht gefunden"
