"""Watchlist guter Devs: startet eine gelistete Wallet einen neuen Coin, kommt sofort eine Meldung mit CA (Einstufung HOCH).
Liste in narrativ/devs.json. Eintrag = volle Wallet-Adresse oder gekürzt «abcd…wxyz» (Anfang/Ende wie bei GMGN)."""
from __future__ import annotations

import json
import os

_PFAD = os.path.join(os.path.dirname(__file__), "devs.json")
MARKER = "Dev auf Watchlist"


def lade(pfad: str = _PFAD) -> list[dict]:
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f).get("devs", [])
    except (OSError, ValueError):
        return []


def treffer(wallet: str, devs: list[dict] | None = None) -> dict | None:
    """Der Listeneintrag, der zu dieser Wallet passt (voll oder gekürzt), sonst None."""
    if not wallet:
        return None
    for d in (lade() if devs is None else devs):
        w = d.get("wallet", "")
        if "…" in w or "..." in w:
            a, _, b = w.replace("...", "…").partition("…")
            if len(a) >= 3 and len(b) >= 3 and wallet.startswith(a) and wallet.endswith(b):
                return d
        elif w == wallet:
            return d
    return None


def meldung(m: dict, d: dict) -> tuple[str, str]:
    ca, name = m["mint"], m.get("name") or m.get("symbol") or "?"
    return (f"DEV-WATCHLIST: neuer Coin {name}",
            f"{MARKER}: {d.get('name', d['wallet'])}\nNeuer Coin: {name} ({m.get('symbol', '?')}) – gerade gestartet, noch nicht geprüft.\n"
            f"CA: {ca}\nDev: {m.get('traderPublicKey')}\nGMGN: https://gmgn.ai/sol/token/{ca}\n"
            f"Holder/Cluster/X wurden hier bewusst NICHT geprüft (Schnellmeldung), selbst ansehen.")
