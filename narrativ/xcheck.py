"""X-Prüfung (bezahlte API) mit hartem Ausgabenlimit. Nur für Coins, die alle anderen Filter schon bestanden haben.

Braucht das Secret X_BEARER_TOKEN. Ohne Token oder bei erreichtem Limit macht die Funktion nichts und meldet das.
Kosten (Schätzung, konservativ): Konto-Abfrage 0,01 $, jeder gelesene Post 0,005 $. Limits per Umgebungsvariable:
  X_MAX_USD_DAY (Standard 0.50)   X_MAX_USD_MONTH (Standard 10)
Der Zähler steht in narrativ/x_ausgaben.json (im Actions-Lauf nur pro Lauf, daher zusätzlich das Limit pro Lauf)."""
from __future__ import annotations

import json
import os
import re
import time

import httpx

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "x_ausgaben.json")
COST_USER, COST_POST = 0.01, 0.005
API = "https://api.x.com/2"


def _load() -> dict:
    return json.load(open(STATE)) if os.path.exists(STATE) else {}


def _spent(st: dict, now: float) -> tuple[float, float]:
    day, month = time.strftime("%Y-%m-%d", time.gmtime(now)), time.strftime("%Y-%m", time.gmtime(now))
    return st.get("day", {}).get(day, 0.0), st.get("month", {}).get(month, 0.0)


def nacht_pause(jetzt=None) -> bool:
    """X-Nachtpause (Amen schläft, spart Guthaben): Schweizer Zeit, Standard 23:00–08:00. Env NACHT_VON / NACHT_BIS (volle Stunden), «aus» schaltet ab.
    Nur die kostenpflichtigen X-Abfragen ruhen, der übrige Radar läuft weiter."""
    von, bis = (os.environ.get("NACHT_VON") or "23").strip().lower(), (os.environ.get("NACHT_BIS") or "8").strip().lower()
    if "aus" in (von, bis):
        return False
    try:
        von, bis = int(von) % 24, int(bis) % 24
        from datetime import datetime
        from zoneinfo import ZoneInfo
        h = (jetzt or datetime.now(ZoneInfo("Europe/Zurich"))).hour
    except (ValueError, OSError, KeyError):
        return False
    return (von <= h < bis) if von < bis else (h >= von or h < bis)


def can_spend(cost: float, now: float | None = None) -> bool:
    if nacht_pause():
        return False
    now = now or time.time()
    d, m = _spent(_load(), now)
    return (d + cost <= float(os.environ.get("X_MAX_USD_DAY", "0.50"))
            and m + cost <= float(os.environ.get("X_MAX_USD_MONTH", "10")))


def record(cost: float, now: float | None = None):
    now = now or time.time()
    st = _load()
    day, month = time.strftime("%Y-%m-%d", time.gmtime(now)), time.strftime("%Y-%m", time.gmtime(now))
    st.setdefault("day", {})[day] = st.get("day", {}).get(day, 0.0) + cost
    st.setdefault("month", {})[month] = st.get("month", {}).get(month, 0.0) + cost
    json.dump(st, open(STATE, "w"))


def handle_of(x_link: str) -> str:
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", x_link or "")
    h = (m.group(1) if m else re.sub(r"[^A-Za-z0-9_].*", "", (x_link or "").replace("https://", ""))).lower()
    return "" if h in {"", "i", "home", "search", "share", "intent"} else h


async def pruefe(http: httpx.AsyncClient, ca: str, x_link: str, max_posts: int = 10, alter_min: float = 999) -> dict:
    """Gibt {'ok': bool, 'info': [Zeilen], 'rot': [..]} zurück. ok=False heisst: nicht geprüft."""
    tok = os.environ.get("X_BEARER_TOKEN")
    if not tok:
        return {"ok": False, "info": ["X nicht geprüft (kein X_BEARER_TOKEN)"], "rot": []}
    h = handle_of(x_link)
    need = COST_USER + COST_POST * max_posts
    if not can_spend(need):
        return {"ok": False, "info": ["X nicht geprüft (Ausgabenlimit erreicht)"], "rot": []}
    head, info, rot = {"Authorization": f"Bearer {tok}"}, [], []
    try:
        followers = None
        if h:
            r = await http.get(f"{API}/users/by/username/{h}", headers=head, timeout=15,
                               params={"user.fields": "created_at,public_metrics,verified,description"})
            if r.status_code != 200:
                return {"ok": False, "info": [f"X-Abfrage abgelehnt (HTTP {r.status_code}), nicht geprüft"], "rot": []}
            record(COST_USER)
            u = r.json().get("data")
            if u:
                followers = u["public_metrics"]["followers_count"]
                alter = (time.time() - time.mktime(time.strptime(u["created_at"][:10], "%Y-%m-%d"))) / 86400
                info.append(f"@{h}: {followers:,} Follower, Konto {alter:.0f} Tage alt")
                if alter < 30:
                    rot.append(f"X-Konto erst {alter:.0f} Tage alt")
                if followers < 500:
                    rot.append(f"X-Konto nur {followers} Follower")
            else:
                rot.append(f"X-Konto @{h} nicht gefunden (gesperrt/gelöscht?)")
        r = await http.get(f"{API}/tweets/search/recent", headers=head, timeout=15,
                           params={"query": ca, "max_results": max(10, max_posts), "tweet.fields": "author_id,created_at",
                                   "expansions": "author_id", "user.fields": "username"})
        if r.status_code != 200:
            return {"ok": False, "info": info + [f"X-Suche abgelehnt (HTTP {r.status_code}), nicht geprüft"], "rot": rot}
        data = r.json()
        posts = data.get("data", [])
        record(COST_POST * len(posts))
        users = {u["id"]: u["username"].lower() for u in data.get("includes", {}).get("users", [])}
        von_konto = [p for p in posts if h and users.get(p.get("author_id")) == h]
        info.append(f"{len(posts)} Posts nennen die CA, davon {len(von_konto)} vom verlinkten Konto")
        if h and not von_konto:
            if alter_min < 15:   # ganz frischer Coin: Konto hat die CA vielleicht noch nicht gepostet
                info.append("WARNUNG: das verlinkte Konto hat die CA noch nicht gepostet (Coin ist erst wenige Minuten alt), später nochmal prüfen")
            else:
                rot.append("das verlinkte X-Konto hat die CA nicht selbst gepostet (nur verlinkt?)")
        return {"ok": True, "info": info, "rot": rot}
    except Exception as e:
        return {"ok": False, "info": [f"X-Abfrage fehlgeschlagen ({type(e).__name__})"], "rot": []}


CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "konto_cache.json")
MIN_FOLLOWERS, MIN_LIKES_MEME = 1000, 500


async def konto(http: httpx.AsyncClient, handle: str):
    """(Follower, Alter in Tagen) eines X-Kontos oder None (nicht prüfbar/Limit). Ergebnis wird gemerkt, 0,01 $ pro neuem Konto."""
    handle = handle.lower()
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    if handle in cache:
        return tuple(cache[handle]) if cache[handle] else None
    tok = os.environ.get("X_BEARER_TOKEN")
    if not tok or not can_spend(COST_USER):
        return None
    try:
        r = await http.get(f"{API}/users/by/username/{handle}", headers={"Authorization": f"Bearer {tok}"}, timeout=15,
                           params={"user.fields": "created_at,public_metrics"})
        if r.status_code != 200:
            return None
        record(COST_USER)
        u = r.json().get("data")
        res = None
        if u:
            alter = (time.time() - time.mktime(time.strptime(u["created_at"][:10], "%Y-%m-%d"))) / 86400
            res = [u["public_metrics"]["followers_count"], alter]
        cache[handle] = res
        json.dump(cache, open(CACHE, "w"))
        return tuple(res) if res else None
    except Exception:
        return None


def konto_gecacht(handle: str) -> bool:
    """True, wenn das Konto schon einmal geprüft wurde (dann bedeutet konto() == None: gibt es nicht). Sonst heisst None: nicht prüfbar (Guthaben/Limit)."""
    try:
        return handle.lower() in json.load(open(CACHE))
    except (OSError, ValueError):
        return False


def projekt_ok(follower_alter) -> bool:
    return bool(follower_alter) and follower_alter[0] >= MIN_FOLLOWERS and follower_alter[1] >= 30


STREAMER = ("xqc", "kaicenat", "adinross", "ishowspeed", "hasanabi", "asmongold", "pokimane", "ninja", "sodapoppin",
            "amouranth", "mizkif", "tfue", "shroud", "jynxzi", "kingjames", "druski", "stevewilldoit", "plaqueboymax", "sneako", "trainwreckstv")


def streamer_clip(url: str) -> str:
    """Name des bekannten Streamers, wenn der Link ein Clip/Kanal eines grossen Streamers ist (kick/twitch/youtube), sonst ''."""
    m = re.search(r"(?:kick\.com|twitch\.tv|youtube\.com/@|youtube\.com/c/)/?([A-Za-z0-9_]+)", url or "", re.I)
    return m.group(1).lower() if m and m.group(1).lower() in STREAMER else ""


def post_alter_h(tw: str) -> float:
    """Alter des verlinkten X-Posts in Stunden (aus der Post-ID), 999 wenn kein Post-Link."""
    m = re.search(r"status/(\d+)", tw or "")
    return (time.time() * 1000 - ((int(m.group(1)) >> 22) + 1288834974657)) / 3_600_000 if m else 999.0
