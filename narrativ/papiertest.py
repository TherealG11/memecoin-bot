"""Papier-Test (Amen 26.12.): Lohnt es sich, frische Pump.fun-Launches vor der Migration zu kaufen und direkt danach zu verkaufen?
Sucht laufend passende Launches, prüft sie, «kauft» auf dem Papier und verfolgt den Kurs. Kauft/verkauft nie echt.

Die Regeln stehen vor dem Test fest und werden währenddessen nicht geändert:
- Vorfilter: Website und X, 1,5 bis 360 Min alt, MC ab 6.500 $, ab 70 Halter, Dev mit höchstens 4 Coins, mehr Käufer als Verkäufer.
- Auswahl: Wallet-Check ohne rotes Signal, keine Takt-Bundler, Dev hat nicht verkauft (Sperre bei Streamflow zählt als gehalten),
  weniger als 50 % der Coins in den ersten rund 2 Sekunden gekauft. Wer daran scheitert, läuft als Vergleichsgruppe mit.
- Kauf 30 s nach der Prüfung. Verkauf: alles 15 s nach der Migration, sonst 10 s nachdem -35 % erreicht sind, spätestens nach 3 Stunden.
- 6 % Kosten für Hin- und Rückweg (Gebühren und Kursrutsch).
Ergebnisse: narrativ/daten/papiertest/ (STATUS.md, trades.jsonl, kurse.jsonl).

Aufruf: python -m narrativ.papiertest --dauer 330   (braucht HELIUS_API_KEY)"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import random
import re
import struct
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median

import httpx

from . import holdercheck

ORDNER = Path(__file__).parent / "daten" / "papiertest"
ZIEL = 30
KAUF_VERZUG_S, STOP, STOP_VERZUG_S, MIG_VERZUG_S, MAX_HALTEN_S, KOSTEN = 30, 0.35, 10, 15, 3 * 3600, 0.06
NACHLAUF_S = 600                 # Kurs nach der Migration noch 10 Min aufzeichnen
TAKT_KONTEN, TAKT_MIN_WALLETS, TAKT_MIN_ANTEIL = 40, 4, 0.05
START_MAX = 0.50
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
STREAMFLOW = "strmRqUCoQUgGUan5YhzUZa6KqdzwX5L6FpUxfmKg5m"
SOL = "So11111111111111111111111111111111111111112"


# ---------- reine Regeln (getestet) ----------

def alter_min(pool: dict, jetzt: datetime) -> float:
    return (jetzt - datetime.fromisoformat(pool["createdAt"].replace("Z", "+00:00"))).total_seconds() / 60


def passt(pool: dict, jetzt: datetime) -> bool:
    b = pool["baseAsset"]
    a, s = b.get("audit") or {}, b.get("stats5m") or {}
    x = b.get("twitter") or ""
    return bool(
        b.get("website") and x and "/i/" not in x and not b.get("graduatedAt")
        and 1.5 <= alter_min(pool, jetzt) <= 360
        and (b.get("mcap") or 0) >= 6500 and (b.get("holderCount") or 0) >= 70
        and (a.get("devMints") or 1) <= 4 and not a.get("iconReused") and (a.get("devBalancePercentage") or 0) <= 8
        and (s.get("numNetBuyers") or 0) >= 12 and (s.get("buyVolume") or 0) >= 0.9 * (s.get("sellVolume") or 0))


def takt_analyse(kaeufe: list[tuple[float, str, int]]) -> tuple[bool, str]:
    """kaeufe: (Anteil 0..1, Programme der ersten Transaktion mit «-» verbunden, Gebühr) je Top-Konto.
    ROYALDEX und SolBall (26.12.): 29 bzw. 13 Wallets mit gleich gebauten Käufen ohne Prioritätsgebühr, danach alles in einer Sekunde verkauft."""
    g = [k for k in kaeufe if k[1].startswith("Comp-Comp-Toke-ATok-6EF8") and k[2] < 5400]
    anteil = sum(k[0] for k in g)
    return len(g) >= TAKT_MIN_WALLETS or anteil >= TAKT_MIN_ANTEIL, f"{len(g)}/{len(kaeufe)} Wallets, {anteil:.0%}"


def ausschluss(m: dict) -> list[str]:
    """Gründe gegen den Coin. Leer = Auswahl. Nicht prüfbar zählt als Grund (im Zweifel nicht dabei)."""
    g = list(m["wallet_rot"])
    if m["takt"] is None or m["takt"]:
        g.append("Takt-Bundler" if m["takt"] else "Takt nicht prüfbar")
    if m["dev"] in ("verkauft", "unbekannt"):
        g.append(f"Dev {m['dev']}")
    if m["start"] is None or m["start"] >= START_MAX:
        g.append("Startkauf nicht prüfbar" if m["start"] is None else f"Startkauf {m['start']:.0%}")
    return g


def ergebnis(pfad: list[tuple[float, float]], mig: float | None, halb_bei: float | None = None) -> tuple[float, str]:
    """pfad: (Sekunden seit dem Kauf, MC in SOL), erster Eintrag = Kauf. mig: Sekunde der Migration. Gibt (Gewinn nach Kosten, Grund) zurück.
    halb_bei=1.5: die Hälfte schon bei +50 % verkaufen, den Rest nach Plan."""
    kauf = pfad[0][1]

    def kurs_ab(t: float) -> float:
        return next((mc for s, mc in pfad if s >= t), pfad[-1][1])
    ende, grund = MAX_HALTEN_S, "Zeit"
    if mig is not None and mig + MIG_VERZUG_S <= ende:
        ende, grund = mig + MIG_VERZUG_S, "Migration"
    halb = None
    for s, mc in pfad[1:]:
        if s >= ende:
            break
        if halb_bei and halb is None and mc >= kauf * halb_bei:
            halb = kurs_ab(s + STOP_VERZUG_S)
        if mc <= kauf * (1 - STOP):
            ende, grund = s + STOP_VERZUG_S, "Stop"
            break
    faktor = kurs_ab(ende) / kauf
    if halb is not None:
        faktor = (faktor + halb / kauf) / 2
    return faktor - 1 - KOSTEN, grund


def zusammenfassung(trades: list[dict], feld: str = "plan") -> str:
    v = [t[feld] for t in trades]
    if not v:
        return "noch keine"
    z = random.Random(1)
    proben = sorted(mean(z.choices(v, k=len(v))) for _ in range(1000))
    return (f"{len(v)} Trades, {sum(t['grund'] == 'Migration' for t in trades)} migriert, {sum(x > 0 for x in v)} im Plus, "
            f"Schnitt {mean(v):+.0%}, Median {median(v):+.0%}, Unsicherheit {proben[25]:+.0%} bis {proben[974]:+.0%}")


def kurve_lesen(daten: bytes) -> tuple[float, bool]:
    """(MC in SOL, Kurve voll) aus dem Bonding-Curve-Konto."""
    vt, vs, _, _, supply = struct.unpack("<5Q", daten[8:48])
    return (vs / vt * supply / 1e9 if vt else 0.0), bool(daten[48])


# ---------- Abfragen ----------

class Netz:
    def __init__(self, http: httpx.AsyncClient):
        self.http, self.sem = http, asyncio.Semaphore(5)
        self.url = "https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"]

    async def rpc(self, methode: str, params):
        for k in range(6):
            try:
                async with self.sem:
                    j = (await self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": methode, "params": params})).json()
                if "result" in j:
                    return j["result"]
            except (httpx.HTTPError, ValueError):
                pass
            await asyncio.sleep(0.4 + 0.5 * k)
        raise RuntimeError(f"RPC {methode} nicht erreichbar")

    async def txs(self, adresse: str, reihenfolge: str, limit: int, **filter_) -> list[dict]:
        o = {"transactionDetails": "full", "encoding": "jsonParsed", "sortOrder": reihenfolge, "limit": limit, "maxSupportedTransactionVersion": 1}
        if filter_:
            o["filters"] = filter_
        return (await self.rpc("getTransactionsForAddress", [adresse, o])).get("data") or []

    async def kurvenkonto(self, ca: str) -> str | None:
        gross = [a["address"] for a in (await self.rpc("getTokenLargestAccounts", [ca]))["value"][:3]]
        konten = (await self.rpc("getMultipleAccounts", [gross, {"encoding": "jsonParsed"}]))["value"]
        besitzer = [k["data"]["parsed"]["info"]["owner"] for k in konten if k]
        for b, k in zip(besitzer, (await self.rpc("getMultipleAccounts", [besitzer, {"encoding": "base64"}]))["value"]):
            if k and k["owner"] == PUMP and len(base64.b64decode(k["data"][0])) > 48:
                return b
        return None

    async def kurven(self, konten: list[str]) -> list[tuple[float, bool]]:
        """Fehlt das Konto, gilt der Coin als migriert."""
        r = (await self.rpc("getMultipleAccounts", [konten, {"encoding": "base64"}]))["value"]
        return [kurve_lesen(base64.b64decode(k["data"][0])) if k else (0.0, True) for k in r]

    async def pool_mc(self, cas: list[str]) -> dict[str, float]:
        """MC in SOL nach der Migration (Supply 1 Mrd.)."""
        j = (await self.http.get("https://lite-api.jup.ag/price/v3", params={"ids": ",".join([SOL, *cas])})).json()
        sol = j[SOL]["usdPrice"]
        return {c: j[c]["usdPrice"] * 1e9 / sol for c in cas if j.get(c)}


def _bewegung(tx: dict, ca: str) -> dict[str, float]:
    d: dict[str, float] = {}
    for feld, vz in (("preTokenBalances", -1), ("postTokenBalances", 1)):
        for b in tx["meta"].get(feld) or []:
            if b["mint"] == ca:
                d[b.get("owner")] = d.get(b.get("owner"), 0) + vz * float(b["uiTokenAmount"]["uiAmount"] or 0) / 1e9
    return d


async def startkauf(n: Netz, ca: str, kurve: str) -> dict[str, float]:
    """Wallet -> gekaufter Anteil in den ersten 5 Slots (rund 2 Sekunden)."""
    txs = await n.txs(ca, "asc", 100, status="succeeded")
    w: dict[str, float] = {}
    for tx in txs:
        if tx["slot"] > txs[0]["slot"] + 4:
            break
        for o, v in _bewegung(tx, ca).items():
            if o != kurve and v > 0:
                w[o] = w.get(o, 0) + v
    return w


async def dev_status(n: Netz, ca: str, dev: str | None, gekauft: float) -> str:
    if not dev:
        return "unbekannt"
    if gekauft < 0.001:
        return "nichts gekauft"
    k = await n.rpc("getTokenAccountsByOwner", [dev, {"mint": ca}, {"encoding": "jsonParsed"}])
    haelt = sum(float(z["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0) for z in k["value"]) / 1e9
    if haelt >= 0.5 * gekauft:
        return "hält"
    for tx in await n.txs(dev, "desc", 50, status="succeeded"):
        if _bewegung(tx, ca).get(dev, 0) < 0 and any(i["programId"] == STREAMFLOW for i in tx["transaction"]["message"]["instructions"]):
            return "gesperrt"
    return "verkauft"


async def takt(n: Netz, ca: str) -> tuple[bool | None, str]:
    konten = sorted((await n.rpc("getTokenAccounts", {"mint": ca, "limit": 1000}))["token_accounts"], key=lambda z: -z["amount"])[:TAKT_KONTEN + 1]

    async def erste(z):
        try:
            tx = (await n.txs(z["address"], "asc", 1))[0]
        except (RuntimeError, IndexError):
            return None
        return z["amount"] / 1e15, "-".join(i["programId"][:4] for i in tx["transaction"]["message"]["instructions"]), tx["meta"]["fee"]
    r = [e for e in await asyncio.gather(*[erste(z) for z in konten if 0.001 < z["amount"] / 1e15 < 0.15]) if e]
    return takt_analyse(r) if len(r) >= 10 else (None, f"nur {len(r)} Wallets lesbar")


async def ca_auf_website(http: httpx.AsyncClient, url: str, ca: str) -> bool | None:
    """Nennt die Website (oder eines ihrer ersten Skripte) die Coin-Adresse? Höchstens 3 MB je Datei."""
    async def text(u: str) -> str:
        teile, n = [], 0
        async with http.stream("GET", u, timeout=10) as r:
            async for c in r.aiter_bytes():
                teile.append(c)
                n += len(c)
                if n > 3_000_000:
                    break
        return b"".join(teile).decode("utf-8", "replace")
    try:
        if not url.startswith("https://"):
            return None
        seite = await text(url)
        if ca in seite:
            return True
        for s in re.findall(r'src="([^"]+\.js[^"]*)"', seite)[:5]:
            if ca in await text(str(httpx.URL(url).join(s))):
                return True
        return False
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        return None


async def merkmale(n: Netz, pool: dict, kurve: str) -> dict:
    b = pool["baseAsset"]
    ca = b["id"]
    rot, info = await holdercheck.wallet_check(n.http, ca, b.get("totalSupply"))
    m = {"wallet_rot": rot, "wallet_info": info, "takt": None, "takt_info": "", "start": None, "dev": "unbekannt"}
    try:
        w = await startkauf(n, ca, kurve)
        m["start"] = round(sum(w.values()), 4)
        m["dev"] = await dev_status(n, ca, b.get("dev"), w.get(b.get("dev"), 0))
        m["takt"], m["takt_info"] = await takt(n, ca)
    except (RuntimeError, KeyError, TypeError, IndexError) as e:
        print(f"[papier] {b['symbol']}: Prüfung unvollständig {type(e).__name__}", flush=True)
    m["ca_auf_website"] = await ca_auf_website(n.http, b["website"], ca)
    return m


# ---------- Ablauf ----------

class Test:
    def __init__(self, n: Netz, ordner: Path, ende: float):
        self.n, self.ordner, self.ende = n, ordner, ende
        self.trades = [json.loads(z) for z in (ordner / "trades.jsonl").read_text().splitlines()] if (ordner / "trades.jsonl").exists() else []
        self.gesehen = {t["ca"] for t in self.trades}
        self.offen: dict[str, dict] = {}
        self.pruef_sem = asyncio.Semaphore(2)

    def anzahl(self) -> int:
        return sum(t["gruppe"] == "Auswahl" for t in [*self.trades, *self.offen.values()])

    def nimmt_auf(self) -> bool:
        return self.anzahl() < ZIEL and time.time() < self.ende - 3600

    async def sammeln(self):
        aufgaben = set()
        abfrage = {"launchpads": ["pump.fun"], "hasSocials": True}
        while self.nimmt_auf():
            for tf in ("5m", "1h"):
                try:
                    r = (await self.n.http.post("https://datapi.jup.ag/v1/pools/gems", json={k: {"timeframe": tf, **abfrage} for k in ("recent", "aboutToGraduate")})).json()
                    pools = [p for v in r.values() for p in v.get("pools", [])]
                except (httpx.HTTPError, ValueError, AttributeError):
                    continue
                jetzt = datetime.now(timezone.utc)
                for p in pools:
                    ca = p["baseAsset"]["id"]
                    if ca not in self.gesehen and passt(p, jetzt):
                        self.gesehen.add(ca)
                        a = asyncio.create_task(self.aufnehmen(p, alter_min(p, jetzt)))
                        aufgaben.add(a)
                        a.add_done_callback(aufgaben.discard)
            await asyncio.sleep(3)
        if aufgaben:
            await asyncio.wait(aufgaben, timeout=120)

    async def aufnehmen(self, p: dict, alter: float):
        b = p["baseAsset"]
        try:
            async with self.pruef_sem:
                kurve = await self.n.kurvenkonto(b["id"])
                if not kurve:
                    return
                m = await merkmale(self.n, p, kurve)
            gruende = ausschluss(m)
            await asyncio.sleep(KAUF_VERZUG_S)
            mc, voll = (await self.n.kurven([kurve]))[0]
            jup = (await self.n.pool_mc([b["id"]])).get(b["id"])
        except (RuntimeError, KeyError, TypeError, IndexError, httpx.HTTPError) as e:
            print(f"[papier] {b['symbol']}: übersprungen {type(e).__name__}", flush=True)
            return
        if voll or not jup or not 0.5 < mc / jup < 2:   # schon migriert, oder die Kurve rechnet nicht in SOL
            print(f"[papier] {b['symbol']}: {'schon migriert' if voll else 'Kurs nicht prüfbar'}", flush=True)
            return
        self.offen[b["id"]] = {"ca": b["id"], "symbol": b["symbol"], "gruppe": "Vergleich" if gruende else "Auswahl", "ausschluss": gruende,
                               "kauf": time.time(), "mc_kauf": round(mc, 1), "alter_min": round(alter, 1), "halter": b.get("holderCount"),
                               "merkmale": m, "kurve": kurve, "mig": None, "pfad": [(0.0, round(mc, 1))]}
        print(f"[papier] Kauf {b['symbol']} {b['id']} bei {mc:.0f} SOL MC, {'Vergleich: ' + ', '.join(gruende) if gruende else 'Auswahl'}", flush=True)

    async def verfolgen(self, sammler: asyncio.Task):
        while (self.offen or not sammler.done()) and time.time() < self.ende:
            try:
                await self.kurse_holen()
            except (RuntimeError, httpx.HTTPError, ValueError, KeyError) as e:
                print(f"[papier] Kurse: {type(e).__name__}", flush=True)
            for ca, o in list(self.offen.items()):
                s, mc = o["pfad"][-1]
                if s >= MAX_HALTEN_S or (o["mig"] is not None and s >= o["mig"] + NACHLAUF_S) or (mc < 0.15 * o["mc_kauf"] and s > 60):
                    self.schliessen(ca)
            self.schreiben()
            await asyncio.sleep(4)
        for ca in list(self.offen):
            self.schliessen(ca)
        self.schreiben()

    async def kurse_holen(self):
        vor = [o for o in self.offen.values() if o["mig"] is None]
        if vor:
            for o, (mc, voll) in zip(vor, await self.n.kurven([o["kurve"] for o in vor][:100])):
                s = round(time.time() - o["kauf"], 1)
                if voll:
                    o["mig"] = s
                else:
                    o["pfad"].append((s, round(mc, 1)))
        nach = [o for o in self.offen.values() if o["mig"] is not None]
        if nach:
            preise = await self.n.pool_mc([o["ca"] for o in nach])
            for o in nach:
                if o["ca"] in preise:
                    o["pfad"].append((round(time.time() - o["kauf"], 1), round(preise[o["ca"]], 1)))

    def schliessen(self, ca: str):
        o = self.offen.pop(ca)
        pfad = o.pop("pfad")
        o.pop("kurve")
        plan, o["grund"] = ergebnis(pfad, o["mig"])
        o["plan"], o["halb"], o["hoch"] = round(plan, 3), round(ergebnis(pfad, o["mig"], 1.5)[0], 3), round(max(mc for _, mc in pfad) / pfad[0][1] - 1, 3)
        self.trades.append(o)
        with (self.ordner / "trades.jsonl").open("a") as f:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
        with (self.ordner / "kurse.jsonl").open("a") as f:
            f.write(json.dumps({"ca": ca, "pfad": pfad}) + "\n")
        print(f"[papier] {o['symbol']}: {o['grund']} {o['plan']:+.0%} ({o['gruppe']})", flush=True)

    def schreiben(self):
        ch = timezone(timedelta(hours=1))
        aus, ver = ([t for t in self.trades if t["gruppe"] == g] for g in ("Auswahl", "Vergleich"))
        z = ["# Papier-Test: frische Launches vor der Migration", "", f"Stand {datetime.now(ch):%d.%m.%Y %H:%M} (Schweiz). Regeln: `narrativ/papiertest.py`. Es wird nie echt gekauft.", "",
             f"- **Auswahl ({len(aus)} von {ZIEL}), alles nach der Migration verkaufen:** {zusammenfassung(aus)}",
             f"- Auswahl, Hälfte schon bei +50 %: {zusammenfassung(aus, 'halb')}",
             f"- Vergleich (durch die Prüfung gefallen): {zusammenfassung(ver)}", f"- Noch offen: {', '.join(o['symbol'] for o in self.offen.values()) or 'keine'}", "",
             "| Kauf | Coin | Gruppe | MC beim Kauf (SOL) | Verkauf | Ergebnis | Hoch | Grund für Ausschluss |", "|---|---|---|---|---|---|---|---|"]
        for t in sorted(self.trades, key=lambda t: t["kauf"]):
            name = re.sub(r"[^\w $.-]", "", t["symbol"])[:16]
            z.append(f"| {datetime.fromtimestamp(t['kauf'], ch):%d.%m. %H:%M} | {name} `{t['ca']}` | {t['gruppe']} | {t['mc_kauf']:.0f} | {t['grund']} | {t['plan']:+.0%} | {t['hoch']:+.0%} | {'; '.join(t['ausschluss'])} |")
        (self.ordner / "STATUS.md").write_text("\n".join(z) + "\n")


async def lauf(dauer_min: float, ordner: Path = ORDNER):
    ordner.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as http:
        t = Test(Netz(http), ordner, time.time() + dauer_min * 60)
        sammler = asyncio.create_task(t.sammeln())
        await t.verfolgen(sammler)
        sammler.cancel()
    print((ordner / "STATUS.md").read_text(), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dauer", type=float, default=330, help="Laufzeit in Minuten")
    ap.add_argument("--ordner", type=Path, default=ORDNER)
    a = ap.parse_args()
    asyncio.run(lauf(a.dauer, a.ordner))
