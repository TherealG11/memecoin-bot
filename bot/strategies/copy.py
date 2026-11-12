"""Copy-Trading: folgt den Käufen und Verkäufen ausgewählter Wallets (z. B. motioncat, theo).
Die Trader-Adresse jedes pump.fun-Trades steckt im Feed, es braucht also keine Extra-Daten.
Wir kaufen, wenn eine verfolgte Wallet kauft, und verkaufen anteilig, wenn sie verkauft.
Stop-Loss / Zeitlimit aus der Basis-Strategie gelten zusätzlich als Sicherheitsnetz."""
from __future__ import annotations

from bot.models import Order, Position, TokenState
from bot.strategies.base import Strategy


class CopyStrategy(Strategy):
    name = "copy"

    def __init__(self, cfg: dict, position_sol: float):
        super().__init__(cfg, position_sol)
        self.wallets = {w.strip() for w in cfg.get("wallets", []) if w.strip()}
        self.leader: dict[str, str] = {}     # mint -> Wallet, der wir folgen
        self.copied = 0

    def entry(self, token: TokenState, now: float) -> list[Order]:
        ev = token.last_ev
        if not ev or ev.kind != "buy" or ev.trader not in self.wallets:
            return []
        if ev.sol_amount < self.cfg.get("min_leader_buy_sol", 0.05):
            return []
        if token.mcap_sol > self.cfg.get("max_entry_mcap_sol", 1e12):
            return []
        self.leader[token.mint] = ev.trader
        self.copied += 1
        return [Order(token.mint, "buy", sol_amount=self.position_sol,
                      reason=f"Copy {ev.trader[:6]} (kauft {ev.sol_amount:.2f} SOL)", strategy=self.name)]

    def exit(self, pos: Position, token: TokenState, now: float) -> list[Order]:
        ev = token.last_ev
        leader = self.leader.get(pos.mint)
        if ev and ev.kind == "sell" and ev.trader == leader and pos.tokens > 0:
            held = token.holdings.get(leader, 0.0)
            frac = 1.0 if held <= 0 else min(1.0, ev.token_amount / (held + ev.token_amount))
            amount = pos.tokens if frac >= 0.9 else pos.tokens * frac
            return [Order(pos.mint, "sell", token_amount=amount,
                          reason=f"Copy {leader[:6]} verkauft {frac*100:.0f}%", strategy=self.name)]
        return super().exit(pos, token, now)
