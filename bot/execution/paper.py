"""Paper-Trading: simuliert Ausführungen mit Gebühren, Slippage und Priority-Fee.
Die Annahmen sind bewusst pessimistisch – lieber zu schlecht als zu gut."""
from __future__ import annotations

from dataclasses import dataclass

from bot.models import TOTAL_SUPPLY, Order, TokenState


@dataclass
class Fill:
    tokens: float      # + gekauft / verkaufte Menge
    sol: float         # bei Kauf: Gesamtkosten; bei Verkauf: Netto-Erlös
    mcap: float


class PaperExecutor:
    def __init__(self, fee_pct: float, slippage_pct: float, priority_fee_sol: float):
        self.fee = fee_pct / 100
        self.slip = slippage_pct / 100
        self.prio = priority_fee_sol

    def execute(self, order: Order, token: TokenState, now: float) -> Fill | None:
        price = token.mcap_sol / TOTAL_SUPPLY
        if price <= 0:
            return None
        if order.side == "buy":
            spend = order.sol_amount * (1 - self.fee)
            tokens = spend / (price * (1 + self.slip))
            return Fill(tokens=tokens, sol=order.sol_amount + self.prio, mcap=token.mcap_sol * (1 + self.slip))
        gross = order.token_amount * price * (1 - self.slip)
        return Fill(tokens=order.token_amount, sol=max(0.0, gross * (1 - self.fee) - self.prio),
                    mcap=token.mcap_sol * (1 - self.slip))
