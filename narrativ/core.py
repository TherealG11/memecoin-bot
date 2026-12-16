"""Narrativ-Scanner: Kern (ohne Netzwerk, testbar).
Erkennt Coin-Wellen zu einem Thema, wählt den wahrscheinlichen Original-Coin und prüft ihn
gegen Amens Regeln. Kauft/verkauft nie."""
from __future__ import annotations

import re
import time
from collections import defaultdict
from dataclasses import dataclass, field

STOP = {"the", "of", "and", "coin", "token", "sol", "solana", "pump", "meme", "ai", "bot", "a", "to", "in", "on",
        "is", "for", "official", "new", "baby", "inu", "dog", "cat", "x", "pepe", "trump", "my", "this", "will", "just",
        "last", "one", "first", "game", "real", "with", "that", "you", "all", "not", "are"}
# Grenzen aus Amens Plan
MAX_AGE_S = 30 * 60
MAX_MULT = 10
MIN_MCAP_USD = 10_000
MAX_DEV = 0.05
MAX_TOP10 = 0.30
MAX_SNIPERS = 0.10
SNIPER_WINDOW_S = 3
START_MCAP_SOL = 28.0       # Marktwert bei Start (~30 SOL virtuelle Reserve)


def keywords(name: str, symbol: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", f"{name} {symbol}".lower())
    return {w for w in words if w not in STOP}


@dataclass
class Coin:
    mint: str
    name: str
    symbol: str
    creator: str
    ts: float
    uri: str = ""
    mcap_sol: float = START_MCAP_SOL
    start_mcap_sol: float = START_MCAP_SOL
    dev_tokens: float = 0.0
    dev_sold: bool = False
    holdings: dict = field(default_factory=dict)
    buyers: set = field(default_factory=set)
    sniper_wallets: set = field(default_factory=set)
    meta: dict | None = None        # twitter, website, description (None = nicht ladbar)
    mint_ok: bool | None = None      # NoMint/NoFreeze per RPC, None = unbekannt
    kw: set = field(default_factory=set)

    def on_trade(self, kind: str, trader: str, tokens: float, mcap_sol: float, ts: float):
        self.mcap_sol = mcap_sol or self.mcap_sol
        h = self.holdings
        if kind == "buy":
            h[trader] = h.get(trader, 0.0) + tokens
            self.buyers.add(trader)
            if trader != self.creator and ts - self.ts <= SNIPER_WINDOW_S:
                self.sniper_wallets.add(trader)
        elif kind == "sell":
            h[trader] = max(0.0, h.get(trader, 0.0) - tokens)
            if trader == self.creator:
                self.dev_sold = True

    # Anteile an 1 Mrd. Supply
    def share(self, wallet: str) -> float:
        return self.holdings.get(wallet, 0.0) / 1e9

    def top10(self) -> float:
        vals = sorted((v for w, v in self.holdings.items()), reverse=True)[:10]
        return sum(vals) / 1e9

    def snipers(self) -> float:
        return sum(self.holdings.get(w, 0.0) for w in self.sniper_wallets) / 1e9


class Waves:
    """Sammelt neue Coins und meldet Wellen: Coins von >= min_coins verschiedenen Erstellern mit gemeinsamem Stichwort im Zeitfenster."""

    def __init__(self, window_s=900, min_coins=4):
        self.window_s, self.min_coins = window_s, min_coins
        self.coins: dict[str, Coin] = {}
        self.by_kw: dict[str, list[str]] = defaultdict(list)
        self.alerted: set[str] = set()

    def add(self, c: Coin) -> list[str]:
        c.kw = keywords(c.name, c.symbol)
        self.coins[c.mint] = c
        hot = []
        for k in c.kw:
            lst = self.by_kw[k]
            lst.append(c.mint)
            recent = [m for m in lst if c.ts - self.coins[m].ts <= self.window_s]
            self.by_kw[k] = recent
            if len({self.coins[m].creator for m in recent}) >= self.min_coins and k not in self.alerted:
                self.alerted.add(k)
                hot.append(k)
        return hot

    def members(self, kw: str, now: float) -> list[Coin]:
        return sorted((self.coins[m] for m in self.by_kw.get(kw, []) if now - self.coins[m].ts <= self.window_s),
                      key=lambda c: c.ts)


def _handle(url: str) -> str:
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", url or "")
    h = m.group(1).lower() if m else ""
    return "" if h in {"i", "home", "search", "share", "intent"} else h


def pick_original(members: list[Coin], author: str = "", post_url: str = "") -> list[tuple[float, Coin, list[str]]]:
    """Rangliste (Punkte, Coin, Gründe). Original = früh, eigener X-Account, den kein anderer Coin der Welle
    ebenfalls verlinkt, Account passt zum Post-Autor, Dev kauft nicht gross ein."""
    author = author.lower().lstrip("@")
    status = re.search(r"status/(\d+)", post_url or "")
    shared = defaultdict(int)
    for c in members:
        for key in ("twitter", "website"):
            v = (c.meta or {}).get(key, "")
            if v:
                shared[v.lower().rstrip("/")] += 1
    out = []
    for i, c in enumerate(members):
        pts, why = 0.0, []
        pts += max(0, 20 - 4 * i)
        if i == 0:
            why.append("frühester Coin der Welle")
        m = c.meta or {}
        tw = (m.get("twitter") or "").lower().rstrip("/")
        if tw:
            pts += 10
            if shared[tw] > 1:
                pts -= 25
                why.append("X-Link auch bei anderen Coins (Kopie?)")
            if author and _handle(tw) == author:
                pts += 60
                why.append(f"X-Account = Post-Autor @{author}")
            if status and status.group(1) in tw:
                pts += 60
                why.append("verlinkt genau diesen Post")
        elif c.meta is not None:
            pts -= 10
            why.append("kein X-Link")
        if author and author in (m.get("description", "") + " " + c.name).lower():
            pts += 15
            why.append("Autor im Text erwähnt")
        out.append((pts, c, why))
    return sorted(out, key=lambda t: -t[0])


def kategorie(meta: dict | None) -> str:
    """«Projekt» nur als Hinweis: Website (nicht nur Linktree/pump.fun) oder GitHub plus echter Beschreibung.
    Ob das Projekt wirklich existiert, prüft ein Mensch. Ohne Metadaten gilt «Meme» (streng)."""
    if not meta:
        return "Meme"
    site = (meta.get("website") or "").lower()
    desc = (meta.get("description") or "")
    link = site and not any(h in site for h in ("linktr.ee", "pump.fun", "t.me", "x.com", "twitter.com"))
    git = "github.com" in site or "github.com" in desc.lower()
    return "Projekt" if (link or git) and len(desc) >= 40 else "Meme"


def evaluate(c: Coin, now: float, sol_usd: float) -> dict:
    """Prüft gegen Amens Grenzen. Gibt Urteil NEIN/UNKLAR zurück. JA vergibt der Scanner nie selbst,
    weil X-Alter, Umbenennung, Bundler und Warnungen von zachxbt/bubblemaps nicht automatisch prüfbar sind."""
    red, missing = [], []
    kat = kategorie(c.meta)
    age = now - c.ts
    if age > MAX_AGE_S and kat == "Meme":
        red.append(f"älter als 30 Min ({age/60:.0f} Min)")
    mult = c.mcap_sol / c.start_mcap_sol if c.start_mcap_sol else 0
    if mult > MAX_MULT:
        red.append(f"{mult:.1f}x seit Start (max 10x)")
    usd = c.mcap_sol * sol_usd
    if usd < MIN_MCAP_USD:
        red.append(f"Marktwert {usd:,.0f} $ unter 10K $")
    dev = c.share(c.creator)
    if c.dev_sold:
        red.append("Dev hat verkauft")
    if dev >= MAX_DEV:
        red.append(f"Dev {dev:.1%} (max 5 %)")
    t10 = c.top10()
    if t10 >= MAX_TOP10:
        red.append(f"Top 10 {t10:.0%} (max 30 %), inkl. Dev und Kurve nicht herausgerechnet")
    sn = c.snipers()
    if sn >= 0.20:
        red.append(f"Snipers {sn:.0%} (rot ab 20 %)")
    elif sn >= MAX_SNIPERS:
        red.append(f"Snipers {sn:.0%} (max 10 %)")
    if c.mint_ok is False:
        red.append("Mint-/Freeze-Recht nicht entzogen")
    if len(c.buyers) >= 10 and len(c.holdings) < 0.6 * len(c.buyers):
        red.append("viele Käufer haben schon wieder verkauft")
    if c.mint_ok is None:
        missing.append("NoMint/No Blacklist (RPC-Abfrage fehlgeschlagen)")
    if c.meta is None:
        missing.append("Socials (Metadaten nicht ladbar)")
    elif not (c.meta.get("twitter")):
        red.append("kein X-Account verlinkt")
    missing += ["Insiders/Bundler (Tab in Axiom/GMGN)", "Alter und Umbenennung des X-Accounts",
                "Warnung von @zachxbt / @bubblemaps", "Burnt"]
    if kat == "Projekt":
        missing.append("Projekt echt? Website/GitHub/Team von Hand prüfen (Alter und Umbenennung zählen hier weniger)")
    return {"urteil": "NEIN" if red else "UNKLAR", "kategorie": kat, "rot": red, "fehlt": missing,
            "mult": mult, "usd": usd, "dev": dev, "top10": t10, "snipers": sn, "kaeufer": len(c.buyers)}
