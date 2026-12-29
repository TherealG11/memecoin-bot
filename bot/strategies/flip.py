"""Flip-Sniper: sofort kaufen, sobald ein neuer Launch erkannt wird, und praktisch sofort
wieder komplett verkaufen (eine einzige Verkaufs-Order, keine Tranchen).

Ausstiegs-Trigger (der erste, der greift, gewinnt):
  1. Dev-Wallet verkauft  -> sofort Market-Sell, unabhängig von der Haltezeit
  2. Haltezeit `hold_seconds` erreicht (Standard 1 s)
  3. Stop-Loss (Sicherheitsnetz)

Echte Mindesthaltezeit: Die Engine prüft Exits bei jedem Feed-Event des Tokens und zusätzlich im
Takt `feed.tick_s` (Standard 1 s). Die Haltezeit ist also `hold_seconds` plus bis zu einem Tick,
im Live-Betrieb zusätzlich Netzwerk-/RPC-Latenz (Größenordnung 0,3–2 s, Paper simuliert sie nicht)."""
from __future__ import annotations

from bot.models import TOTAL_SUPPLY, Order, Position, TokenState
from bot.strategies.base import Strategy


class FlipStrategy(Strategy):
    name = "flip"

    def __init__(self, cfg: dict, position_sol: float):
        super().__init__(cfg, position_sol)
        self.decided: set[str] = set()
        self.rejections: dict[str, int] = {}
        self.hold_s = cfg.get("hold_seconds", 1.0)
        self.blacklist = set(cfg.get("blacklist_creators") or [])

    def _reject(self, why: str) -> list[Order]:
        self.rejections[why] = self.rejections.get(why, 0) + 1
        return []

    def entry(self, token: TokenState, now: float) -> list[Order]:
        if token.mint in self.decided:
            return []
        self.decided.add(token.mint)
        c = self.cfg
        if not token.creator:
            return self._reject("dev_unbekannt")    # ohne Dev-Wallet kein Dev-Sell-Schutz
        if token.creator in self.blacklist:
            return self._reject("dev_auf_blacklist")
        if token.age(now) > c.get("max_age_s", 5):
            return self._reject("zu_spaet")
        if token.mcap_sol > c.get("max_entry_mcap_sol", 40):
            return self._reject("schon_zu_hoch")
        if token.dev_initial_tokens / TOTAL_SUPPLY * 100 > c.get("max_dev_initial_buy_pct", 10):
            return self._reject("dev_haelt_zu_viel")
        if token.dev_sold:
            return self._reject("dev_verkauft")
        return [Order(token.mint, "buy", sol_amount=self.position_sol,
                      reason=f"Flip-Snipe nach {token.age(now):.1f}s, mcap {token.mcap_sol:.1f} SOL",
                      strategy=self.name)]

    def exit(self, pos: Position, token: TokenState, now: float) -> list[Order]:
        if pos.closed or pos.tokens <= 0:
            return []
        gain = pos.gain_pct(token.mcap_sol)
        reason = None
        if token.dev_sold:
            reason = f"Dev-Sell ({gain:+.1f}%)"
        elif now - pos.opened_ts >= self.hold_s:
            reason = f"Zeit-Exit {now - pos.opened_ts:.1f}s ({gain:+.1f}%)"
        elif gain <= -self.stop_loss_pct:
            reason = f"Stop-Loss ({gain:+.1f}%)"
        if not reason:
            return []
        return [Order(pos.mint, "sell", token_amount=pos.tokens, reason=reason, strategy=self.name)]
