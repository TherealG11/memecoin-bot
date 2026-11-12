"""Gemeinsame Ausstiegslogik: gestaffelte Take-Profits, Stop-Loss, Trailing-Stop, Zeitlimit."""
from __future__ import annotations

from bot.models import Order, Position, TokenState


class Strategy:
    name = "base"

    def __init__(self, cfg: dict, position_sol: float):
        self.cfg = cfg
        self.position_sol = position_sol
        self.take_profits = cfg.get("take_profits", [])
        self.stop_loss_pct = cfg.get("stop_loss_pct", 20)
        self.trailing_stop_pct = cfg.get("trailing_stop_pct")
        self.max_hold_s = cfg.get("max_hold_minutes", 60) * 60

    # --- Einstieg (von Unterklassen implementiert) ---
    def entry(self, token: TokenState, now: float) -> list[Order]:
        return []

    # --- Nachkauf-Tranchen ---
    def tranche(self, pos: Position, token: TokenState, now: float) -> list[Order]:
        return []

    # --- Ausstieg ---
    def exit(self, pos: Position, token: TokenState, now: float) -> list[Order]:
        if pos.closed or pos.tokens <= 0:
            return []
        mcap = token.mcap_sol
        pos.peak_mcap = max(pos.peak_mcap, mcap)
        gain = pos.gain_pct(mcap)

        def sell_all(reason: str) -> list[Order]:
            return [Order(pos.mint, "sell", token_amount=pos.tokens, reason=reason, strategy=self.name)]

        if self.cfg.get("exit_on_dev_sell") and token.dev_sold:
            return sell_all("Dev hat verkauft")
        if gain <= -self.stop_loss_pct:
            return sell_all(f"Stop-Loss {gain:.1f}%")
        if now - pos.opened_ts >= self.max_hold_s:
            return sell_all("Zeitlimit")
        if self.trailing_stop_pct and pos.tp_hit > 0 and pos.peak_mcap > 0:
            drawdown = (1 - mcap / pos.peak_mcap) * 100
            if drawdown >= self.trailing_stop_pct:
                return sell_all(f"Trailing-Stop −{drawdown:.1f}% vom Hoch")

        orders = []
        while pos.tp_hit < len(self.take_profits) and gain >= self.take_profits[pos.tp_hit]["gain_pct"]:
            tp = self.take_profits[pos.tp_hit]
            pos.tp_hit += 1
            if tp["sell_pct"] >= 100 or pos.tp_hit == len(self.take_profits):
                return sell_all(f"Take-Profit {pos.tp_hit} (+{gain:.1f}%)")
            amount = min(pos.tokens, pos.initial_tokens * tp["sell_pct"] / 100)
            orders.append(Order(pos.mint, "sell", token_amount=amount,
                                reason=f"Take-Profit {pos.tp_hit} (+{gain:.1f}%)", strategy=self.name))
        return orders
