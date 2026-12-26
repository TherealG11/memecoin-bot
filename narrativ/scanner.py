"""Narrativ-Scanner (nur beobachten und melden, kauft/verkauft nie).

  python -m narrativ.scanner                         # Wellen automatisch erkennen
  python -m narrativ.scanner --thema "voice bot"     # Stichworte aus dem viralen Post (sofort aktiv)
  python -m narrativ.scanner --dauer 180 --thema voicebot --autor @name --post https://x.com/name/status/123

Mitteilung aufs Handy: ntfy (Topic-Name in der ntfy-App abonnieren) oder Telegram.
  NTFY_TOPIC=mein-geheimer-topic   oder   TELEGRAM_TOKEN=… TELEGRAM_CHAT_ID=…
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time

import httpx
import websockets
from pathlib import Path

from narrativ.core import Coin, Waves, evaluate, keywords, pick_original

PP = "wss://pumpportal.fun/api/data"
RPC = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
GATEWAYS = ["https://ipfs.io/ipfs/", "https://cloudflare-ipfs.com/ipfs/", "https://gateway.pinata.cloud/ipfs/"]
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "alarme.jsonl")


ALARM_LOG = os.path.join(HERE, "daten", "radar_alarme.jsonl")


def einstufung(text: str) -> tuple[str, list[str]]:
    """Grobe Einstufung HOCH / MITTEL / NIEDRIG aus den Prüfungen, die in der Meldung stehen (Punkte + Gründe). Nie «sicher»: nur ein Anhaltspunkt,
    nicht an Ergebnissen geeicht (siehe tägliche Selbstprüfung)."""
    pt, gr = 0, []
    def f(cond, p, txt):
        nonlocal pt
        if cond:
            pt += p
            gr.append(("+" if p > 0 else "-") + " " + txt)
    f("CA steht auf der Website" in text or "GUT:" in text, 2, "CA steht auf der Website des Projekts")
    f("Follower" in text and "NICHT GEPRÜFT" not in text, 1, "X-Konto geprüft")
    f("NICHT GEPRÜFT" in text or "X nicht geprüft" in text, -1, "X nicht geprüft")
    f("Ursprungspost" in text or "Likes" in text, 1, "X-Post mit Likes")
    f("Cluster: grösste Gruppe" in text and "ACHTUNG" not in text, 1, "kein Funding-Cluster")
    f("Cluster: ACHTUNG" in text or "Funding-Cluster:" in text, -3, "Funding-Cluster erkannt")
    f("Cluster: nicht geprüft" in text or "Cluster: nicht prüfbar" in text or "Geldquellen nicht prüfbar" in text, -1, "Funding nicht prüfbar")
    f("ACHTUNG Cluster" in text, -2, "Bundle/gleiche Sekunde")
    f("KOPIE-WELLE" in text or "Kopie-Welle" in text or "Kopie:" in text, -1, "viele gleichnamige Coins")
    f("kein X-Link" in text or "kein X-Konto" in text, -1, "kein X-Link")
    f("UNSICHER: kein X-Konto" in text, -1, "Ursprung nur Website")
    if "Dev auf Watchlist" in text:   # Amen: gelisteter Dev startet Coin -> immer HOCH
        return "HOCH", ["+ Dev auf Watchlist"] + gr
    stufe = "HOCH" if pt >= 3 else "MITTEL" if pt >= 1 else "NIEDRIG"
    return stufe, gr


def potenzial(pair: dict | None) -> tuple[str, list[str]]:
    """Handels-Potenzial HOCH/MITTEL/NIEDRIG aus den Zahlen des Hauptpaars (DexScreener): Volumen, Käufer-Verhältnis, Zahl der Käufe,
    Liquidität zur Market Cap, Dynamik. Rückblick auf die Meldungen vom 21.12.: nur «sehr wenig Volumen» trennte Nicht-Läufer ab, der Rest ist
    ein Anhaltspunkt, nicht an Ergebnissen geeicht."""
    if not pair:
        return "NIEDRIG", ["keine Handelsdaten"]
    pt, gr = 0, []
    def f(p, txt):
        nonlocal pt
        pt += p
        gr.append(("+" if p > 0 else "-") + " " + txt)
    t5 = (pair.get("txns") or {}).get("m5") or {}
    kauf, verk = int(t5.get("buys") or 0), int(t5.get("sells") or 0)
    vol = float((pair.get("volume") or {}).get("m5") or 0)
    mc = float(pair.get("marketCap") or pair.get("fdv") or 0)
    liq = float((pair.get("liquidity") or {}).get("usd") or 0)
    pc5 = float((pair.get("priceChange") or {}).get("m5") or 0)
    if vol >= 20_000: f(2, f"Volumen 5 Min {vol/1000:,.0f}K $")
    elif vol >= 5_000: f(1, f"Volumen 5 Min {vol/1000:,.1f}K $")
    elif vol < 3_000: f(-2, f"kaum Volumen ({vol:,.0f} $ in 5 Min)")
    if kauf + verk >= 20:
        r = kauf / (kauf + verk)
        if r >= 0.58: f(1, f"{r:.0%} Käufe")
        elif r <= 0.45: f(-1, f"nur {r:.0%} Käufe")
    if kauf >= 100: f(1, f"{kauf} Käufe in 5 Min")
    if mc > 0:
        q = liq / mc
        if q >= 0.15: f(1, f"Liquidität {q:.0%} der Market Cap")
        elif q < 0.05: f(-2, f"Liquidität nur {q:.1%} der Market Cap (Fake-Preis möglich)")
    if pc5 > 40: f(-1, f"schon {pc5:.0f} % in 5 Min gestiegen (Nachlaufen)")
    if 0 < mc < 500_000: f(1, "noch Platz nach oben (MC unter 500K $)")
    elif mc > 3_000_000: f(-1, "MC über 3 Mio $")
    stufe = "HOCH" if pt >= 4 else "MITTEL" if pt >= 2 else "NIEDRIG"
    return stufe, gr


async def _logge(http, title: str, ca: str, stufe: str = "", pot: str = ""):
    """Jede gesendete Meldung mit Preis zum Meldezeitpunkt festhalten (für die tägliche Selbstprüfung)."""
    if not ca or ca.startswith("0x"):   # BNB-Coins: Bewertung der Selbstprüfung gibt es nur für Solana
        return
    preis = mc = None
    try:
        for p in (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=10)).json():
            if p.get("priceUsd"):
                preis, mc = float(p["priceUsd"]), p.get("marketCap") or p.get("fdv")
                break
    except Exception:
        pass
    try:
        os.makedirs(os.path.dirname(ALARM_LOG), exist_ok=True)
        with open(ALARM_LOG, "a") as f:
            f.write(json.dumps({"t": int(time.time()), "titel": title, "ca": ca, "preis": preis, "mc": mc, "einstufung": stufe, "potenzial": pot}) + "\n")
    except OSError:
        pass


_GESENDET: dict[str, float] = {}
DEDUPE_S = 3 * 3600


async def schon_gesendet(http, topic: str, ca: str) -> bool:
    """Doppelmeldungen unterdrücken, auch zwischen überlappenden Läufen: ntfy-Verlauf der letzten 3 h nach der CA durchsuchen."""
    now = time.time()
    if now - _GESENDET.get(ca, 0) < DEDUPE_S:
        return True
    try:
        r = await http.get(f"https://ntfy.sh/{topic}/json", params={"poll": "1", "since": "3h"}, timeout=10)
        if r.status_code == 200 and ca in r.text:
            _GESENDET[ca] = now
            return True
    except httpx.HTTPError:
        pass
    _GESENDET[ca] = now
    return False


def dringlichkeit(stufe: str, pot: str, text: str) -> tuple[bool, bool]:
    """(dringend, spammen). Spammen = Einstufung HOCH (inkl. Dev-Watchlist) oder MITTEL mit X-Post mit Likes und Potenzial HOCH.
    Dringend ohne Spam = MITTEL mit Potenzial HOCH/MITTEL und X-Post."""
    x_post = "Ursprungspost" in text or "Likes" in text or "/status/" in text
    hoch = stufe == "HOCH" or (stufe == "MITTEL" and x_post and pot == "HOCH")
    return hoch or (stufe == "MITTEL" and x_post and pot in ("HOCH", "MITTEL")), hoch


async def _wiederhole(http, topic: str, headers: dict, title: str, text: str, abstaende=(25, 45, 60)):
    """Zwei bis drei Wiederholungen derselben Meldung, damit sie nicht untergeht (nur bei guten Coins)."""
    for i, w in enumerate(abstaende, 1):
        await asyncio.sleep(w)
        try:
            h = dict(headers)
            h["Title"] = f"({i + 1}x) " + headers.get("Title", title)
            await http.post(f"https://ntfy.sh/{topic}", content=text.encode(), headers=h)
        except httpx.HTTPError:
            return


def zeitspur(ca: str, schritt: str, **kw):
    """Zeitstempel je Schritt (Start, erstmals gesehen, ausgelöst, Prüfung fertig, gesendet) nach narrativ/daten/zeitspur.jsonl, damit Verspätungen messbar sind."""
    try:
        with open(Path(__file__).parent / "daten" / "zeitspur.jsonl", "a") as f:
            f.write(json.dumps({"t": round(time.time(), 1), "ca": ca, "schritt": schritt, **kw}, ensure_ascii=False) + "\n")
    except Exception:
        pass


def gesperrt(title: str, ca: str) -> bool:
    """Sperrliste (narrativ/sperre.json): vom Nutzer als Scam bestätigte CAs und Ticker-Namen werden nie gesendet."""
    try:
        d = json.loads((Path(__file__).parent / "sperre.json").read_text())
    except Exception:
        return False
    m = re.search(r"(?:Neu|Läufer|Welle|Aufsteiger)[^:]*:\s*\$?([^\s:]+)", title)
    return (bool(ca) and ca in d.get("cas", [])) or bool(m and m.group(1).upper() in [n.upper() for n in d.get("namen", [])])


async def push(http: httpx.AsyncClient, title: str, text: str, ca: str = "", geprueft: bool = False):
    """geprueft: der Projekt-Radar hat X-Konto, Website und Dev schon selbst geprüft, die beiden Tore unten entfallen."""
    print(f"\n=== {title} ===\n{text}\n", flush=True)
    if gesperrt(title, ca):
        print(f"[push] SPERRLISTE: nicht gesendet: {title} {ca}", flush=True)
        return
    if "Holder nicht prüfbar" in text:   # Amen: ohne Holder-Prüfung keine Meldung
        print(f"[push] nicht gesendet, Holder nicht prüfbar: {title}", flush=True)
        return
    zeitspur(ca, "push_start", titel=title[:40])
    if not geprueft and not title.startswith("DEV-WATCHLIST") and os.environ.get("X_VERTRAUEN", "an") != "aus":   # Amen: nur Coins mit vertrauenswürdigem X-Auftritt (kostenlos über fxtwitter, auch nachts)
        from narrativ.vertrauen import markt_ersetzt_x, markt_von, x_links_aus, x_urteil
        urteil_x, grund_x = await x_urteil(http, x_links_aus(text))
        ok_x = urteil_x == "ok"
        if urteil_x in ("klein", "unlesbar") and ca and not ca.startswith("0x") and markt_ersetzt_x(urteil_x, *await markt_von(http, ca)):
            ok_x = True
            text += f"\nWARNUNG: X-Konto zu klein oder NICHT GEPRÜFT ({grund_x}). Gemeldet, weil der Coin schon viel Handel hat. X von Hand prüfen."
        zeitspur(ca, "x_vertrauen", ok=ok_x)
        if not ok_x:
            print(f"[push] X-VERTRAUEN: nicht gesendet ({grund_x}): {title} {ca}", flush=True)
            return
    if not geprueft and ca and not ca.startswith("0x") and not title.startswith("DEV-WATCHLIST"):   # strenger Modus: ohne sauberen Bundler-Check keine Meldung, ausser bei einem echten Projekt
        from narrativ.holdercheck import breit_tor
        try:
            frei, grund = await breit_tor(http, ca)
        except Exception as e:
            frei, grund = False, f"Fehler {type(e).__name__}"
        zeitspur(ca, "bundler_fertig", frei=bool(frei))
        if not frei:   # Amen 27.12.: bei einem Projekt mit eigener Website und eigenem X sind Bundler nur ein Hinweis, raus fliegt nur klarer Scam
            from narrativ.projekte import urteil
            try:
                frei, gegen, _ = await urteil(http, ca)
            except Exception as e:
                gegen = f"Fehler {type(e).__name__}"
            if frei:
                text += f"\nHINWEIS {grund}"
            else:
                grund += f"; {gegen}"
        if not frei:
            print(f"[push] STRENG: nicht gesendet ({grund}): {title} {ca}", flush=True)
            return
    _t = os.environ.get("NTFY_TOPIC")
    if ca and _t and await schon_gesendet(http, _t, ca):
        print(f"[push] Doppelmeldung unterdrückt (CA in den letzten 3 h schon gesendet): {title}", flush=True)
        return
    if ca and "bubblemaps.io" not in text:   # Cluster-Zeile + Bubblemap-Link in jede Meldung (Amen: schnell selbst nachsehen)
        from narrativ.holdercheck import cluster_zeile
        try:
            text += "\n" + await cluster_zeile(http, ca)
        except Exception:
            pass
    stufe, gruende = einstufung(text)
    text += f"\nEinstufung (Echtheit/Sicherheit): {stufe} ({'; '.join(gruende) or 'keine Belege'}). Nur ein Anhaltspunkt, nie sicher."
    pot, pgr = "", []
    if ca and not ca.startswith("0x"):
        try:
            j = (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=10)).json()
            pot, pgr = potenzial(max(j, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)) if j else None)
            text += f"\nPotenzial (Handel): {pot} ({'; '.join(pgr)}). Anhaltspunkt, kein Versprechen."
        except Exception:
            pass
    await _logge(http, title, ca, stufe, pot)
    topic, tg, chat = os.environ.get("NTFY_TOPIC"), os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    try:
        if topic:
            headers = {"Title": title.encode("utf-8").decode("latin-1", "ignore")}
            if ca:   # Antippen öffnet GMGN, Knopf kopiert die volle CA
                link = f"https://dexscreener.com/bsc/{ca}" if ca.startswith("0x") else f"https://gmgn.ai/sol/token/{ca}"
                headers["Click"] = link
                headers["Actions"] = f"copy, CA kopieren, {ca}; view, Chart oeffnen, {link}"
            dringend, hoch = dringlichkeit(stufe, pot, text)
            if dringend:   # Amen 22.12.: bei einem guten frischen Coin spammen (laut + Wiederholungen)
                headers["Priority"] = "5" if hoch else "4"
                headers["Tags"] = "rotating_light" if hoch else "mega"
            await http.post(f"https://ntfy.sh/{topic}", content=text.encode(), headers=headers)
            if hoch:
                asyncio.create_task(_wiederhole(http, topic, headers, title, text))
        if tg and chat:
            await http.post(f"https://api.telegram.org/bot{tg}/sendMessage", data={"chat_id": chat, "text": f"{title}\n{text}"})
    except httpx.HTTPError as e:
        print(f"[push] fehlgeschlagen: {e}")


async def push_ca(http: httpx.AsyncClient, ca: str):
    """Keine zweite Meldung mehr (Amen: doppelt unnötig); die CA steht in der Hauptmeldung."""
    return
    topic = os.environ.get("NTFY_TOPIC")
    print(f"CA: {ca}", flush=True)
    try:
        if topic:
            await http.post(f"https://ntfy.sh/{topic}", content=ca.encode(),
                            headers={"Title": "CA", "Click": f"https://gmgn.ai/sol/token/{ca}"})
        tg, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
        if tg and chat:
            await http.post(f"https://api.telegram.org/bot{tg}/sendMessage", data={"chat_id": chat, "text": ca})
    except httpx.HTTPError as e:
        print(f"[push] fehlgeschlagen: {e}")


async def load_meta(http, uri: str):
    cid = uri.rstrip("/").split("/")[-1]
    for g in GATEWAYS:
        try:
            r = await http.get(g + cid, timeout=6)
            if r.status_code == 200:
                d = r.json()
                return {"twitter": d.get("twitter", "") or "", "website": d.get("website", "") or "",
                        "telegram": d.get("telegram", "") or "", "description": d.get("description", "") or ""}
        except (httpx.HTTPError, ValueError):
            continue
    return None


async def check_mint(http, mint: str):
    try:
        r = await http.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                       "params": [mint, {"encoding": "jsonParsed"}]}, timeout=8)
        info = r.json()["result"]["value"]["data"]["parsed"]["info"]
        return info.get("mintAuthority") is None and info.get("freezeAuthority") is None
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return None


async def sol_price(http) -> float:
    try:
        r = await http.get("https://api.geckoterminal.com/api/v2/simple/networks/solana/token_price/"
                           "So11111111111111111111111111111111111111112", timeout=8)
        return float(next(iter(r.json()["data"]["attributes"]["token_prices"].values())))
    except Exception:
        return float(os.environ.get("SOL_USD", "150"))


def fmt(rank, ev_by_mint, sol_usd) -> str:
    lines = []
    for n, (pts, c, why) in enumerate(rank[:3], 1):
        ev = ev_by_mint[c.mint]
        tag = ("ORIGINAL?" if n == 1 else f"Alternative {n}") + f" [{ev[c.mint]['kategorie']}]"
        lines.append(f"{tag}: {c.name} ({c.symbol})  CA: {c.mint}\n"
                     f"  Urteil: {ev['urteil']}  Punkte {pts:.0f}  ({'; '.join(why) or 'keine Besonderheit'})\n"
                     f"  Marktwert {ev['usd']:,.0f} $, {ev['mult']:.1f}x, Dev {ev['dev']:.1%}, Top10 {ev['top10']:.0%}, "
                     f"Snipers {ev['snipers']:.0%}, Käufer {ev['kaeufer']}\n"
                     f"  Rote Signale: {', '.join(ev['rot']) or 'keine'}\n"
                     f"  Fehlende Daten: {', '.join(ev['fehlt'])}")
    lines.append("Kopien der Welle: " + ", ".join(f"{c.symbol}" for _, c, _ in rank[3:10]))
    lines.append("Erinnerung: Tagebuch-Eintrag. Ich kaufe nie selbst.")
    return "\n".join(lines)


async def analyse(http, waves: Waves, kw: str, args, label: str):
    """Wartet kurz (Trades sammeln), wählt Original und meldet."""
    await asyncio.sleep(args.wartezeit)
    now = time.time()
    members = waves.members(kw, now) or [c for c in waves.coins.values() if kw in c.kw]
    if not members:
        return
    sol_usd = await sol_price(http)
    for c in members[:25]:
        if c.meta is None and c.uri:
            c.meta = await load_meta(http, c.uri)
    rank = pick_original(members, args.autor, args.post)
    top = rank[0][1]
    top.mint_ok = await check_mint(http, top.mint)
    ev = {c.mint: evaluate(c, now, sol_usd) for _, c, _ in rank[:3]}
    text = f"Thema «{kw}»: {len(members)} Coins in {args.fenster // 60} Min\n" + fmt(rank, ev, sol_usd)
    with open(LOG, "a") as f:
        f.write(json.dumps({"ts": now, "thema": kw, "original": top.mint, "urteil": ev[top.mint]["urteil"],
                            "rot": ev[top.mint]["rot"], "coins": [c.mint for _, c, _ in rank]}) + "\n")
    await push(http, f"{label}: {kw}", text)


async def run(args):
    waves = Waves(args.fenster, args.min_coins)
    manual = [set(keywords(t, "")) for t in args.thema]
    manual_kw = {k for s in manual for k in s}
    tasks, subscribed = set(), set()
    async with httpx.AsyncClient() as http:
        await push(http, "Narrativ-Scanner gestartet", f"Beobachte neue Coins. Thema: {args.thema or 'automatisch'}")
        backoff = 1
        while True:
            try:
                async with websockets.connect(PP, ping_interval=20, max_size=2**22) as ws:
                    await ws.send(json.dumps({"method": "subscribeNewToken"}))
                    if subscribed:
                        await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": list(subscribed)}))
                    backoff = 1
                    async for raw in ws:
                        m = json.loads(raw)
                        now = time.time()
                        tx = m.get("txType")
                        if tx == "create":
                            c = Coin(m["mint"], m.get("name", ""), m.get("symbol", ""), m.get("traderPublicKey", ""),
                                     now, m.get("uri", ""), float(m.get("marketCapSol") or 28))
                            c.start_mcap_sol = c.mcap_sol
                            c.dev_tokens = float(m.get("initialBuy") or 0)
                            c.holdings[c.creator] = c.dev_tokens
                            hot = waves.add(c)
                            if len(subscribed) < 400 and (c.kw & manual_kw or hot or c.kw & waves.alerted):
                                subscribed.add(c.mint)
                                await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": [c.mint]}))
                            for k in (c.kw & manual_kw) - waves.alerted:
                                waves.alerted.add(k)
                                tasks.add(asyncio.create_task(analyse(http, waves, k, args, "Post-Thema gefunden")))
                            for k in hot:
                                tasks.add(asyncio.create_task(analyse(http, waves, k, args, "Welle erkannt")))
                        elif tx in ("buy", "sell") and m.get("mint") in waves.coins:
                            waves.coins[m["mint"]].on_trade(tx, m.get("traderPublicKey", ""),
                                                            float(m.get("tokenAmount") or 0),
                                                            float(m.get("marketCapSol") or 0), now)
                        tasks = {t for t in tasks if not t.done()}
            except (OSError, websockets.WebSocketException) as e:
                print(f"[feed] getrennt ({e}), neu in {backoff}s", file=sys.stderr)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--thema", action="append", default=[], help="Stichwort/Name aus dem viralen Post (mehrfach möglich)")
    ap.add_argument("--autor", default="", help="X-Handle des Post-Autors")
    ap.add_argument("--post", default="", help="Link zum Post")
    ap.add_argument("--fenster", type=int, default=900, help="Sekunden für Wellenerkennung")
    ap.add_argument("--min-coins", type=int, default=4)
    ap.add_argument("--dauer", type=float, default=0, help="Minuten, danach beenden (0 = unbegrenzt)")
    ap.add_argument("--wartezeit", type=int, default=45, help="Sekunden Trades sammeln vor der Meldung")
    args = ap.parse_args()
    try:
        asyncio.run(asyncio.wait_for(run(args), args.dauer * 60 if args.dauer else None))
    except (KeyboardInterrupt, asyncio.TimeoutError):
        pass


if __name__ == "__main__":
    main()
