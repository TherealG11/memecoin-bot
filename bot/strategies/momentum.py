"""Momentum-Ladder nach dem Muster von theo:
nur Coins, die schon stark gelaufen sind; Einstieg in mehreren kleinen Tranchen
bei anhaltendem Kaufdruck, Ausstieg gestaffelt bei kleinen Gewinnen (+5…15 %)."""
from __future__ import annotations

from bot.models import Order, Position, TokenState
from bot.strategies.base import Strategy


class MomentumStrategy(Strategy):
    name = "momentum"

    def __init__(self, cfg: dict, position_sol: float):
        super().__init__(cfg, position_sol)
        self.cooldown: dict[str, float] = {}

    def _signal(self, t: TokenState, now: float) -> bool:
        c = self.cfg
        if t.mcap_sol < c["min_mcap_sol"]:
            return False
        w = t.window(now, c["lookback_seconds"])
        if len(w) < 5:
            return False
        net = sum(s for _, _, side, s in w if side == "buy") - sum(s for _, _, side, s in w if side == "sell")
        first = w[0][1]
        change = (t.mcap_sol / first - 1) * 100 if first > 0 else 0
        return net >= c["min_net_buy_sol"] and change >= c["min_price_change_pct"]

    def tranche_size(self) -> float:
        return self.position_sol / max(1, self.cfg["entry_tranches"])

    def entry(self, token: TokenState, now: float) -> list[Order]:
        if now < self.cooldown.get(token.mint, 0) or not self._signal(token, now):
            return []
        self.cooldown[token.mint] = now + 3600   # pro Token höchstens 1 Einstieg pro Stunde
        return [Order(token.mint, "buy", sol_amount=self.tranche_size(),
                      reason=f"Momentum-Tranche 1, mcap {token.mcap_sol:.0f} SOL", strategy=self.name)]

    def tranche(self, pos: Position, token: TokenState, now: float) -> list[Order]:
        if pos.pending_tranches <= 0 or now < pos.next_tranche_ts or pos.tp_hit > 0:
            return []
        # Nur nachkaufen, solange der Trade nicht gegen uns läuft und der Druck anhält
        if pos.gain_pct(token.mcap_sol) < -3 or not self._signal(token, now):
            pos.pending_tranches = 0
            return []
        return [Order(pos.mint, "buy", sol_amount=self.tranche_size(),
                      reason="Momentum-Nachkauf", strategy=self.name)]
