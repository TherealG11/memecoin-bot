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


async def pruefe(http: httpx.AsyncClient, ca: str) -> tuple[list[str], str]:
    url = ("https://mainnet.helius-rpc.com/?api-key=" + os.environ["HELIUS_API_KEY"]) if os.environ.get("HELIUS_API_KEY") \
        else "https://api.mainnet-beta.solana.com"
    try:
        async def rpc(m, p):
            return (await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=20)).json()["result"]
        sup = float((await rpc("getTokenSupply", [ca]))["value"]["uiAmount"])
        la = (await rpc("getTokenLargestAccounts", [ca]))["value"]
        return analyse([float(a["uiAmount"]) for a in la], sup)
    except Exception:
        return [], "Holder nicht prüfbar"
