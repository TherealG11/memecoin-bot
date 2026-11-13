"""Launch-Sniper nach dem Muster von motioncat:
sehr früh rein (kurz nach dem Launch, niedrige Market Cap), kleiner Einsatz,
gestaffelt raus innerhalb von Minuten. Der Unterschied zum blinden Sniper:
wir schauen die ersten Sekunden zu und filtern offensichtliche Rugs/Bundles."""
from __future__ import annotations

from bot.models import TOTAL_SUPPLY, Order, TokenState
from bot.strategies.base import Strategy


class SniperStrategy(Strategy):
    name = "sniper"

    def __init__(self, cfg: dict, position_sol: float):
        super().__init__(cfg, position_sol)
        self.decided: set[str] = set()
        self.rejections: dict[str, int] = {}
        self.blacklist = set(cfg.get("blacklist_creators") or [])

    def evaluate(self, t: TokenState, now: float) -> tuple[bool, str]:
        c = self.cfg
        if not t.creator:
            return False, "dev_unbekannt"      # Launch nur aus Trades rekonstruiert, Dev-Check unmöglich
        if t.creator in self.blacklist:
            return False, "dev_auf_blacklist"
        if t.creator_prior > c.get("max_creator_prior_launches", 0):
            return False, "serien_dev"         # Dev startet Coins am Fließband (typisch für Dump-Farmen)
        if t.mcap_sol > c["max_entry_mcap_sol"]:
            return False, "mcap_zu_hoch"
        if t.dev_initial_tokens / TOTAL_SUPPLY * 100 > c["max_dev_initial_buy_pct"]:
            return False, "dev_haelt_zu_viel"
        if t.dev_sold:
            return False, "dev_verkauft"
        if len(t.buyers - {t.creator}) < c["min_unique_buyers"]:
            return False, "zu_wenig_kaeufer"
        ratio = t.buy_sol / max(t.sell_sol, 1e-9)
        if ratio < c["min_buy_sell_ratio"]:
            return False, "zu_viel_verkaufsdruck"
        biggest = max((v for w, v in t.holdings.items() if w != t.creator), default=0.0)
        if biggest / TOTAL_SUPPLY * 100 > c["max_single_wallet_pct"]:
            return False, "wal_oder_bundle"
        return True, "ok"

    def entry(self, token: TokenState, now: float) -> list[Order]:
        if token.mint in self.decided or token.age(now) < self.cfg["observe_seconds"]:
            return []
        self.decided.add(token.mint)
        ok, why = self.evaluate(token, now)
        if not ok:
            self.rejections[why] = self.rejections.get(why, 0) + 1
            return []
        return [Order(token.mint, "buy", sol_amount=self.position_sol,
                      reason=f"Launch-Snipe nach {token.age(now):.0f}s, mcap {token.mcap_sol:.1f} SOL",
                      strategy=self.name)]
