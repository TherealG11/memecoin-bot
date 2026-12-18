"""Pump.fun-Kurve: ist der Coin noch vor der Migration? Quelle DexScreener (dexId «pumpfun» = Bonding Curve, «pumpswap» = migriert).
Fortschritt grob: MC in SOL / ~410 SOL (Migration bei ~85 SOL echter Reserve, Supply 1 Mrd.). SOL-Preis = priceUsd / priceNative.
Gibt Tag für Titel/Text: «[KURVE 34 %]» oder «[NACH MIGRATION]». Kauft/verkauft nie."""
from __future__ import annotations

import httpx

MIG_MC_SOL = 410.0


def kurve_von_paaren(pairs: list[dict]) -> tuple[bool, float, float | None]:
    """(auf_der_kurve, mc_usd, prozent_zur_migration|None)."""
    if not pairs:
        return False, 0.0, None
    curve = [p for p in pairs if p.get("dexId") == "pumpfun"]
    migr = [p for p in pairs if p.get("dexId") in ("pumpswap", "raydium", "meteora", "orca")]
    if curve and not migr:
        p = curve[0]
        mc = float(p.get("marketCap") or p.get("fdv") or 0)
        try:
            sol_usd = float(p["priceUsd"]) / float(p["priceNative"])
            pct = max(0.0, min(99.0, mc / sol_usd / MIG_MC_SOL * 100))
        except (KeyError, ValueError, ZeroDivisionError, TypeError):
            pct = None
        return True, mc, pct
    p = max(pairs, key=lambda x: (x.get("liquidity") or {}).get("usd", 0))
    return False, float(p.get("marketCap") or p.get("fdv") or 0), None


async def tag_von(http: httpx.AsyncClient, ca: str) -> tuple[str, bool, float]:
    """(Tag, auf_kurve, mc_usd). Bei Fehler: ('[KURVE ?]', False, 0)."""
    try:
        pairs = (await http.get(f"https://api.dexscreener.com/tokens/v1/solana/{ca}", timeout=15)).json()
    except Exception:
        return "[STATUS ?]", False, 0.0
    on, mc, pct = kurve_von_paaren(pairs)
    if on:
        return (f"[KURVE {pct:.0f} %]" if pct is not None else "[KURVE]"), True, mc
    return "[NACH MIGRATION]", False, mc
