"""Kapital-Gewichtung: Strategien, die zuletzt Gewinn gemacht haben, bekommen mehr Einsatz,
Verlierer weniger. Basis sind die letzten N abgeschlossenen Trades je Strategie."""
from __future__ import annotations

from collections import deque


class Allocator:
    def __init__(self, base_size: float, window: int = 30, min_factor: float = 0.25, max_factor: float = 2.0,
                 min_trades: int = 10):
        self.base = base_size
        self.window = window
        self.lo, self.hi = min_factor, max_factor
        self.min_trades = min_trades
        self.recent: dict[str, deque] = {}

    def record(self, strategy: str, pnl_sol: float) -> None:
        self.recent.setdefault(strategy, deque(maxlen=self.window)).append(pnl_sol)

    def factor(self, strategy: str) -> float:
        r = self.recent.get(strategy)
        if not r or len(r) < self.min_trades:
            return 1.0                       # zu wenig Daten → Basiseinsatz
        pnl = sum(r)
        # Gewinn von 1× Basiseinsatz über das Fenster → +50 % Einsatz; Verlust → weniger
        f = 1.0 + 0.5 * pnl / self.base
        return max(self.lo, min(self.hi, f))

    def size(self, strategy: str) -> float:
        return self.base * self.factor(strategy)

    def summary(self) -> dict:
        return {s: round(self.factor(s), 2) for s in self.recent}
