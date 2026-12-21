"""Coin-Check: eine Solana-CA rein, ein klares Urteil raus (Deutsch und Englisch). Kauft und verkauft nie.

Prüft und fasst zusammen:
  1. Kopie oder Original? Alle Solana-Coins mit gleichem Namen/Symbol (DexScreener), Führender nach der Radar-Regel
     (X-Link, mehr als doppelt so stark wie der Zweite, Liquidität >= 10 % der Market Cap), wiederverwendeter X-Link.
  2. Fake-Liquidität: Liquidität im Verhältnis zur Market Cap.
  3. Dev-Akte: wer hat den Coin erstellt, was hat diese Wallet vorher gestartet, wie viele davon sind tot, hält der Dev noch?
  4. Funding-Cluster: haben mehrere Top-Holder ihre ersten SOL von derselben Wallet bekommen? (wie Bubblemaps, aber als Satz)
  5. Holder: Top-10-Anteil, ein Wal, gleiche Beträge (gebündelt), Käufe in derselben Sekunde.
  6. Vertrag: Mint-Recht, Freeze-Recht, Token-2022-Fallen (Permanent Delegate, Transfer-Gebühr).
Datenquellen kostenlos: DexScreener, GeckoTerminal, Helius-RPC (Gratis-Stufe, HELIUS_API_KEY) oder öffentlicher Solana-RPC.
Ohne Helius-Schlüssel fallen Dev-Akte und Funding-Cluster weg (stehen dann als «nicht geprüft»)."""
from __future__ import annotations

import asyncio
import os
import re
import time

import httpx

from narrativ.holdercheck import analyse as holder_analyse, cluster_text, fund_analyse
from narrativ.kurve import kurve_von_paaren

DS = "https://api.dexscreener.com"
GT = "https://api.geckoterminal.com/api/v2/networks/solana"
PUMP_PROGRAMM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
SOL = "So11111111111111111111111111111111111111112"
CA_MUSTER = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")

# Schwellen (aus dem Radar übernommen, wo es sie dort gibt)
LIQ_ROT, LIQ_GELB = 0.05, 0.10       # Liquidität / Market Cap
TOT_MC = 10_000                       # früherer Launch gilt als tot unter 10K $ MC (oder ohne Handelspaar)
SERIE_MIN, SERIE_TOT = 3, 0.8
SYMBOL_FENSTER = 48 * 3600            # gleiches Symbol, anderer Name: nur im 48-h-Fenster eine Kopie         # >= 3 frühere Launches, >= 80 % tot = Serien-Launcher


def rpc_url() -> str:
    k = os.environ.get("HELIUS_API_KEY")
    return f"https://mainnet.helius-rpc.com/?api-key={k}" if k else os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")


def hat_helius() -> bool:
    return bool(os.environ.get("HELIUS_API_KEY"))


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def gueltige_ca(ca: str) -> bool:
    return bool(CA_MUSTER.match(ca or ""))


def x_link(pair: dict) -> str:
    return next((s.get("url", "") for s in (pair.get("info") or {}).get("socials", []) if s.get("type") == "twitter"), "")


def x_schluessel(url: str) -> str:
    """X-Konto bzw. X-Post als Vergleichsschlüssel: 'konto' oder 'konto/status/123'."""
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)(/status/\d+)?", url or "")
    if not m or m.group(1).lower() in {"i", "home", "search", "intent", "share"}:
        return ""
    return (m.group(1) + (m.group(2) or "")).lower()


def mc_von(p: dict) -> float:
    return float(p.get("marketCap") or p.get("fdv") or 0)


def liq_von(p: dict) -> float:
    return float((p.get("liquidity") or {}).get("usd") or 0)


def liq_bekannt(p: dict) -> bool:
    """Auf der Pump.fun-Kurve meldet DexScreener keine Liquidität: dann ist sie unbekannt, nicht null."""
    return (p.get("liquidity") or {}).get("usd") is not None


def hauptpaar(pairs: list[dict]) -> dict | None:
    """Paar mit der meisten Liquidität; ohne Liquiditätsangabe (Kurve) das Pump.fun-Paar."""
    pairs = [p for p in pairs if p.get("chainId") == "solana"]
    if not pairs:
        return None
    return max(pairs, key=lambda p: (liq_von(p), p.get("dexId") == "pumpfun"))


# ---------- 1. Kopie oder Original ----------

def kopien_rang(pairs: list[dict], name: str, symbol: str, um: float = 0) -> list[dict]:
    """Alle Solana-Coins mit gleichem Namen (oder gleichem Symbol und höchstens 48 h Abstand zu `um`), je Coin das beste Paar,
    sortiert nach Radar-Punktzahl (Marktwert; mit X-Link x1.6, ohne X-Link gedeckelt bei 50K und halbiert, weil Fake-Preise
    ohne Beleg häufig sind; bei Fake-Liquidität unter 5 % der MC nur ein Zehntel)."""
    n, s = norm(name), norm(symbol)
    best: dict[str, dict] = {}
    for p in pairs:
        if p.get("chainId") != "solana":
            continue
        b = p.get("baseToken") or {}
        gleicher_name = bool(n) and norm(b.get("name")) == n
        gleiches_symbol = bool(s) and len(s) >= 2 and norm(b.get("symbol")) == s
        if not gleicher_name and not (gleiches_symbol and abs((p.get("pairCreatedAt") or 0) / 1000 - um) <= SYMBOL_FENSTER):
            continue
        ca = b.get("address")
        if ca in best and liq_von(best[ca]["pair"]) >= liq_von(p):
            continue
        mc = mc_von(p)
        score = mc * 1.6 if x_link(p) else min(mc, 50_000) * 0.5
        if mc and liq_bekannt(p) and liq_von(p) < LIQ_ROT * mc:
            score *= 0.1   # Fake-Preis (z. B. 12 $ Liquidität bei 28K MC): der Marktwert zählt kaum
        best[ca] = {"ca": ca, "name": b.get("name"), "symbol": b.get("symbol"), "mc": mc, "liq": liq_von(p), "liq_bekannt": liq_bekannt(p), "x": x_link(p),
                    "erstellt": (p.get("pairCreatedAt") or 0) / 1000, "score": score, "pair": p}
    return sorted(best.values(), key=lambda c: -c["score"])


def fuehrer_problem(rang: list[dict]) -> str:
    """Wie narrativ.race.fuehrer_problem: '' wenn der Erste klar der echte ist, sonst der Grund."""
    if not rang:
        return "keine Coins gefunden"
    c = rang[0]
    if not c["x"]:
        return "kein X-Link auf dem führenden Coin"
    if len(rang) >= 2 and c["score"] < 2 * rang[1]["score"]:
        return "kein klarer Führender (der Zweite ist mehr als halb so stark)"
    if c["mc"] and c["liq_bekannt"] and c["liq"] < 0.10 * c["mc"]:
        return "Liquidität des Führenden unter 10 % der Market Cap"
    return ""


def kopie_urteil(ca: str, rang: list[dict]) -> dict:
    """status: allein / original / kopie / unklar, plus Liste für die Anzeige."""
    liste = [{k: v for k, v in c.items() if k != "pair"} for c in rang[:25]]
    if len(rang) <= 1:
        return {"status": "allein", "anzahl": len(rang), "liste": liste}
    ich = next((c for c in rang if c["ca"] == ca), None)
    # wiederverwendeter X-Link: hat ein FRÜHERER Coin denselben X-Link, ist dieser hier die Kopie
    if ich and x_schluessel(ich["x"]):
        frueher = [c for c in rang if c["ca"] != ca and x_schluessel(c["x"]) == x_schluessel(ich["x"]) and 0 < c["erstellt"] < ich["erstellt"]]
        if frueher:
            return {"status": "kopie", "anzahl": len(rang), "liste": liste, "original": frueher[0]["ca"], "grund": "x_wiederverwendet"}
    problem = fuehrer_problem(rang)
    if not problem:
        if rang[0]["ca"] == ca:
            return {"status": "original", "anzahl": len(rang), "liste": liste}
        return {"status": "kopie", "anzahl": len(rang), "liste": liste, "original": rang[0]["ca"], "grund": "anderer_fuehrt"}
    return {"status": "unklar", "anzahl": len(rang), "liste": liste, "grund": problem,
            "fuehrend": rang[0]["ca"], "ich_fuehre": bool(rang and rang[0]["ca"] == ca)}


# ---------- 3. Dev-Akte ----------

ERSTELL_LOG = re.compile(r"Program log: Instruction: Create(V2)?$")


def launches_aus_tx(txs: list[dict], dev: str) -> list[dict]:
    """Coins, die `dev` selbst erstellt hat (Pump.fun-Create, vom Dev signiert). txs: getTransactionsForAddress 'full', jsonParsed."""
    out, gesehen = [], set()
    for t in txs:
        meta = t.get("meta") or {}
        logs = meta.get("logMessages") or []
        if meta.get("err") or not any(ERSTELL_LOG.search(l) for l in logs):
            continue
        msg = (t.get("transaction") or {}).get("message") or {}
        keys = msg.get("accountKeys") or []
        if not keys or (keys[0].get("pubkey") if isinstance(keys[0], dict) else keys[0]) != dev:
            continue
        mint = None
        for ins in msg.get("instructions") or []:
            if ins.get("programId") == PUMP_PROGRAMM and ins.get("accounts"):
                mint = ins["accounts"][0]
                break
        if not mint:   # andere Plattform: neuer Mint, der vorher keinen Saldo hatte
            vor = {b["mint"] for b in meta.get("preTokenBalances") or []}
            neu = [b["mint"] for b in meta.get("postTokenBalances") or [] if b["mint"] not in vor and b["mint"] != SOL]
            mint = next((m for m in neu if m.endswith("pump")), neu[0] if neu else None)
        if mint and mint not in gesehen:
            gesehen.add(mint)
            out.append({"ca": mint, "zeit": t.get("blockTime") or 0})
    return out


def dev_handel(txs: list[dict], dev: str, ca: str) -> dict:
    """Was hat der Dev mit DIESEM Coin gemacht? Netto-SOL aus allen seinen Transaktionen, die seinen Bestand des Coins ändern
    (Erstellen, Kaufen, Verkaufen). Positiv = Gewinn. verkauft = Token, die er abgegeben hat."""
    sol, verkauft, n = 0.0, 0.0, 0
    for t in txs:
        meta = t.get("meta") or {}
        if meta.get("err"):
            continue
        def menge(liste):
            return sum(float((b.get("uiTokenAmount") or {}).get("uiAmount") or 0) for b in liste or [] if b.get("mint") == ca and b.get("owner") == dev)
        d_tok = menge(meta.get("postTokenBalances")) - menge(meta.get("preTokenBalances"))
        if d_tok == 0:
            continue
        keys = ((t.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
        idx = next((i for i, kk in enumerate(keys) if (kk.get("pubkey") if isinstance(kk, dict) else kk) == dev), None)
        if idx is None:
            continue
        sol += ((meta.get("postBalances") or [0])[idx] - (meta.get("preBalances") or [0])[idx]) / 1e9
        if d_tok < 0:
            verkauft += -d_tok
        n += 1
    return {"sol_netto": sol, "verkauft": verkauft, "txs": n}


def dev_zusammenfassung(launches: list[dict], ca: str) -> dict:
    """launches: [{ca, zeit, mc|None, name}] inkl. dem geprüften Coin. Zählt nur die ANDEREN Launches."""
    andere = [l for l in launches if l["ca"] != ca]
    tot = [l for l in andere if not l.get("mc") or l["mc"] < TOT_MC]
    best = max((l.get("mc") or 0 for l in andere), default=0)
    anteil_tot = len(tot) / len(andere) if andere else 0
    serie = len(andere) >= SERIE_MIN and anteil_tot >= SERIE_TOT
    return {"andere": len(andere), "tot": len(tot), "anteil_tot": anteil_tot, "best_mc": best, "serie": serie}


# ---------- Urteil ----------

def signal(stufe: str, de: str, en: str) -> dict:
    return {"stufe": stufe, "de": de, "en": en}


def urteil(sig: list[dict]) -> dict:
    """ROT bei mindestens einem roten Signal, GELB bei mindestens zwei gelben (oder einem gelben ohne grünes), sonst GRÜN.
    GRÜN heisst nie «sicher», nur «keine Warnsignale gefunden»."""
    rot = sum(s["stufe"] == "rot" for s in sig)
    gelb = sum(s["stufe"] == "gelb" for s in sig)
    gruen = sum(s["stufe"] == "gruen" for s in sig)
    if rot:
        return {"farbe": "rot", "de": "Finger weg", "en": "Stay away",
                "satz_de": f"{rot} rote{'s' if rot == 1 else ''} Warnsignal{'' if rot == 1 else 'e'} gefunden.",
                "satz_en": f"{rot} red flag{'' if rot == 1 else 's'} found."}
    if gelb >= 2 or (gelb and not gruen):
        return {"farbe": "gelb", "de": "Vorsicht", "en": "Caution",
                "satz_de": f"Kein rotes Signal, aber {gelb} Punkt{'' if gelb == 1 else 'e'} zum Aufpassen.",
                "satz_en": f"No red flag, but {gelb} thing{'' if gelb == 1 else 's'} to watch."}
    return {"farbe": "gruen", "de": "Keine Warnsignale gefunden", "en": "No red flags found",
            "satz_de": "Das heisst nicht «sicher». Memecoins bleiben Glücksspiel.",
            "satz_en": "That does not mean safe. Memecoins stay a gamble."}


def k(x: float) -> str:
    return f"{x / 1e6:,.1f}M $" if x >= 1e6 else f"{x / 1e3:,.1f}K $" if x >= 1e3 else f"{x:,.0f} $"


# ---------- Datenabfragen ----------

class Quelle:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http
        self.url = rpc_url()
        self.sem = asyncio.Semaphore(5)

    async def rpc(self, methode: str, params):
        """Mit Wiederholung bei 429 (Gratis-Stufe von Helius: ca. 10 Abfragen pro Sekunde)."""
        for versuch in range(5):
            async with self.sem:
                antwort = await self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": methode, "params": params}, timeout=25)
            if antwort.status_code == 429:
                await asyncio.sleep(0.6 * (versuch + 1))
                continue
            r = antwort.json()
            if "error" in r:
                if r["error"].get("code") == 429 or "rate" in str(r["error"].get("message", "")).lower():
                    await asyncio.sleep(0.6 * (versuch + 1))
                    continue
                raise RuntimeError(r["error"])
            return r["result"]
        raise RuntimeError("RPC überlastet")

    async def paare(self, cas: list[str]) -> list[dict]:
        out = []
        for i in range(0, len(cas), 30):
            try:
                out += (await self.http.get(f"{DS}/tokens/v1/solana/{','.join(cas[i:i + 30])}", timeout=15)).json() or []
            except Exception:
                pass
        return out

    async def suche(self, q: str) -> list[dict]:
        try:
            return (await self.http.get(f"{DS}/latest/dex/search", params={"q": q}, timeout=15)).json().get("pairs") or []
        except Exception:
            return []

    async def erste_tx(self, adresse: str) -> dict | None:
        """Erste Transaktion einer Adresse (Helius getTransactionsForAddress, aufsteigend)."""
        r = await self.rpc("getTransactionsForAddress", [adresse, {"sortOrder": "asc", "limit": 1, "transactionDetails": "full",
                                                                  "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
        d = r.get("data") or []
        return d[0] if d else None

    async def txs(self, adresse: str, seiten: int = 4) -> list[dict]:
        out, token = [], None
        for _ in range(seiten):
            par = {"limit": 100, "transactionDetails": "full", "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}
            if token:
                par["paginationToken"] = token
            r = await self.rpc("getTransactionsForAddress", [adresse, par])
            out += r.get("data") or []
            token = r.get("paginationToken")
            if not token or len(r.get("data") or []) < 100:
                break
        return out


def _absender(tx: dict, ziel: str) -> str | None:
    for ins in ((tx.get("transaction") or {}).get("message") or {}).get("instructions") or []:
        pi = ins.get("parsed") if isinstance(ins.get("parsed"), dict) else {}
        if ins.get("program") == "system" and pi.get("type") in ("transfer", "createAccount") and (pi.get("info") or {}).get("destination", (pi.get("info") or {}).get("newAccount")) == ziel:
            return pi["info"].get("source")
    return None


async def pruefe_vertrag(q: Quelle, ca: str) -> tuple[list[dict], dict]:
    info = {}
    try:
        acc = (await q.rpc("getAccountInfo", [ca, {"encoding": "jsonParsed"}]))["value"]
        d = acc["data"]["parsed"]["info"]
        info = {"mint_recht": bool(d.get("mintAuthority")), "freeze_recht": bool(d.get("freezeAuthority")),
                "token2022": acc.get("owner") == "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb", "decimals": d.get("decimals")}
        ext = {e.get("extension"): e.get("state") or {} for e in d.get("extensions") or []}
    except Exception:
        return [signal("gelb", "Vertrag nicht lesbar (Mint/Freeze nicht geprüft).", "Contract not readable (mint/freeze not checked).")], info
    s = []
    if info["mint_recht"]:
        s.append(signal("rot", "Der Ersteller kann jederzeit neue Coins drucken (Mint-Recht aktiv).", "The creator can mint new tokens at any time (mint authority active)."))
    if info["freeze_recht"]:
        s.append(signal("rot", "Der Ersteller kann deine Coins einfrieren (Freeze-Recht aktiv).", "The creator can freeze your tokens (freeze authority active)."))
    if (ext.get("permanentDelegate") or {}).get("delegate"):
        s.append(signal("rot", "Token-2022 mit «Permanent Delegate»: jemand kann Coins aus deiner Wallet nehmen.", "Token-2022 with a permanent delegate: someone can take tokens out of your wallet."))
    fee = ext.get("transferFeeConfig") or {}
    bp = int(((fee.get("newerTransferFee") or {}).get("transferFeeBasisPoints")) or 0)
    if bp >= 100:
        s.append(signal("rot" if bp >= 500 else "gelb", f"Bei jedem Transfer gehen {bp / 100:.0f} % als Gebühr weg.", f"Every transfer takes a {bp / 100:.0f} % fee."))
    if not s:
        s.append(signal("gruen", "Kein Mint- oder Freeze-Recht: niemand kann neue Coins drucken oder deine einfrieren.", "No mint or freeze authority: nobody can print more tokens or freeze yours."))
    return s, info


async def pruefe_holder(q: Quelle, ca: str) -> tuple[list[dict], dict]:
    """Top-Holder (ohne Pool/Kurve) und Funding-Cluster (erste SOL der Top-Holder von derselben Wallet)."""
    try:
        sup = float((await q.rpc("getTokenSupply", [ca]))["value"]["uiAmount"])
        la = (await q.rpc("getTokenLargestAccounts", [ca]))["value"]
    except Exception:
        return [signal("gelb", "Holder nicht prüfbar.", "Holders could not be checked.")], {}
    rot, txt = holder_analyse([float(a["uiAmount"] or 0) for a in la], sup)
    info = {"text": txt}
    s = [signal("rot", f"Holder: {r}.", f"Holders: {_en_holder(r)}.") for r in rot]
    if not rot and txt != "Holder nicht prüfbar":
        s.append(signal("gruen", f"Holder verteilt ({txt}).", f"Holders spread out ({_en_holder(txt)})."))
    if not hat_helius():
        s.append(signal("gelb", "Funding-Cluster nicht geprüft (kein Helius-Schlüssel).", "Funding clusters not checked (no Helius key)."))
        return s, info
    try:
        top = la[1:13]
        accs = (await q.rpc("getMultipleAccounts", [[a["address"] for a in top], {"encoding": "jsonParsed"}]))["value"]
        anteile: dict[str, float] = {}
        for a, acc in zip(top, accs):
            try:
                o = acc["data"]["parsed"]["info"]["owner"]
            except (KeyError, TypeError):
                continue
            anteile[o] = anteile.get(o, 0) + float(a["uiAmount"] or 0) / sup
        sem = asyncio.Semaphore(6)

        async def quelle(o):
            async with sem:
                try:
                    tx = await q.erste_tx(o)
                    return _absender(tx, o) if tx else None
                except Exception:
                    return None
        owners = list(anteile)
        funder = {o: f for o, f in zip(owners, await asyncio.gather(*[quelle(o) for o in owners])) if f and f != o}
        if len(funder) < 4:
            s.append(signal("gelb", "Funding-Cluster nicht prüfbar (zu wenige Daten).", "Funding clusters not checkable (too little data)."))
            return s, info
        frot, finfo = fund_analyse(funder, anteile)
        info["funding"] = finfo
        from collections import Counter
        quelle_n = Counter(funder.values()).most_common(1)[0]
        info["funding_quelle"] = quelle_n[0]
        if frot:
            m = re.search(r"(\d+) Top-Holder mit derselben Geldquelle, zusammen (\d+) %", frot[0])
            n_, p_ = (m.group(1), m.group(2)) if m else ("?", "?")
            s.append(signal("rot", f"Funding-Cluster: {n_} Top-Holder haben ihr erstes Geld von derselben Wallet bekommen, zusammen {p_} % des Supplys. Das ist oft eine Person mit vielen Wallets.",
                            f"Funding cluster: {n_} top holders got their first SOL from the same wallet, together {p_} % of supply. Often one person with many wallets."))
        else:
            s.append(signal("gruen", f"Kein Funding-Cluster: die Top-Holder haben verschiedene Geldquellen ({len(set(funder.values()))} Quellen).",
                            f"No funding cluster: top holders were funded from different sources ({len(set(funder.values()))} sources)."))
    except Exception:
        s.append(signal("gelb", "Funding-Cluster nicht prüfbar.", "Funding clusters not checkable."))
    return s, info


def _en_holder(t: str) -> str:
    return (t.replace("Top 10 halten", "top 10 hold").replace("ein Wallet hält", "one wallet holds").replace("grösstes Wallet", "largest wallet")
             .replace("Top-Wallets halten fast gleiche Beträge, zusammen", "top wallets hold almost equal amounts, together")
             .replace("(gebündelt?)", "(bundled?)"))


async def pruefe_dev(q: Quelle, ca: str) -> tuple[list[dict], dict]:
    if not hat_helius():
        return [signal("gelb", "Dev-Akte nicht geprüft (kein Helius-Schlüssel).", "Dev history not checked (no Helius key).")], {}
    try:
        tx = await q.erste_tx(ca)
        keys = tx["transaction"]["message"]["accountKeys"]
        dev = keys[0]["pubkey"] if isinstance(keys[0], dict) else keys[0]
    except Exception:
        return [signal("gelb", "Ersteller nicht gefunden.", "Creator not found.")], {}
    info: dict = {"dev": dev, "erstellt": tx.get("blockTime")}
    s = []
    try:
        dev_txs = await q.txs(dev)
        info["handel"] = dev_handel(dev_txs, dev, ca)
        launches = launches_aus_tx(dev_txs, dev)
        if ca not in {l["ca"] for l in launches}:
            launches.append({"ca": ca, "zeit": tx.get("blockTime") or 0})
        paare = await q.paare([l["ca"] for l in launches[:60]])
        best: dict[str, dict] = {}
        for p in paare:
            a = (p.get("baseToken") or {}).get("address")
            if a and (a not in best or liq_von(p) > liq_von(best[a])):
                best[a] = p
        for l in launches:
            p = best.get(l["ca"])
            l["mc"] = mc_von(p) if p else None
            l["name"] = ((p or {}).get("baseToken") or {}).get("name") or ""
            l["symbol"] = ((p or {}).get("baseToken") or {}).get("symbol") or ""
        z = dev_zusammenfassung(launches, ca)
        info.update(z)
        info["launches"] = sorted(launches, key=lambda l: -l["zeit"])[:30]
        if z["serie"]:
            s.append(signal("rot", f"Serien-Launcher: diese Dev-Wallet hat {z['andere']} andere Coins gestartet, {z['tot']} davon sind tot.",
                            f"Serial launcher: this dev wallet launched {z['andere']} other coins, {z['tot']} of them are dead."))
        elif z["andere"] >= 2 and z["anteil_tot"] >= 0.5:
            s.append(signal("gelb", f"Der Dev hat schon {z['andere']} andere Coins gestartet, {z['tot']} davon tot.",
                            f"The dev already launched {z['andere']} other coins, {z['tot']} of them dead."))
        elif z["andere"] == 0:
            s.append(signal("gruen", "Erster Coin dieser Dev-Wallet (in den letzten 400 Transaktionen).", "First coin from this dev wallet (in its last 400 transactions)."))
        elif z["tot"] == z["andere"]:
            s.append(signal("gelb", f"Der Dev hat schon {z['andere']} anderen Coin gestartet, und der ist tot.",
                            f"The dev already launched {z['andere']} other coin, and it is dead."))
        else:
            s.append(signal("gruen", f"Dev hat {z['andere']} andere Coins gestartet, der beste erreichte {k(z['best_mc'])}.",
                            f"Dev launched {z['andere']} other coins, the best one reached {k(z['best_mc'])}."))
    except Exception:
        s.append(signal("gelb", "Frühere Launches des Devs nicht prüfbar.", "Dev's past launches not checkable."))
    try:
        r = await q.rpc("getTokenAccountsByOwner", [dev, {"mint": ca}, {"encoding": "jsonParsed"}])
        menge = sum(float(a["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0) for a in r["value"])
        sup = float((await q.rpc("getTokenSupply", [ca]))["value"]["uiAmount"])
        info["dev_anteil"] = menge / sup if sup else 0
        gewinn = (info.get("handel") or {}).get("sol_netto", 0)
        if menge == 0 and (info.get("handel") or {}).get("verkauft") and gewinn >= 1:
            s.append(signal("rot", f"Der Dev hat alles verkauft und dabei etwa {gewinn:.1f} SOL Gewinn gemacht.",
                            f"The dev sold everything and made about {gewinn:.1f} SOL profit."))
        elif menge == 0:
            s.append(signal("gelb", "Der Dev hält keine eigenen Coins mehr (verkauft oder weitergegeben).", "The dev holds none of the coin anymore (sold or moved)."))
        elif info["dev_anteil"] >= 0.10:
            s.append(signal("rot", f"Der Dev hält noch {info['dev_anteil']:.0%} des Supplys und kann jederzeit abladen.", f"The dev still holds {info['dev_anteil']:.0%} of supply and can dump at any time."))
    except Exception:
        pass
    return s, info


async def pruefe_bundle(q: Quelle, pair: dict) -> list[dict]:
    try:
        trades = [t["attributes"] for t in (await q.http.get(f"{GT}/pools/{pair['pairAddress']}/trades", timeout=15)).json()["data"]]
    except Exception:
        return []
    t = cluster_text(trades)
    if not t:
        return []
    m = re.search(r"(\d+) verschiedene Wallets (kaufen|verkaufen)", t)
    n, art = (m.group(1), m.group(2)) if m else ("?", "kaufen")
    return [signal("gelb", f"{n} verschiedene Wallets {art} in derselben Sekunde (Bundle oder verbundene Wallets möglich).",
                   f"{n} different wallets {'buy' if art == 'kaufen' else 'sell'} in the same second (bundle or linked wallets possible).")]


def liq_signale(pair: dict, pairs: list[dict]) -> list[dict]:
    mc, liq = mc_von(pair), liq_von(pair)
    s = []
    # Fake-Pool: ein Nebenpaar mit fast keiner Liquidität zeigt einen viel höheren Preis (Trick wie bei GPT-ADA: 12 $ Liquidität, 28K MC)
    fake = [p for p in pairs if p is not pair and p.get("chainId") == "solana" and liq_bekannt(p) and mc_von(p) > max(3 * mc, 5_000)
            and liq_von(p) < LIQ_ROT * mc_von(p)]
    if fake:
        f = max(fake, key=mc_von)
        s.append(signal("gelb", f"Fake-Pool: ein Nebenpaar mit nur {k(liq_von(f))} Liquidität zeigt {k(mc_von(f))} Market Cap. Echt sind etwa {k(mc)}.",
                        f"Fake pool: a side pair with only {k(liq_von(f))} liquidity shows {k(mc_von(f))} market cap. The real value is about {k(mc)}."))
    if mc <= 0:
        return s
    if not liq_bekannt(pair):
        if pair.get("dexId") == "pumpfun":
            s.append(signal("gruen", "Noch auf der Pump.fun-Kurve: Kaufen und Verkaufen läuft über die Kurve, der Preis ist echt.",
                            "Still on the pump.fun bonding curve: buys and sells go through the curve, the price is real."))
        else:
            s.append(signal("gelb", "Liquidität unbekannt.", "Liquidity unknown."))
        return s
    qt = liq / mc
    if qt < LIQ_ROT:
        return s + [signal("rot", f"Fake-Liquidität: nur {k(liq)} Liquidität bei {k(mc)} Market Cap ({qt:.1%}). Der Preis ist nicht echt, verkaufen geht kaum.",
                       f"Fake liquidity: only {k(liq)} liquidity at {k(mc)} market cap ({qt:.1%}). The price is not real, you can barely sell.")]
    if qt < LIQ_GELB:
        return s + [signal("gelb", f"Wenig Liquidität: {k(liq)} bei {k(mc)} Market Cap ({qt:.0%}).", f"Thin liquidity: {k(liq)} at {k(mc)} market cap ({qt:.0%}).")]
    return s + [signal("gruen", f"Liquidität passt: {k(liq)} bei {k(mc)} Market Cap ({qt:.0%}).", f"Liquidity looks fine: {k(liq)} at {k(mc)} market cap ({qt:.0%}).")]


def kopie_signale(kp: dict, name: str) -> list[dict]:
    st, n = kp["status"], kp["anzahl"]
    if st == "allein":
        return [signal("gruen", "Kein anderer Coin mit diesem Namen gefunden.", "No other coin with this name found.")]
    if st == "original":
        return [signal("gruen", f"Wahrscheinlich das Original: führt klar vor {n - 1} gleichnamigen Coins (X-Link, Vorsprung, Liquidität).",
                       f"Probably the original: clearly leads {n - 1} coins with the same name (X link, lead, liquidity).")]
    if st == "kopie":
        if kp.get("grund") == "x_wiederverwendet":
            return [signal("rot", f"Kopie: ein früherer Coin «{name}» nutzt schon denselben X-Link. Original: {kp['original']}",
                           f"Copy: an earlier «{name}» coin already uses the same X link. Original: {kp['original']}")]
        return [signal("rot", f"Wahrscheinlich eine Kopie: es gibt {n} Coins «{name}», ein anderer führt klar. Original: {kp['original']}",
                       f"Probably a copy: there are {n} «{name}» coins and another one clearly leads. Original: {kp['original']}")]
    if kp.get("ich_fuehre"):
        return [signal("gelb", f"{n} Coins heissen «{name}». Dieser führt, aber nicht klar genug, um sicher das Original zu sein.",
                       f"{n} coins are called «{name}». This one leads, but not clearly enough to be sure it is the original.")]
    return [signal("gelb", f"{n} Coins heissen «{name}», und dieser ist nicht der führende. Gut möglich, dass es eine Kopie ist.",
                   f"{n} coins are called «{name}» and this one is not the leader. It may well be a copy.")]


# ---------- Hauptfunktion ----------

async def pruefe(ca: str, http: httpx.AsyncClient | None = None) -> dict:
    ca = (ca or "").strip()
    if not gueltige_ca(ca):
        return {"fehler": "ungueltige_ca"}
    eigen = http is None
    http = http or httpx.AsyncClient(headers={"user-agent": "coincheck/0.1"})
    try:
        q = Quelle(http)
        pairs = await q.paare([ca])
        pair = hauptpaar(pairs)
        if not pair:
            return {"fehler": "kein_handel", "ca": ca}
        b = pair["baseToken"]
        name, symbol = b.get("name") or "", b.get("symbol") or ""
        auf_kurve, _, pct = kurve_von_paaren([p for p in pairs if p.get("chainId") == "solana"])
        suche = await q.suche(name)
        if norm(symbol) != norm(name):
            suche += await q.suche(symbol)
        rang = kopien_rang(suche + pairs, name, symbol, (pair.get("pairCreatedAt") or 0) / 1000)
        kp = kopie_urteil(ca, rang)
        (v_sig, v_info), (h_sig, h_info), (d_sig, d_info), b_sig = await asyncio.gather(
            pruefe_vertrag(q, ca), pruefe_holder(q, ca), pruefe_dev(q, ca), pruefe_bundle(q, pair))
        if (d_info.get("dev_anteil") or 0) >= 0.10:   # grösstes Konto war das Dev-Wallet, nicht der Pool: «verteilt» wäre falsch
            h_sig = [x for x in h_sig if not x["de"].startswith("Holder verteilt")]
        gruppen = {
            "kopie": kopie_signale(kp, name),
            "liquiditaet": liq_signale(pair, pairs),
            "dev": d_sig,
            "holder": h_sig + b_sig,
            "vertrag": v_sig,
        }
        alle = [s for g in gruppen.values() for s in g]
        alter_h = (time.time() - (pair.get("pairCreatedAt") or 0) / 1000) / 3600 if pair.get("pairCreatedAt") else None
        return {
            "ca": ca, "name": name, "symbol": symbol, "zeit": time.time(),
            "urteil": urteil(alle),
            "gruppen": gruppen,
            "markt": {"mc": mc_von(pair), "liq": liq_von(pair), "preis": float(pair.get("priceUsd") or 0), "dex": pair.get("dexId"),
                      "alter_h": alter_h, "auf_kurve": auf_kurve, "kurve_pct": pct, "x": x_link(pair),
                      "website": next((w.get("url") for w in (pair.get("info") or {}).get("websites", [])), ""),
                      "bild": (pair.get("info") or {}).get("imageUrl", ""), "vol_24h": float((pair.get("volume") or {}).get("h24") or 0)},
            "kopien": kp, "dev": d_info, "holder": h_info, "vertrag": v_info,
            "links": {"dexscreener": pair.get("url"), "bubblemaps": f"https://app.bubblemaps.io/sol/token/{ca}",
                      "solscan": f"https://solscan.io/token/{ca}", "dev": f"https://solscan.io/account/{d_info['dev']}" if d_info.get("dev") else ""},
            "helius": hat_helius(),
        }
    finally:
        if eigen:
            await http.aclose()


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(asyncio.run(pruefe(sys.argv[1])), indent=1, ensure_ascii=False, default=str))
