"""Gemeinsame Datentypen. Preise werden als Market Cap in SOL geführt
(pump.fun-Tokens haben fix 1 Mrd. Supply, also Preis = mcap / 1e9)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

TOTAL_SUPPLY = 1_000_000_000


@dataclass
class Event:
    """Ein Ereignis aus dem Feed: Launch ('create') oder Trade ('buy'/'sell')."""
    ts: float
    kind: str                 # create | buy | sell
    mint: str
    trader: str
    sol_amount: float
    token_amount: float
    mcap_sol: float
    name: str = ""
    symbol: str = ""
    meta: dict = field(default_factory=dict)   # Launch-Details (uri, pool, mayhem …)

    @staticmethod
    def from_pumpportal(msg: dict, ts: float) -> Optional["Event"]:
        kind = msg.get("txType")
        if kind not in ("create", "buy", "sell") or "mint" not in msg:
            return None
        return Event(
            ts=ts,
            kind=kind,
            mint=msg["mint"],
            trader=msg.get("traderPublicKey", ""),
            sol_amount=float(msg.get("solAmount") or 0.0),
            token_amount=float(msg.get("tokenAmount") or msg.get("initialBuy") or 0.0),
            mcap_sol=float(msg.get("marketCapSol") or 0.0),
            name=msg.get("name", ""),
            symbol=msg.get("symbol", ""),
            meta={k: msg[k] for k in ("uri", "pool", "is_mayhem_mode", "initialBuy", "vSolInBondingCurve") if k in msg},
        )


@dataclass
class TokenState:
    """Alles, was wir über einen Token seit seinem Launch wissen."""
    mint: str
    created_ts: float
    creator: str
    name: str = ""
    symbol: str = ""
    dev_initial_tokens: float = 0.0
    mcap_sol: float = 0.0
    buy_sol: float = 0.0
    sell_sol: float = 0.0
    buyers: set = field(default_factory=set)
    holdings: dict = field(default_factory=dict)   # wallet -> tokens (geschätzt aus dem Feed)
    dev_sold: bool = False
    history: list = field(default_factory=list)    # (ts, mcap_sol, side, sol)
    last_ev: Optional["Event"] = None              # zuletzt verarbeitetes Trade-Event
    meta: dict = field(default_factory=dict)
    creator_prior: int = 0                         # wie viele Coins dieser Dev vorher schon gestartet hat

    def apply(self, ev: Event) -> None:
        self.last_ev = ev
        self.mcap_sol = ev.mcap_sol or self.mcap_sol
        if ev.kind == "buy":
            self.buy_sol += ev.sol_amount
            self.buyers.add(ev.trader)
            self.holdings[ev.trader] = self.holdings.get(ev.trader, 0.0) + ev.token_amount
        elif ev.kind == "sell":
            self.sell_sol += ev.sol_amount
            self.holdings[ev.trader] = max(0.0, self.holdings.get(ev.trader, 0.0) - ev.token_amount)
            if ev.trader == self.creator:
                self.dev_sold = True
        self.history.append((ev.ts, self.mcap_sol, ev.kind, ev.sol_amount))
        if len(self.history) > 5000:
            del self.history[:1000]

    def age(self, now: float) -> float:
        return now - self.created_ts

    def window(self, now: float, seconds: float) -> list:
        return [h for h in self.history if h[0] >= now - seconds]


@dataclass
class Position:
    mint: str
    strategy: str
    opened_ts: float
    tokens: float = 0.0
    cost_sol: float = 0.0          # gesamt investiert inkl. Gebühren
    proceeds_sol: float = 0.0      # gesamt erlöst nach Gebühren
    entry_mcap: float = 0.0        # gewichteter Einstieg
    peak_mcap: float = 0.0
    tp_hit: int = 0                # wie viele Take-Profit-Stufen schon ausgeführt
    initial_tokens: float = 0.0
    pending_tranches: int = 0
    next_tranche_ts: float = 0.0
    closed: bool = False
    closed_ts: float = 0.0
    exit_reason: str = ""

    @property
    def pnl_sol(self) -> float:
        return self.proceeds_sol - self.cost_sol

    def gain_pct(self, mcap_now: float) -> float:
        if self.entry_mcap <= 0:
            return 0.0
        return (mcap_now / self.entry_mcap - 1.0) * 100.0


@dataclass
class Order:
    mint: str
    side: str            # buy | sell
    sol_amount: float = 0.0      # für Käufe
    token_amount: float = 0.0    # für Verkäufe
    reason: str = ""
    strategy: str = ""
