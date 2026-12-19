"""X-first-Radar: sucht auf X nach Posts echter Konten, die einen neuen Solana-Coin (Pump.fun-CA) nennen,
und prüft dann den Coin. Nur Meldung per ntfy, kauft/verkauft nie.

Ablauf: X-Suche (recent search, nur NEUE Posts seit dem letzten Lauf) -> Poster mit genug Follower und altem Konto
-> CA aus Post/Link -> Coin-Daten (GeckoTerminal) -> Poster = verlinktes X-Konto des Coins (Original, kein Shill)
-> Mint/Freeze, Dev, Top 10, grösster Holder, Kopien -> ntfy NUR bei bestandenen Checks.

  X_BEARER_TOKEN=... NTFY_TOPIC=... python -m narrativ.xfirst --dauer 330
Kosten: jeder gelesene Post 0,005 $, geteilt mit xcheck (Tages-/Monatslimit X_MAX_USD_DAY / X_MAX_USD_MONTH)."""
from __future__ import annotations

import argparse
import asyncio
import calendar
import json
import os
import re
import time

import httpx

from narrativ.scanner import push, push_ca
from narrativ.kurve import tag_von
from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.xcheck import API, COST_POST, can_spend, record

HERE = os.path.dirname(os.path.abspath(__file__))
SEEN = os.path.join(HERE, "xfirst_gesehen.json")
GT = "https://api.geckoterminal.com/api/v2/networks/solana"
QUERY = '("pump.fun/coin" OR "pump.fun" OR "contract address" OR "CA:") solana -is:retweet -is:reply'
CA_RE = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")


def extract_cas(tweet: dict) -> list[str]:
    """CAs aus Text und aufgelösten Links. Pump.fun-CAs enden meist auf 'pump'; ohne Endung nur aus pump.fun-Links."""
    out = []
    texts = [tweet.get("text", "")] + [u.get("expanded_url", "") or u.get("url", "") for u in (tweet.get("entities", {}).get("urls", []))]
    for t in texts:
        for ca in CA_RE.findall(t):
            if ca.endswith("pump") or "pump.fun/coin/" in t:
                if ca not in out:
                    out.append(ca)
    return out


def poster_ok(user: dict, min_followers: int, min_age_days: int, now: float) -> tuple[bool, str]:
    f = user.get("public_metrics", {}).get("followers_count", 0)
    try:
        created = calendar.timegm(time.strptime(user["created_at"][:10], "%Y-%m-%d"))
    except (KeyError, ValueError):
        return False, "Konto-Alter unbekannt"
    age = (now - created) / 86400
    if f < min_followers:
        return False, f"nur {f} Follower"
    if age < min_age_days:
        return False, f"Konto erst {age:.0f} Tage alt"
    return True, f"@{user['username']}: {f:,} Follower, Konto {age/365:.1f} Jahre alt"


def kategorie_von(info: dict) -> str:
    """Weg A Projekt: eigene Website/App. Weg B Meme: viraler Post / Original-Konto."""
    webs = [w for w in (info.get("websites") or []) if w and not re.search(r"(x\.com|twitter\.com|t\.me|linktr\.ee|pump\.fun)", w)]
    return "Projekt (Website: " + webs[0] + ")" if webs else "Meme"


def coin_urteil(info: dict, poster: str, pool: dict = None, holders=None, *_a, **_k) -> tuple[list[str], list[str]]:
    """Einziger harter Filter: Kopie/Fake. Der Poster muss das auf dem Coin verlinkte X-Konto sein.
    Holder, Dev, Alter, Marktwert filtern nicht mehr. Gibt (rote Signale, Hinweise) zurück."""
    tw = (info.get("twitter_handle") or "").lower()
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", tw)
    handle = (m.group(1) if m else re.sub(r"[^A-Za-z0-9_].*", "", tw)).lower()
    if handle != poster.lower():
        return [f"Poster @{poster} ist nicht das verlinkte X-Konto des Coins (@{handle or 'keins'}): Kopie oder Call eines Dritten"], []
    return [], []


async def holders_von(http: httpx.AsyncClient, ca: str) -> dict | None:
    url = ("https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"]) if os.environ.get("HELIUS_API_KEY") \
        else "https://api.mainnet-beta.solana.com"

    async def rpc(m, p):
        return (await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=20)).json()["result"]
    try:
        sup = float((await rpc("getTokenSupply", [ca]))["value"]["uiAmount"])
        la = (await rpc("getTokenLargestAccounts", [ca]))["value"]
        owner = (await rpc("getAccountInfo", [la[0]["address"], {"encoding": "jsonParsed"}]))["value"]["data"]["parsed"]["info"]["owner"]
        prog = (await rpc("getAccountInfo", [owner, {"encoding": "jsonParsed"}]))["value"]["owner"]
        sh = [float(a["uiAmount"]) / sup for a in la]
        rest = sh[1:10] if prog.startswith("6EF8") else sh[:10]   # Kurve zählt nicht als Holder
        return {"top9": sum(rest), "max": max(rest)}
    except Exception:
        return None


def chart_zustand(alter_min: float, drawdown: float, pc5: float, pc1: float, post_alter_min: float) -> str:
    """Kurzer Chart-Hinweis für die Meldung (ersetzt harte Filter)."""
    teile = []
    if drawdown >= 0.40:
        teile.append(f"schon gelaufen, -{drawdown:.0%} vom Hoch" + (", erholt sich" if pc1 > 5 or pc5 > 3 else ", fällt weiter" if pc1 < -5 else ""))
    elif alter_min < 60 and drawdown < 0.2:
        teile.append("frisch")
    elif pc1 >= 20:
        teile.append("läuft gerade")
    else:
        teile.append(f"{drawdown:.0%} unter dem Hoch" if drawdown > 0.05 else "nahe am Hoch")
    teile.append(f"5m {pc5:+.0f} %, 1h {pc1:+.0f} %")
    teile.append(f"Coin {alter_min/60:.1f} Std. alt" if alter_min >= 60 else f"Coin {alter_min:.0f} Min alt")
    teile.append(f"Post vor {post_alter_min:.0f} Min")
    return ", ".join(teile)


def volumen_nach_post(rows: list, post_ts: float) -> str:
    """Vergleicht das Volumen pro 5-Min-Kerze nach dem Post mit den 6 Kerzen davor."""
    if not rows:
        return "Volumen unbekannt"
    nach = [float(r[5]) for r in rows if r[0] >= post_ts]
    vor = [float(r[5]) for r in rows if r[0] < post_ts][:6]
    if len(nach) < 2:
        return "Volumen nach dem Post: zu früh zum Beurteilen"
    n_avg = sum(nach) / len(nach)
    v_avg = sum(vor) / len(vor) if vor else 0
    if n_avg < 300 or (v_avg and n_avg < 0.5 * v_avg):
        return f"kein Volumen nach dem Post ({n_avg:,.0f} $ pro 5 Min)"
    if v_avg and n_avg >= 1.5 * v_avg:
        return f"Volumen zieht an ({n_avg:,.0f} $ pro 5 Min statt {v_avg:,.0f} $)"
    return f"Volumen ähnlich wie vorher ({n_avg:,.0f} $ pro 5 Min)"


async def kerzen_von(http, pool_addr: str) -> list:
    """5-Min-Kerzen der letzten ~8 Std.: [ts, o, h, l, c, v], neueste zuerst. Leer bei Fehler."""
    try:
        d = await gt(http, f"/pools/{pool_addr}/ohlcv/minute?aggregate=5&limit=100")
        return d["data"]["attributes"]["ohlcv_list"]
    except Exception:
        return []


def drawdown_aus(rows: list) -> float:
    try:
        hoch, jetzt = max(float(r[2]) for r in rows), float(rows[0][4])
        return max(0.0, 1 - jetzt / hoch) if hoch else 0.0
    except Exception:
        return 0.0


async def gt(http, path):
    for _ in range(3):
        r = await http.get(GT + path, timeout=15)
        if r.status_code != 429:
            await asyncio.sleep(2.5)
            return r.json()
        await asyncio.sleep(20)
    return {}


async def runde(http, st: dict, a, digest: list | None = None):
    now = time.time()
    if not can_spend(COST_POST * 10, now):
        print("[x-first] Ausgabenlimit erreicht, überspringe", flush=True)
        return
    params = {"query": a.query or QUERY, "max_results": a.max_posts, "tweet.fields": "author_id,created_at,entities,public_metrics",
              "expansions": "author_id", "user.fields": "username,created_at,public_metrics"}
    if st.get("since_id"):
        params["since_id"] = st["since_id"]
    r = await http.get(f"{API}/tweets/search/recent", params=params, headers={"Authorization": f"Bearer {os.environ['X_BEARER_TOKEN']}"}, timeout=20)
    if r.status_code != 200:
        print(f"[x-first] X-Suche HTTP {r.status_code}: {r.text[:120]}", flush=True)
        return
    d = r.json()
    tweets = d.get("data", [])
    record(COST_POST * len(tweets), now)
    print(f"[x-first] {len(tweets)} neue Posts gelesen", flush=True)
    if tweets:
        st["since_id"] = max(t["id"] for t in tweets)
    users = {u["id"]: u for u in d.get("includes", {}).get("users", [])}
    for t in tweets:
        u = users.get(t["author_id"])
        if not u:
            continue
        ok, why = poster_ok(u, a.min_followers, a.min_konto_tage, now)
        if not ok:
            continue
        for ca in extract_cas(t):
            if ca in st["gesehen"]:
                continue
            st["gesehen"][ca] = now
            info = (await gt(http, f"/tokens/{ca}/info")).get("data", {}).get("attributes")
            pools = (await gt(http, f"/tokens/{ca}/pools?page=1")).get("data", [])
            if not info or not pools:
                print(f"[x-first] {ca}: keine Daten", flush=True)
                continue
            try:
                post_alter = (now - calendar.timegm(time.strptime(t["created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 60
            except (KeyError, ValueError):
                post_alter = 0
            kerzen = await kerzen_von(http, pools[0]["attributes"]["address"])
            dd = drawdown_aus(kerzen)
            try:
                post_ts = calendar.timegm(time.strptime(t["created_at"][:19], "%Y-%m-%dT%H:%M:%S"))
            except (KeyError, ValueError):
                post_ts = now
            vol_txt = volumen_nach_post(kerzen, post_ts)
            # Alter, Post-Alter und Abstand zum Hoch filtern nicht mehr, sie stehen als Chart-Hinweis in der Meldung
            rot, hinweis = coin_urteil(info, u["username"])
            pa1 = pools[0]["attributes"]
            try:
                alter_min = (now - calendar.timegm(time.strptime(pa1["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 60
            except (KeyError, ValueError):
                alter_min = 0
            pcs = pa1.get("price_change_percentage") or {}
            chart = chart_zustand(alter_min, dd, float(pcs.get("m5") or 0), float(pcs.get("h1") or 0), post_alter) + f", {vol_txt}"
            if digest is not None:
                pa0 = pools[0]["attributes"]
                digest.append(f"{info.get('name')} ({float(pa0.get('fdv_usd') or 0)/1000:,.0f}K $) {kategorie_von(info).split(' ')[0]}{' [KOPIE/FAKE]' if rot else ''}\n{chart}\n"
                              f"https://x.com/{u['username']}/status/{t['id']}\n{ca}\n")
            kat = kategorie_von(info)
            likes = (t.get("public_metrics") or {}).get("like_count", 0)
            foll = u.get("public_metrics", {}).get("followers_count", 0)
            fdv = float(pools[0]["attributes"].get("fdv_usd") or 0)
            gruende = []
            if rot:   # Dritter postet die CA (Relaunch, KOL, Call): Amen will auch das, nur als UNSICHER und mit Angaben zum Konto
                if foll < 5000 and likes < 20:
                    print(f"[x-first] Dritter ohne Reichweite, nicht gemeldet: {ca} @{u['username']} {foll} Follower {likes} Likes", flush=True)
                    continue
                gruende.append(f"Ankündigung/Call eines Dritten: @{u['username']} ist nicht das Coin-Konto")
            elif kat == "Meme" and likes < 500:
                gruende.append(f"Meme-Post mit nur {likes} Likes")
            if fdv < 5000:
                print(f"[x-first] MC {fdv:.0f} zu klein, nicht gemeldet: {ca}", flush=True)
                continue
            h_rot, h_info = await holder_pruefen(http, ca)
            if h_rot:
                print(f"[x-first] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
                continue
            cl = await cluster_pruefen(http, ca)
            txt = (f"https://x.com/{u['username']}/status/{t['id']}\n{ca}\n{kat}\n"
                   f"Konto: @{u['username']} {foll:,} Follower, Post {likes} Likes, MC {fdv/1000:,.0f}K $\nHolder: {h_info}")
            if gruende:
                txt += "\nUNSICHER: " + "; ".join(gruende)
            if cl:
                txt += "\n" + cl
            ktag, auf_kurve, _ = await tag_von(http, ca)
            if not auf_kurve:   # nur Coins auf der Kurve
                print(f"[x-first] schon migriert, nicht gemeldet: {ca}", flush=True)
                continue
            await push(http, f"{ktag} {'Call' if rot else kat.split(' ')[0]}: {info.get('name')}", txt, ca)
    json.dump(st, open(SEEN, "w"))


async def main_async(a):
    if not os.environ.get("X_BEARER_TOKEN"):
        raise SystemExit("X_BEARER_TOKEN fehlt")
    st = json.load(open(SEEN)) if os.path.exists(SEEN) else {}
    st.setdefault("gesehen", {})
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        if a.einmal:   # eine Suche jetzt, Sammelmeldung mit allen Funden: nur auf Debug-Topic, nie auf Amens ntfy
            os.environ["NTFY_TOPIC"] = os.environ.get("NTFY_TOPIC", "x") + "-dbg"
            os.environ.pop("TELEGRAM_TOKEN", None)
            digest: list = []
            await runde(http, st, a, digest)
            text = "\n".join(digest[:8]) or "Keine neuen Posts mit CA von Konten, die die Mindestwerte erfüllen."
            await push(http, f"X-Suche jetzt: {len(digest)} Funde", text)
            return
        while True:
            try:
                await runde(http, st, a)
            except Exception as e:
                print(f"[x-first] Fehler: {type(e).__name__} {e}", flush=True)
            if end and time.time() > end:
                return
            await asyncio.sleep(a.intervall * 60)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0, help="Minuten (0 = unbegrenzt)")
    ap.add_argument("--intervall", type=float, default=15, help="Minuten zwischen X-Suchen")
    ap.add_argument("--einmal", action="store_true", help="eine Suche, Sammelmeldung mit allen Funden")
    ap.add_argument("--query", default="", help="eigene X-Suche statt der Standard-Suche")
    ap.add_argument("--max-posts", type=int, default=10)
    ap.add_argument("--min-followers", type=int, default=5000)
    ap.add_argument("--min-konto-tage", type=int, default=180)
    ap.add_argument("--min-mcap", type=float, default=5000)
    ap.add_argument("--max-mcap", type=float, default=100_000)
    ap.add_argument("--max-alter", type=float, default=1e9, help="Minuten seit Pool-Start (Standard: kein Limit, der Chart-Hinweis zeigt das Alter)")
    a = ap.parse_args()
    try:
        asyncio.run(main_async(a))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
