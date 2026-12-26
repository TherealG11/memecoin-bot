"""DexScreener-Profile-Radar: fragt alle ~60 s token-profiles/latest/v1 ab (Solana) und meldet NEUE Profile
mit Website oder X-Link sofort per ntfy: CA, Links, Alter, MC. Kauft/verkauft nie.
Gut = «CA steht auf der Website»; sonst «UNSICHER». Klare Kopie (gleiches X-Konto wie ein früherer Coin) wird nicht gemeldet.
  NTFY_TOPIC=... python -m narrativ.profile --dauer 330"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import time

import httpx

from narrativ.dipwatch import DipWatch
from narrativ.kurve import tag_von
from narrativ.holdercheck import cluster as cluster_pruefen, pruefe as holder_pruefen
from narrativ.scanner import push, push_ca
from narrativ.xcheck import MIN_LIKES_MEME, konto, konto_gecacht, projekt_ok, streamer_clip, post_alter_h

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "profile_gesehen.json")
DS = "https://api.dexscreener.com"


def links_von(p: dict) -> dict:
    out = {}
    for l in p.get("links") or []:
        t = (l.get("type") or l.get("label") or "").lower()
        if l.get("url"):
            out.setdefault("website" if t in ("website", "site") else t, l["url"])
    return out


def handle_von(url: str) -> str:
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", url or "")
    h = m.group(1).lower() if m else ""
    return "" if h in {"i", "home", "search", "share", "intent"} else h


async def post_likes(http, tw: str):
    """(Likes, Autor) des verlinkten X-Posts über Syndication (kostenlos) oder None."""
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)/status/(\d+)", tw or "")
    if not m:
        return None
    try:
        d = (await http.get(f"https://cdn.syndication.twimg.com/tweet-result?id={m.group(2)}&token=a", timeout=10)).json()
        alter_h = (time.time() * 1000 - ((int(m.group(2)) >> 22) + 1288834974657)) / 3_600_000   # Alter aus der Post-ID
        if alter_h > 24 * 365:   # Amen: alle Posts zählen, nur uralte (über 1 Jahr, z. B. Mugshot 2023) nicht
            return None
        if d.get("text") and (d.get("user") or {}).get("screen_name", "").lower() == m.group(1).lower():
            return int(d.get("favorite_count") or 0), m.group(1)
    except Exception:
        pass
    # Syndication liefert oft 403: Ersatz fxtwitter (kostenlos)
    try:
        t = (await http.get(f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}", timeout=10)).json()["tweet"]
        alter_h = (time.time() * 1000 - ((int(m.group(2)) >> 22) + 1288834974657)) / 3_600_000
        if alter_h <= 24 * 365 and t.get("text") and (t.get("author") or {}).get("screen_name", "").lower() == m.group(1).lower():
            return int(t.get("likes") or 0), m.group(1)
    except Exception:
        pass
    return None


async def tweet_info(http, tw: str) -> str:
    """Kurztext zu einem verlinkten X-Post (Likes, Reposts, Antworten, Views, Autor, Follower, Alter) über fxtwitter, oder ''."""
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)/status/(\d+)", tw or "")
    if not m:
        return ""
    try:
        r = await http.get(f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}", timeout=10)
        t = r.json()["tweet"]
        a = t.get("author") or {}
        return (f"Post von @{a.get('screen_name', m.group(1))} ({int(a.get('followers') or 0):,} Follower): "
                f"{int(t.get('likes') or 0):,} Likes, {int(t.get('retweets') or 0):,} Reposts, {int(t.get('replies') or 0):,} Antworten, "
                f"{int(t.get('views') or 0):,} Views")
    except Exception:
        return ""


def echte_website(url: str) -> bool:
    return bool(url) and not re.search(r"(x\.com|twitter\.com|t\.me|linktr\.ee|pump\.fun|youtu|fandom\.com|wikipedia)", url)


def bewerte(ca_auf_site: bool, hat_x: bool, hat_site: bool) -> str:
    if ca_auf_site:
        return "GUT: CA steht auf der Website"
    if hat_site and hat_x:
        return "UNSICHER: Website und X, aber CA steht nicht auf der Website"
    return "UNSICHER: " + ("nur Website" if hat_site else "nur X-Link") + ", CA nirgends bestätigt"


MIN_MC_MIGRIERT, MAX_MIN_MIGRIERT = 50_000, 60


def frisch_stark(mc_usd: float, pool_min: float | None, website: str, handle: str) -> bool:
    """Schon migriert, aber höchstens 60 Min her, ab 50.000 $ MC, mit echter Website und X-Konto: trotzdem melden. Anlass war TAPP (25.12.): 11 Min nach der
    Migration bei 61K aussortiert, danach 1,3 Mio. In den Logs vom 21. bis 26.12. verdoppelten sich ab 50K noch 8 von 20 Coins, unter 50K 13 von 60."""
    return mc_usd >= MIN_MC_MIGRIERT and pool_min is not None and pool_min <= MAX_MIN_MIGRIERT and bool(handle) and echte_website(website)


async def projekt_frei(http, ca: str) -> bool:
    """Echtes Projekt ohne klaren Scam (Regeln in projekte.py)."""
    from narrativ.projekte import urteil
    try:
        return (await urteil(http, ca))[0]
    except Exception as e:
        print(f"[profile] Projekt-Prüfung fehlgeschlagen {type(e).__name__}: {ca}", flush=True)
        return False


DIP = DipWatch()


async def runde(http, st: dict):
    r = await http.get(f"{DS}/token-profiles/latest/v1", timeout=20)
    if r.status_code != 200:
        print(f"[profile] HTTP {r.status_code}", flush=True)
        return
    now = time.time()
    for p in r.json():
        if p.get("chainId") != "solana" or p["tokenAddress"] in st["ca"]:
            continue
        ca = p["tokenAddress"]
        st["ca"][ca] = now
        lk = links_von(p)
        soc = [k for k in ("instagram", "tiktok", "youtube", "facebook") if lk.get(k)]
        if not (lk.get("website") or lk.get("twitter")):
            continue
        h = handle_von(lk.get("twitter", ""))
        if not h and not lk.get("website"):   # nur X-Community/Telegram, kein eigenes X-Konto, keine Website: nie melden
            continue
        if h and h in st["x"] and st["x"][h] != ca:
            print(f"[profile] Kopie {ca} (X @{h} gehört {st['x'][h]})", flush=True)
            continue
        if h:
            st["x"][h] = ca
        site_ok = False
        if lk.get("website"):
            try:
                site_ok = ca in (await http.get(lk["website"], timeout=12, follow_redirects=True)).text
            except Exception:
                pass
        # Mindestbasis: Projekt = echte Website + X-Konto mit >=1000 Followern; Meme = X-Post des Urhebers mit >=500 Likes
        art, basis, gross, x_offen = None, "", False, False
        pl = await post_likes(http, lk.get("twitter", ""))
        st_name = streamer_clip(lk.get("website", ""))
        if pl and st_name:   # Clip eines grossen Streamers + frischer X-Post dazu: Quelle zählt auch bei wenig Likes
            art, basis = "Meme", f"Streamer-Clip von {st_name}, X-Post von @{pl[1]} ({pl[0]} Likes)"
        elif pl and (lk.get("website") or soc) and pl[0] < MIN_LIKES_MEME and post_alter_h(lk.get("twitter", "")) <= 6:   # Thema-Coin eines Fremden
            art, basis = "Meme", f"UNSICHER Thema-Coin, Urheber unbelegt: Post von @{pl[1]} ({pl[0]} Likes), Link {(lk.get('website') or lk.get(soc[0]) or '')[:60]}"
        elif pl and pl[0] >= MIN_LIKES_MEME:
            art, basis = "Meme", f"X-Post von @{pl[1]} mit {pl[0]} Likes"
        elif echte_website(lk.get("website", "")) and h and "/status/" not in lk.get("twitter", ""):   # Konto-Link nötig, ein fremder Post-Link beweist kein Coin-Konto
            x_offen = True   # X-Konto erst NACH den Holder-/Scam-Checks prüfen (spart X-API-Guthaben für Scam-Coins)
        if not art and not h and echte_website(lk.get("website", "")) and soc:   # kein X: echte Website + Instagram/TikTok/YouTube zählt als Ursprung (immer UNSICHER, Alter <=60 Min unten)
            art, basis = "Projekt", f"Website + {', '.join(soc)} (kein X-Konto)"
            site_ok = False
        if not art and not x_offen:
            print(f"[profile] zu schwach, nicht gemeldet: {ca} (@{h or '-'})", flush=True)
            continue
        name, alter, mc, mc_usd, pool_min = "?", "?", "?", 0.0, None
        try:
            pairs = (await http.get(f"{DS}/tokens/v1/solana/{ca}", timeout=15)).json()
            if pairs:
                b = max(pairs, key=lambda x: (x.get("liquidity") or {}).get("usd", 0))
                name = b["baseToken"]["symbol"]
                pcs = b.get("priceChange") or {}
                if min(float(pcs.get("h1") or 0), float(pcs.get("h6") or 0)) <= -50:   # gelaufen und gefallen: nur bei neuem X-Post wieder (xfirst/xkonten)
                    print(f"[profile] gefallen, nicht gemeldet: {ca}", flush=True)
                    continue
                mc_usd = float(b.get("marketCap") or b.get("fdv") or 0)
                mc = f"{mc_usd/1000:,.1f}K $"
                if b.get("pairCreatedAt"):
                    m = (now * 1000 - b["pairCreatedAt"]) / 60000
                    pool_min = m
                    alter = f"{m:.0f} Min" if m < 120 else f"{m/60:.1f} Std."
                    if m > 60 and not site_ok:   # spätes bezahltes Profil ohne CA auf der Website: kein Frühsignal mehr
                        print(f"[profile] zu spät ({m:.0f} Min), nicht gemeldet: {ca}", flush=True)
                        continue
        except Exception:
            pass
        h_rot, h_info = await holder_pruefen(http, ca)
        try:
            if art == "Meme" and mc.endswith("K $") and float(mc[:-3].replace(",", "")) < 3.0:   # Meme-Coin ohne echten Handel (MC < 5K)
                print(f"[profile] MC zu klein ({mc}), nicht gemeldet: {ca}", flush=True)
                continue
        except ValueError:
            pass
        if x_offen:
            if h_rot and await projekt_frei(http, ca):   # Bundler sind bei einem echten Projekt nur ein Hinweis (Amen 27.12.)
                h_info += f". HINWEIS {'; '.join(h_rot)}"
                h_rot = []
            if h_rot:   # Scam-Verdacht: kein X-API-Guthaben ausgeben
                print(f"[profile] Holder rot, X nicht geprüft, nicht gemeldet: {ca} {h_rot}", flush=True)
                continue
            ko = await konto(http, h)
            if projekt_ok(ko):
                art, basis = "Projekt", f"@{h}: {ko[0]:,} Follower, Konto {ko[1]/365:.1f} Jahre"
            elif ko is None and not konto_gecacht(h):
                art, basis = "Projekt", f"@{h} (X NICHT GEPRÜFT: kein API-Guthaben/Limit, Follower und Alter von Hand prüfen)"
                print(f"[profile] X-Konto @{h} nicht prüfbar, trotzdem gemeldet: {ca}", flush=True)
            elif frisch_stark(mc_usd, pool_min, lk.get("website", ""), h):   # neues Projekt, neues X-Konto: Follower kommen erst nach dem Start
                art, basis = "Projekt", f"@{h}: noch kleines X-Konto, Coin aber schon bei {mc}"
            else:
                print(f"[profile] zu schwach, nicht gemeldet: {ca} (@{h})", flush=True)
                continue
        if h_rot and not gross:
            print(f"[profile] Holder rot, nicht gemeldet: {ca} {h_rot}", flush=True)
            continue
        if h_rot:
            h_info += f" (auffällig: {'; '.join(h_rot)}, aber grosses Konto)"
        urteil = ("GUT: CA steht auf der Website" if site_ok else "UNSICHER: Urheber belegt, aber CA nicht auf der Website") + f" ({art}: {basis}). Holder: {h_info}"
        text = (f"{ca}\nAlter {alter}, MC {mc}\n" + "\n".join(f"{k}: {v}" for k, v in lk.items() if k in ("website", "twitter", "telegram", "instagram", "tiktok", "youtube", "facebook"))
                + f"\n{urteil}")
        cl = await cluster_pruefen(http, ca)
        if cl:
            text += "\n" + cl
        ktag, auf_kurve, _ = await tag_von(http, ca)
        if not auf_kurve and not frisch_stark(mc_usd, pool_min, lk.get("website", ""), h):   # früh = auf der Kurve, oder frisch migriert und stark
            print(f"[profile] schon migriert, nicht gemeldet: {name} (MC {mc}, Pool {alter}) {ca}", flush=True)
            continue
        await push(http, f"{ktag} {art}: {name}", text, ca)
        await push_ca(http, ca)
        DIP.add(ca, name, h or (pl[1] if pl else ""))
    json.dump(st, open(STATE, "w"))


async def main_async(a):
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    st.setdefault("ca", {})
    st.setdefault("x", {})
    zaehler = [0]
    first = not st["ca"]
    end = time.time() + a.dauer * 60 if a.dauer else None
    async with httpx.AsyncClient() as http:
        if first:   # ersten Lauf nur Stand merken (keine alten Profile melden)
            for p in (await http.get(f"{DS}/token-profiles/latest/v1", timeout=20)).json():
                st["ca"][p["tokenAddress"]] = time.time()
                h = handle_von(links_von(p).get("twitter", ""))
                if h:
                    st["x"].setdefault(h, p["tokenAddress"])
        while True:
            try:
                await runde(http, st)
                zaehler[0] += 1
                if zaehler[0] % 15 == 0:   # alle ~5 Min: gemeldete Coins auf neuen Urheber-Post nach Dip prüfen
                    await DIP.tick(http)
            except Exception as e:
                print(f"[profile] Fehler: {type(e).__name__} {e}", flush=True)
            if not end or time.time() > end:
                return
            await asyncio.sleep(a.intervall)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dauer", type=float, default=0)
    ap.add_argument("--intervall", type=float, default=20, help="Sekunden")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
