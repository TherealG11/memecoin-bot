"""Risiko-Manager: jede Kauf-Order läuft hier durch. Verkäufe werden nie blockiert."""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class RiskManager:
    max_position_sol: float
    max_open_positions: int
    max_daily_loss_sol: float
    max_trades_per_day: int
    loss_streak_pause: int = 5
    loss_streak_pause_min: float = 30
    day: int = -1
    realized_today: float = 0.0
    trades_today: int = 0
    loss_streak: int = 0
    paused_until: float = 0.0
    killed: bool = False
    log: list = field(default_factory=list)

    @classmethod
    def from_config(cls, r: dict) -> "RiskManager":
        return cls(
            max_position_sol=r["max_position_sol"],
            max_open_positions=r["max_open_positions"],
            max_daily_loss_sol=r["max_daily_loss_sol"],
            max_trades_per_day=r["max_trades_per_day"],
            loss_streak_pause=r.get("loss_streak_pause", 5),
            loss_streak_pause_min=r.get("loss_streak_pause_min", 30),
        )

    def _roll_day(self, now: float) -> None:
        d = int(now // 86400)
        if d != self.day:
            self.day, self.realized_today, self.trades_today, self.killed = d, 0.0, 0, False

    def check_buy(self, sol_amount: float, open_positions: int, cash_sol: float,
                  now: float | None = None) -> tuple[bool, str]:
        now = time.time() if now is None else now
        self._roll_day(now)
        if self.killed:
            return False, "Tagesverlust-Limit erreicht (Kill-Switch)"
        if now < self.paused_until:
            return False, f"Pause nach {self.loss_streak_pause} Verlusten in Folge"
        if sol_amount > self.max_position_sol + 1e-12:
            return False, f"Einsatz {sol_amount:.4f} > Limit {self.max_position_sol}"
        if open_positions >= self.max_open_positions:
            return False, "maximale Anzahl offener Positionen"
        if self.trades_today >= self.max_trades_per_day:
            return False, "maximale Trades pro Tag"
        if sol_amount > cash_sol:
            return False, "nicht genug Guthaben"
        # Worst Case: Position geht auf 0 – darf das Tageslimit nicht reißen
        if -self.realized_today + sol_amount > self.max_daily_loss_sol + 1e-12 and self.realized_today < 0:
            return False, "Restbudget für heute zu klein"
        return True, "ok"

    def on_entry(self, now: float | None = None) -> None:
        self._roll_day(time.time() if now is None else now)
        self.trades_today += 1

    def on_close(self, pnl_sol: float, now: float | None = None) -> None:
        now = time.time() if now is None else now
        self._roll_day(now)
        self.realized_today += pnl_sol
        if pnl_sol < 0:
            self.loss_streak += 1
            if self.loss_streak >= self.loss_streak_pause:
                self.paused_until = now + self.loss_streak_pause_min * 60
                self.loss_streak = 0
        else:
            self.loss_streak = 0
        if self.realized_today <= -self.max_daily_loss_sol:
            self.killed = True
