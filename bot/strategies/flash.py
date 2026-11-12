"""Flash-Sniper (Test für die motioncat-Nische): kaufen, sobald wir den Launch sehen,
und nach wenigen Sekunden wieder raus – gestaffelt in die nachfolgenden Käufer.
Dient zuerst als MESSUNG: Wie viel bleibt übrig, wenn man mit unserer Latenz
"so früh wie möglich" kauft? Erst wenn das im Paper-Modus positiv ist, lohnt sich
schnellere Infrastruktur (Geyser/Jito)."""
from __future__ import annotations

from bot.models import TOTAL_SUPPLY, Order, Position, TokenState
from bot.strategies.base import Strategy


class FlashStrategy(Strategy):
    name = "flash"

    def __init__(self, cfg: dict, position_sol: float):
        super().__init__(cfg, position_sol)
        self.decided: set[str] = set()
        self.rejections: dict[str, int] = {}
        self.hold_s = cfg.get("hold_seconds", 6)
        self.n_tranches = max(1, cfg.get("exit_tranches", 3))

    def entry(self, token: TokenState, now: float) -> list[Order]:
        if token.mint in self.decided:
            return []
        self.decided.add(token.mint)
        c = self.cfg
        if token.mcap_sol > c.get("max_entry_mcap_sol", 40):
            self.rejections["schon_zu_hoch"] = self.rejections.get("schon_zu_hoch", 0) + 1
            return []
        if token.dev_initial_tokens / TOTAL_SUPPLY * 100 > c.get("max_dev_initial_buy_pct", 10):
            self.rejections["dev_haelt_zu_viel"] = self.rejections.get("dev_haelt_zu_viel", 0) + 1
            return []
        return [Order(token.mint, "buy", sol_amount=self.position_sol,
                      reason=f"Flash nach {token.age(now):.1f}s, mcap {token.mcap_sol:.1f} SOL", strategy=self.name)]

    def exit(self, pos: Position, token: TokenState, now: float) -> list[Order]:
        if pos.closed or pos.tokens <= 0:
            return []
        gain = pos.gain_pct(token.mcap_sol)
        age = now - pos.opened_ts
        if token.dev_sold or gain <= -self.stop_loss_pct:
            return [Order(pos.mint, "sell", token_amount=pos.tokens, reason=f"Flash Stop ({gain:.0f}%)", strategy=self.name)]
        # gestaffelt: Tranche k, sobald hold_s * k / n erreicht ist – oder sofort alles bei großem Gewinn
        due = min(self.n_tranches, int(age / (self.hold_s / self.n_tranches)))
        if gain >= self.cfg.get("take_all_gain_pct", 60):
            due = self.n_tranches
        done = pos.tp_hit
        if due <= done:
            return []
        pos.tp_hit = due
        if due >= self.n_tranches:
            return [Order(pos.mint, "sell", token_amount=pos.tokens, reason=f"Flash Exit ({gain:+.0f}%)", strategy=self.name)]
        amount = pos.initial_tokens / self.n_tranches * (due - done)
        return [Order(pos.mint, "sell", token_amount=min(amount, pos.tokens), reason=f"Flash Tranche {due} ({gain:+.0f}%)",
                      strategy=self.name)]
