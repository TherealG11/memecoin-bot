"""Holder-Prüfung: sind die grössten Wallets auffällig gebündelt? Gibt (rote Signale, Info) zurück.
Rot, wenn: (a) die Top 10 (ohne den grössten Eintrag, meist Pool/Kurve) >= 45 % halten, (b) >= 8 der Top-15-Wallets mit zusammen >= 15 % auffällig gleiche Beträge
halten (±8 %, typisch für gebündelte Wallets, «10 Wallets mit je ~2K»), (c) ein einzelnes Wallet (ohne Pool) >= 15 % hält.
Nicht prüfbar = kein rotes Signal, aber die Info sagt es. Kauft/verkauft nie."""
from __future__ import annotations

import os
from statistics import median

import httpx


def analyse(amounts: list[float], supply: float) -> tuple[list[str], str]:
    """amounts: Beträge der grössten Token-Konten, absteigend. Der grösste Eintrag zählt als Pool/Kurve und fällt raus."""
    if supply <= 0 or len(amounts) < 6:
        return [], "Holder nicht prüfbar"
    rest = amounts[1:20]
    shares = [a / supply for a in rest]
    rot = []
    top10 = sum(shares[:10])
    if top10 >= 0.45:
        rot.append(f"Top 10 halten {top10:.0%}")
    if shares and shares[0] >= 0.15:
        rot.append(f"ein Wallet hält {shares[0]:.0%}")
    if len(rest) >= 8:
        med = median(rest[:15])
        grp = [a for a in rest[:15] if med and abs(a - med) / med <= 0.08]
        gleich, anteil = len(grp), sum(grp) / supply
        # nur grosse Gruppen: >= 8 gleiche Wallets UND zusammen >= 15 % (Axiom-Richtwert Bundles <= 15-20 %)
        if gleich >= 8 and anteil >= 0.15:
            rot.append(f"{gleich} Top-Wallets halten fast gleiche Beträge, zusammen {anteil:.0%} (gebündelt?)")
    return rot, f"Top 10 {top10:.0%}, grösstes Wallet {shares[0]:.0%}" if shares else "Holder nicht prüfbar"


FUND_MIN_GRUPPE, FUND_MIN_ANTEIL_ZWEI = 3, 0.08   # >= 3 Top-Holder mit derselben Geldquelle, oder 2 mit zusammen >= 8 % = ein Cluster
_FUND_CACHE: dict[str, tuple[float, tuple[list[str], str]]] = {}


def fund_analyse(funder: dict[str, str], anteile: dict[str, float]) -> tuple[list[str], str]:
    """funder: Halter -> Wallet, das ihm die ersten SOL geschickt hat. anteile: Halter -> Anteil am Supply (0..1)."""
    from collections import defaultdict
    gr = defaultdict(list)
    for h, f in funder.items():
        gr[f].append(h)
    if not gr:
        return [], "Geldquellen nicht prüfbar"
    best = max(gr.items(), key=lambda kv: (len(kv[1]), sum(anteile.get(h, 0) for h in kv[1])))
    n, anteil = len(best[1]), sum(anteile.get(h, 0) for h in best[1])
    info = (f"grösste Gruppe mit gleicher Geldquelle: {n} von {len(funder)} Top-Holdern, {anteil:.0%} des Supplys "
            f"(Quelle {best[0][:6]}…, {len(gr)} verschiedene Quellen)")
    if n >= FUND_MIN_GRUPPE or (n == 2 and anteil >= FUND_MIN_ANTEIL_ZWEI):
        return [f"Funding-Cluster: {n} Top-Holder mit derselben Geldquelle, zusammen {anteil:.0%}"], info
    return [], info


async def funding_cluster(http: httpx.AsyncClient, ca: str, url: str, max_holder: int = 12) -> tuple[list[str], str]:
    """Wer hat den Top-Holdern (ohne den grössten Eintrag = Pool/Kurve) ihre ersten SOL geschickt? Braucht Helius (viele Abfragen). Ergebnis 10 Min gemerkt."""
    import asyncio
    import time
    hit = _FUND_CACHE.get(ca)
    if hit and time.time() - hit[0] < 600:
        return hit[1]

    async def rpc(m, p):
        r = (await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=20)).json()
        return r["result"]
    try:
        sup = float((await rpc("getTokenSupply", [ca]))["value"]["uiAmount"])
        la = (await rpc("getTokenLargestAccounts", [ca]))["value"][1:max_holder + 1]
        accs = (await rpc("getMultipleAccounts", [[a["address"] for a in la], {"encoding": "jsonParsed"}]))["value"]
        anteile = {}
        for a, acc in zip(la, accs):
            try:
                owner = acc["data"]["parsed"]["info"]["owner"]
            except (KeyError, TypeError):
                continue
            anteile[owner] = anteile.get(owner, 0) + float(a["uiAmount"]) / sup
        sem = asyncio.Semaphore(4)

        async def quelle(owner):
            async with sem:
                try:
                    before, sig = None, None
                    for _ in range(3):   # bis 3000 Signaturen zurück, dann gilt die älteste gesehene
                        par = {"limit": 1000, **({"before": before} if before else {})}
                        sigs = await rpc("getSignaturesForAddress", [owner, par])
                        if not sigs:
                            break
                        sig = sigs[-1]["signature"]
                        if len(sigs) < 1000:
                            break
                        before = sig
                    if not sig:
                        return None
                    tx = await rpc("getTransaction", [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}])
                    for ins in tx["transaction"]["message"]["instructions"]:
                        pi = (ins.get("parsed") or {}) if isinstance(ins.get("parsed"), dict) else {}
                        if ins.get("program") == "system" and pi.get("type") == "transfer" and pi["info"].get("destination") == owner:
                            return pi["info"]["source"]
                except Exception:
                    return None
                return None
        owners = list(anteile)
        res = await asyncio.gather(*[quelle(o) for o in owners])
        funder = {o: f for o, f in zip(owners, res) if f and f != o}
        out = fund_analyse(funder, anteile) if len(funder) >= 4 else ([], "Geldquellen nicht prüfbar")
    except Exception:
        out = ([], "Geldquellen nicht prüfbar")
    _FUND_CACHE[ca] = (time.time(), out)
    return out


def bubblemap_link(ca: str) -> str:
    return f"https://app.bubblemaps.io/sol/token/{ca}"


async def cluster_zeile(http: httpx.AsyncClient, ca: str) -> str:
    """Eine Zeile für jede Meldung: Funding-Cluster-Ergebnis (aus dem 10-Min-Speicher, sonst frisch geholt) und Bubblemap-Link."""
    if not ca or ca.startswith("0x"):
        return ""
    link = f"Bubblemap: {bubblemap_link(ca)}"
    if not os.environ.get("HELIUS_API_KEY"):
        return f"Cluster: nicht geprüft (kein Helius-Schlüssel)\n{link}"
    try:
        rot, info = await funding_cluster(http, ca, "https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"])
    except Exception:
        return f"Cluster: nicht prüfbar\n{link}"
    return f"Cluster: {'ACHTUNG ' if rot else ''}{info}\n{link}"


async def pruefe(http: httpx.AsyncClient, ca: str) -> tuple[list[str], str]:
    url = ("https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"]) if os.environ.get("HELIUS_API_KEY") \
        else "https://api.mainnet-beta.solana.com"
    try:
        async def rpc(m, p):
            return (await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=20)).json()["result"]
        sup = float((await rpc("getTokenSupply", [ca]))["value"]["uiAmount"])
        la = (await rpc("getTokenLargestAccounts", [ca]))["value"]
        rot, info = analyse([float(a["uiAmount"]) for a in la], sup)
        if os.environ.get("HELIUS_API_KEY") and not rot:   # Funding-Cluster (InsightX/Bubblemaps-Art): gemeinsame Geldquelle der Top-Holder
            frot, finfo = await funding_cluster(http, ca, url)
            rot, info = rot + frot, f"{info}; {finfo}"
        return rot, info
    except Exception:
        return await _gt_fallback(http, ca)


_GT_LOCK = None
_CACHE: dict[str, tuple[float, tuple[list[str], str]]] = {}


async def _gt_fallback(http: httpx.AsyncClient, ca: str) -> tuple[list[str], str]:
    """Ersatz, wenn der RPC nicht antwortet (öffentlicher Solana-RPC drosselt im Actions-Lauf): Top-10-Anteil aus GeckoTerminal.
    GT rechnet den Pool/die Kurve mit, deshalb erst >= 85 % rot. Mit Wiederholung bei 429 (bis ca. 45 s), Pause zwischen Abfragen
    und 10 Min Zwischenspeicher, damit die Prüfung auch bei vielen gleichzeitigen Coins durchkommt."""
    import asyncio
    import random
    import time
    global _GT_LOCK
    if _GT_LOCK is None:
        _GT_LOCK = asyncio.Lock()
    hit = _CACHE.get(ca)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    for versuch in range(5):
        async with _GT_LOCK:
            try:
                r = await http.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{ca}/info", timeout=15)
                if r.status_code == 200:
                    a = r.json()["data"]["attributes"]
                    dist = (a.get("holders") or {}).get("distribution_percentage") or {}
                    n = (a.get("holders") or {}).get("count")
                    top10 = float(dist["top_10"])
                    rot = [f"Top 10 halten {top10:.0f} % (inkl. Pool)"] if top10 >= 85 else []
                    res = (rot, f"Top 10 {top10:.0f} % inkl. Pool (GeckoTerminal){f', {n} Holder' if n else ''}")
                    _CACHE[ca] = (time.time(), res)
                    return res
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                pass
            await asyncio.sleep(2.5)
        await asyncio.sleep(4 + versuch * 4 + random.random() * 3)
    return [], "Holder nicht prüfbar"


async def cluster(http: httpx.AsyncClient, ca: str) -> str:
    """Bundle-/Cluster-Warnung aus den letzten Trades: viele verschiedene Wallets, die in derselben Sekunde gleich handeln
    (wie beim Blubinu-Dump). Leer, wenn nichts auffällt oder nicht prüfbar. Nur Hinweis, kein Ausschluss."""
    try:
        base = "https://api.geckoterminal.com/api/v2/networks/solana"
        pools = (await http.get(f"{base}/tokens/{ca}/pools", timeout=15)).json()["data"]
        pool = max(pools, key=lambda p: float(p["attributes"].get("reserve_in_usd") or 0))["attributes"]["address"]
        trades = [t["attributes"] for t in (await http.get(f"{base}/pools/{pool}/trades", timeout=15)).json()["data"]]
        return cluster_text(trades)
    except Exception:
        return ""


def cluster_text(trades: list[dict], min_wallets: int = 5) -> str:
    from collections import defaultdict
    g = defaultdict(set)
    for t in trades:
        g[(t["block_timestamp"][:19], t["kind"])].add(t["tx_from_address"])
    hits = [(k, len(w)) for k, w in g.items() if len(w) >= min_wallets]
    if not hits:
        return ""
    (ts, kind), n = max(hits, key=lambda x: x[1])
    return (f"ACHTUNG Cluster: {n} verschiedene Wallets {'kaufen' if kind == 'buy' else 'verkaufen'} in derselben Sekunde ({ts[11:19]} UTC), "
            f"{len(hits)} solche Sekunden in den letzten Trades (Bundle/verbundene Wallets möglich)")
