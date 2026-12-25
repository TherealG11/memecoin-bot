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
                    tx = await rpc("getTransaction", [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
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


BREIT_STICHPROBE, BREIT_MIN_AUFGELOEST, BREIT_MIN_GRUPPE, BREIT_MIN_ANTEIL = 40, 10, 6, 0.5
_BREIT_CACHE: dict[str, tuple[float, tuple[list[str], str]]] = {}
_RPC_NAECHSTER = 0.0
_RPC_ABSTAND = 0.14


def breit_analyse(funder: dict[str, str], eltern: dict[str, str] | None = None, anteile: dict[str, float] | None = None, organisch: int = 0) -> tuple[list[str], str]:
    """Hart (Amen 22.12.): finanziert EIN Wallet viele der geprüften Holder (Bundler-Stern in der Bubblemap), ist der Coin ein Scam, keine Meldung.
    Rot ab >= 6 Holdern von derselben Quelle UND >= 50 % der aufgelösten Stichprobe (mindestens 12 aufgelöst)."""
    from collections import Counter
    gesamt = len(funder) + organisch   # organisch = alte, aktive Wallets (>= 1000 Transaktionen oder älter als 7 Tage): keine frischen Bundle-Wallets
    if gesamt < BREIT_MIN_AUFGELOEST or not funder and not organisch:
        return [], f"breiter Funding-Check nicht prüfbar (nur {gesamt} Wallets eingeordnet)"
    if not funder:   # alle eingeordneten Wallets alt/organisch: nichts Verdächtiges
        return [], f"breiter Funding-Check: grösste Quelle - finanziert 0 von {gesamt} geprüften Holdern ({organisch} alte Wallets)"
    eltern = eltern or {}
    # verbundene Zentren: Quellen, die selbst von derselben Wallet finanziert wurden, zählen als eine Gruppe
    quelle, n = Counter(eltern.get(f, f) for f in funder.values()).most_common(1)[0]
    anteil = sum((anteile or {}).get(o, 0.0) for o, f in funder.items() if eltern.get(f, f) == quelle)
    info = (f"breiter Funding-Check: grösste Quelle {quelle[:6]}… finanziert {n} von {gesamt} geprüften Holdern ({organisch} alte Wallets)"
            + (f", zusammen {anteil:.0%} des Supplys" if anteil else ""))
    if (n >= BREIT_MIN_GRUPPE and n / gesamt >= BREIT_MIN_ANTEIL) or (n >= 3 and anteil >= 0.30):
        return [f"Bundler: eine Wallet ({quelle[:6]}…, direkt oder über verbundene Zentren) finanziert {n} von {gesamt} Holdern"], info
    return [], info


KOHORTE_FENSTER_S, KOHORTE_MIN, KOHORTE_ANTEIL = int(1.5 * 86400), 8, 0.25


def kohorte(zeiten: list[float]) -> tuple[int, int]:
    """(grösste Zahl von Wallets, deren älteste abrufbare Transaktion in ein Zeitfenster von 1,5 Tagen fällt, Zahl der Wallets mit Zeit).
    Bot-Farmen legen ihre Wallets gleichzeitig an und handeln gleich viel: LION 25 von 40, SCORE ca. 16 von 40, Munara (echt) höchstens 4 von 40."""
    z = sorted(t for t in zeiten if t)
    best, j = 0, 0
    for i in range(len(z)):
        while z[i] - z[j] > KOHORTE_FENSTER_S:
            j += 1
        best = max(best, i - j + 1)
    return best, len(z)


async def breit_cluster(http: httpx.AsyncClient, ca: str, url: str) -> tuple[list[str], str]:
    """Stichprobe über viele Holder (nicht nur die Top 12): die 30 grössten (ohne den grössten Eintrag = Pool/Kurve) plus 30 zufällige übrige.
    Braucht Helius (getTokenAccounts, viele Abfragen). 10 Min gemerkt."""
    import asyncio
    import random
    import time
    hit = _BREIT_CACHE.get(ca)
    if hit and time.time() - hit[0] < 600:
        return hit[1]

    async def rpc(m, p):
        global _RPC_NAECHSTER
        for versuch in range(5):   # Helius-Ratenlimit: gleichmässig ~7 Abfragen/s für alle Prüfungen zusammen, bei 429/Fehler warten und neu
            jetzt = time.monotonic()
            warte = max(0.0, _RPC_NAECHSTER - jetzt)
            _RPC_NAECHSTER = max(jetzt, _RPC_NAECHSTER) + _RPC_ABSTAND
            await asyncio.sleep(warte)
            r = await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=25)
            if r.status_code == 429:
                await asyncio.sleep(1.5 * (versuch + 1))
                continue
            j = r.json()
            if "result" in j:
                return j["result"]
            if "error" in j and "not found" in str(j["error"]).lower():
                return None
            await asyncio.sleep(1.0 * (versuch + 1))
        raise RuntimeError("RPC nicht erreichbar")
    try:
        res = await rpc("getTokenAccounts", {"mint": ca, "limit": 1000, "page": 1})
        konten = sorted(((float(a.get("amount") or 0), a["owner"]) for a in res.get("token_accounts", []) if a.get("owner")), reverse=True)
        gesamt = sum(amt for amt, _ in konten) or 1.0
        anteile = {}
        for amt, o in konten:
            anteile[o] = anteile.get(o, 0.0) + amt / gesamt
        owners = [o for amt, o in konten if amt > 0]   # auch der grösste Eintrag: finanziert die Hub-Wallet ihn, zählt er als Bundler-Anteil (Pool hat keine Geldquelle, fällt von selbst raus)
        probe = owners[:BREIT_STICHPROBE // 2]
        rest = owners[BREIT_STICHPROBE // 2:]
        probe += random.sample(rest, min(len(rest), BREIT_STICHPROBE // 2))
        sem = asyncio.Semaphore(8)
        fehler: dict[str, int] = {}
        zeiten: dict[str, float] = {}

        async def quelle(owner, tief=False):
            async with sem:
                try:
                    sigs, before = [], None
                    for _ in range(3 if tief else 1):   # Zentren sind aktiv: dort bis 3000 Signaturen zurück
                        seite = await rpc("getSignaturesForAddress", [owner, {"limit": 1000, **({"before": before} if before else {})}])
                        sigs = seite or sigs
                        if not seite or len(seite) < 1000:
                            break
                        before = seite[-1]["signature"]
                    if not tief and sigs and sigs[-1].get("blockTime"):
                        zeiten[owner] = float(sigs[-1]["blockTime"])
                    if not tief and (len(sigs) >= 1000 or (sigs and sigs[-1].get("blockTime") and sigs[-1]["blockTime"] < time.time() - 7 * 86400)):
                        return "alt"   # alte, aktive Wallet: kein frisches Bundle-Wallet
                    if not sigs:
                        return None
                    tx = await rpc("getTransaction", [sigs[-1]["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
                    inst = list(tx["transaction"]["message"]["instructions"])
                    for inner in (tx.get("meta") or {}).get("innerInstructions") or []:   # Verteil-Programme überweisen oft «innen»
                        inst += inner.get("instructions") or []
                    for ins in inst:
                        pi = ins.get("parsed") if isinstance(ins.get("parsed"), dict) else {}
                        if ins.get("program") == "system" and pi.get("type") in ("transfer", "transferWithSeed") and pi["info"].get("destination") == owner:
                            return pi["info"]["source"]
                    # Rückfall: Wallet hat SOL bekommen, Zahler der Transaktion = Geldquelle
                    keys = [k["pubkey"] if isinstance(k, dict) else k for k in tx["transaction"]["message"]["accountKeys"]]
                    if owner in keys and keys[0] != owner:
                        i, meta = keys.index(owner), tx.get("meta") or {}
                        if meta.get("postBalances", [0] * (i + 1))[i] > meta.get("preBalances", [0] * (i + 1))[i]:
                            return keys[0]
                except Exception as e:
                    fehler[type(e).__name__] = fehler.get(type(e).__name__, 0) + 1
                    return None
                return None
        res2 = await asyncio.gather(*[quelle(o) for o in probe])
        organisch = sum(1 for f in res2 if f == "alt")
        funder = {o: f for o, f in zip(probe, res2) if f and f != "alt" and f != o}
        from collections import Counter
        hubs = [q for q, c in Counter(funder.values()).most_common(8) if c >= 2]
        el = await asyncio.gather(*[quelle(h, True) for h in hubs])
        out = breit_analyse(funder, {h: e for h, e in zip(hubs, el) if e and e not in (h, "alt")}, anteile, organisch)
        kn, km = kohorte(list(zeiten.values()))
        if km >= BREIT_MIN_AUFGELOEST and kn >= KOHORTE_MIN and kn / km >= KOHORTE_ANTEIL:   # gleichzeitig angelegte/aktive Wallets = Bot-Farm
            out = ([f"Wallet-Kohorte: {kn} von {km} Holdern mit fast gleichem Wallet-Alter (Bot-Farm)"] + out[0], out[1] + f"; Kohorte {kn}/{km}")
        print(f"[holder] {ca}: Kohorte {kohorte(list(zeiten.values()))}, Stichprobe {len(probe)}, Quellen aufgelöst {len(funder)}, alte Wallets {organisch}, Fehler {fehler}", flush=True)
    except Exception as e:
        print(f"[holder] breiter Funding-Check Fehler {type(e).__name__} {e}", flush=True)
        return [], "breiter Funding-Check FEHLGESCHLAGEN (Bundler nicht ausgeschlossen)"
    print(f"[holder] {ca}: {out[1]}", flush=True)
    if not out[0] and "nicht prüfbar" in out[1]:
        return out   # nicht merken: beim nächsten Mal neu versuchen
    _BREIT_CACHE[ca] = (time.time(), out)
    return out


WALLET_MIN, WALLET_KOHORTE = 20, 0.25                  # erst ab 20 Wallets mit bekanntem Datum; >= 25 % gleichzeitig zum ersten Mal finanziert
WALLET_GRUPPE = 3                                      # ab so vielen Holdern mit derselben Geldquelle zählt sie als Gruppe
WALLET_GRUPPEN_MAX, WALLET_GRUPPEN_ANTEIL = 40, 0.25   # so viele der Top 100 in Gruppen, oder Gruppen halten so viel des Supplys
_WALLET_CACHE: dict[str, tuple[float, tuple[list[str], str]]] = {}


def wallet_analyse(holders: list[dict], supply: float | None) -> tuple[list[str], str]:
    """holders: die Top 100 von Jupiter, je Wallet mit Geldquelle und Zeitpunkt der ersten Einzahlung. Pools (mit «tags») zählen nicht.
    Schwellen aus 128 Coins vom 25.12.2026: Bot-Farmen 29-100 % gleichzeitig finanziert (WHATX 88/88, SANT 96/99, JESUS 59/99, DSI 29/99),
    normale Coins fast immer unter 15 % (SOU 3/96, Pilly 3/84). Ohne supply wird der Anteil der Gruppen nicht geprüft."""
    from collections import defaultdict
    from datetime import datetime
    zeiten, gruppen, n = [], defaultdict(list), 0
    for h in holders:
        if h.get("tags"):
            continue
        n += 1
        a = h.get("addressInfo") or {}
        if a.get("fundingBlockTime"):
            zeiten.append(datetime.fromisoformat(a["fundingBlockTime"].replace("Z", "+00:00")).timestamp())
        if a.get("fundingAddress"):
            gruppen[a["fundingAddress"]].append(float(h.get("amount") or 0))
    gleich, datiert = kohorte(zeiten)
    if datiert < WALLET_MIN:
        return [], f"Wallet-Check nicht prüfbar (nur {datiert} Wallets mit Datum)"
    gross = [g for g in gruppen.values() if len(g) >= WALLET_GRUPPE]
    in_gruppen = sum(len(g) for g in gross)
    anteil = sum(sum(g) for g in gross) / supply if supply else 0.0
    rot = []
    if gleich / datiert >= WALLET_KOHORTE:
        rot.append(f"Bot-Farm: {gleich} von {datiert} Top-Wallets fast gleichzeitig zum ersten Mal finanziert")
    if in_gruppen >= WALLET_GRUPPEN_MAX or anteil >= WALLET_GRUPPEN_ANTEIL:
        rot.append(f"Bundler: {in_gruppen} von {n} Top-Wallets teilen sich Geldquellen" + (f", zusammen {anteil:.0%} des Supplys" if supply else ""))
    return rot, (f"Wallet-Check Top {n}: {gleich}/{datiert} gleichzeitig finanziert, {in_gruppen} mit geteilter Geldquelle"
                 + (f" ({anteil:.0%} des Supplys)" if supply else ""))


async def wallet_check(http: httpx.AsyncClient, ca: str, supply: float | None = None) -> tuple[list[str], str]:
    """Eine kostenlose Jupiter-Abfrage statt rund 100 Helius-Abfragen, deshalb vor den teuren Checks. Fällt sie aus, ist das kein rotes Signal:
    funding_cluster und breit_cluster prüfen dann wie bisher. Ergebnis 10 Min gemerkt."""
    import time
    hit = _WALLET_CACHE.get(ca)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        r = await http.get(f"https://datapi.jup.ag/v1/holders/{ca}", timeout=15)
        r.raise_for_status()
        out = wallet_analyse(r.json().get("holders") or [], supply)
    except Exception as e:
        print(f"[holder] Wallet-Check Fehler {type(e).__name__} {e}", flush=True)
        return [], "Wallet-Check nicht prüfbar"
    if "nicht prüfbar" not in out[1]:
        _WALLET_CACHE[ca] = (time.time(), out)
    return out


async def breit_tor(http: httpx.AsyncClient, ca: str) -> tuple[bool, str]:
    """Strenger Modus (Amen 22.12.): gemeldet wird nur, wenn der breite Bundler-Check erfolgreich lief UND sauber war. Im Zweifel nicht melden.
    Gibt (durchgelassen, Grund) zurück. Ohne Helius-Schlüssel nie durchgelassen."""
    if os.environ.get("STRENG", "an").lower() == "aus":
        return True, "strenger Modus aus"
    if not os.environ.get("HELIUS_API_KEY"):
        return False, "kein Helius-Schlüssel"
    wrot, _ = await wallet_check(http, ca)
    if wrot:
        return False, wrot[0]
    rot, info = await breit_cluster(http, ca, "https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"])
    if rot:
        return False, rot[0]
    if "grösste Quelle" not in info:
        return False, info
    return True, info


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
        if not rot:   # Bot-Farm oder geteilte Geldquellen unter den Top 100: billig, deshalb vor den Helius-Checks
            rot, winfo = await wallet_check(http, ca, sup)
            info = f"{info}; {winfo}"
        if os.environ.get("HELIUS_API_KEY") and not rot:   # Funding-Cluster (InsightX/Bubblemaps-Art): gemeinsame Geldquelle der Top-Holder
            frot, finfo = await funding_cluster(http, ca, url)
            rot, info = rot + frot, f"{info}; {finfo}"
            if not rot:   # Bundler-Stern: ein Wallet finanziert viele Holder (breite Stichprobe)
                brot, binfo = await breit_cluster(http, ca, url)
                if not brot and ("nicht prüfbar" in binfo or "FEHLGESCHLAGEN" in binfo):   # Amen 22.12.: Bundler nicht ausgeschlossen = keine Meldung
                    brot = ["Bundler-Check nicht möglich, deshalb nicht gemeldet"]
                rot, info = rot + brot, f"{info}; {binfo}"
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
