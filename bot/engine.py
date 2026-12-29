"""Die Engine verbindet Feed, Strategien, Risiko-Manager und Ausführung.
Sie ist für Paper, Live und Backtest identisch – nur der Executor und die Event-Quelle ändern sich."""
from __future__ import annotations

import json
from dataclasses import asdict

from bot.allocator import Allocator
from bot.models import Event, Order, Position, TokenState
from bot.risk import RiskManager
from bot.strategies.copy import CopyStrategy
from bot.strategies.flash import FlashStrategy
from bot.strategies.flip import FlipStrategy
from bot.strategies.momentum import MomentumStrategy
from bot.strategies.sniper import SniperStrategy


class Engine:
    def __init__(self, cfg: dict, executor, verbose: bool = True, journal_path: str | None = None):
        self.cfg = cfg
        self.exec = executor
        self.verbose = verbose
        self.risk = RiskManager.from_config(cfg["risk"])
        self.cash = cfg["risk"]["starting_balance_sol"]
        self.tokens: dict[str, TokenState] = {}
        self.creator_launches: dict[str, int] = {}     # Dev-Wallet -> Anzahl bisher gesehener Launches
        self.positions: dict[str, Position] = {}
        self.closed: list[Position] = []
        self.strategies = {}
        size = cfg["risk"].get("base_position_sol", cfg["risk"]["max_position_sol"])
        s = cfg["strategies"]
        if s.get("sniper", {}).get("enabled"):
            self.strategies["sniper"] = SniperStrategy(s["sniper"], size)
        if s.get("momentum", {}).get("enabled"):
            self.strategies["momentum"] = MomentumStrategy(s["momentum"], size)
        if s.get("flash", {}).get("enabled"):
            self.strategies["flash"] = FlashStrategy(s["flash"], size)
        if s.get("flip", {}).get("enabled"):
            self.strategies["flip"] = FlipStrategy(s["flip"], size)
        if s.get("copy", {}).get("enabled"):
            self.strategies["copy"] = CopyStrategy(s["copy"], size)
        a = cfg.get("allocation", {})
        self.alloc = Allocator(size, a.get("window_trades", 30), a.get("min_factor", 0.25),
                               a.get("max_factor", 2.0), a.get("min_trades", 10))
        self.journal = open(journal_path, "a") if journal_path else None
        # Smart-Money-Beobachtung: Trades bekannter Wallets mitschreiben, inkl. Launch-Merkmalen
        w = cfg.get("watch", {})
        self.watch_wallets = {addr: name for name, addr in (w.get("wallets") or {}).items()}
        self.smart_log = open(w["log_file"], "a") if w.get("log_file") and self.watch_wallets else None
        self.smart_seen = 0
        self.max_tracked = cfg.get("feed", {}).get("max_tracked_tokens", 300)

    # ------------------------------------------------------------------ Events
    def on_event(self, ev: Event) -> None:
        if ev.kind == "create":
            known = self.tokens.get(ev.mint)
            if known is not None:
                # Coin wurde schon aus einem Trade rekonstruiert: echte Launch-Daten nachtragen, Historie behalten
                if known.meta.get("synthetic") and not ev.meta.get("synthetic"):
                    known.creator, known.name, known.symbol = ev.trader, ev.name, ev.symbol
                    known.dev_initial_tokens, known.meta = ev.token_amount, ev.meta
                    known.creator_prior = self.creator_launches.get(ev.trader, 0)
                    self.creator_launches[ev.trader] = known.creator_prior + 1
                return
            self.tokens[ev.mint] = TokenState(
                mint=ev.mint, created_ts=ev.ts, creator=ev.trader, name=ev.name, symbol=ev.symbol,
                dev_initial_tokens=ev.token_amount, mcap_sol=ev.mcap_sol,
                buy_sol=ev.sol_amount, buyers={ev.trader}, holdings={ev.trader: ev.token_amount}, meta=ev.meta,
                creator_prior=self.creator_launches.get(ev.trader, 0) if ev.trader else 0,
            )
            if ev.trader:
                self.creator_launches[ev.trader] = self.creator_launches.get(ev.trader, 0) + 1
            self._prune(ev.ts)
            if "flip" in self.strategies:      # Flip kauft ohne Wartezeit, nicht erst beim nächsten Tick
                self._step(self.tokens[ev.mint], ev.ts)
            return
        t = self.tokens.get(ev.mint)
        if t is None:
            if ev.trader in self.watch_wallets:      # Trade einer beobachteten Wallet auf einem älteren Coin
                self._log_smart_money(ev, None)
            return
        t.apply(ev)
        if ev.trader in self.watch_wallets:
            self._log_smart_money(ev, t)
        self._step(t, ev.ts)

    def tick(self, now: float) -> None:
        """Zeitbasierte Prüfungen (Beobachtungsfenster, Zeitlimits) auch ohne neue Trades."""
        for mint in list(self.tokens):
            self._step(self.tokens[mint], now)

    def _step(self, t: TokenState, now: float) -> None:
        pos = self.positions.get(t.mint)
        if pos:
            strat = self.strategies[pos.strategy]
            for o in strat.exit(pos, t, now):
                self._fill(o, t, now)
            if not pos.closed:
                for o in strat.tranche(pos, t, now):
                    self._fill(o, t, now)
            return
        for strat in self.strategies.values():
            for o in strat.entry(t, now):
                self._fill(o, t, now)
            if t.mint in self.positions:
                break

    # --------------------------------------------------------------- Ausführung
    def _fill(self, o: Order, t: TokenState, now: float) -> None:
        pos = self.positions.get(o.mint)
        if o.side == "buy":
            new = pos is None
            o.sol_amount = min(o.sol_amount * self.alloc.factor(o.strategy), self.risk.max_position_sol)
            ok, why = self.risk.check_buy(o.sol_amount, len(self.positions) - (0 if new else 1), self.cash, now)
            if not ok:
                if new:
                    self._log(now, f"BLOCK {t.symbol or o.mint[:6]}: {why}")
                return
            f = self.exec.execute(o, t, now)
            if not f:
                return
            self.cash -= f.sol
            if new:
                self.risk.on_entry(now)
                pos = Position(o.mint, o.strategy, opened_ts=now)
                if o.strategy == "momentum":
                    pos.pending_tranches = self.cfg["strategies"]["momentum"]["entry_tranches"] - 1
                self.positions[o.mint] = pos
            else:
                pos.pending_tranches -= 1
            ival = self.cfg["strategies"].get("momentum", {}).get("tranche_interval_s", 20)
            pos.next_tranche_ts = now + ival
            pos.entry_mcap = (pos.entry_mcap * pos.tokens + f.mcap * f.tokens) / (pos.tokens + f.tokens)
            pos.tokens += f.tokens
            pos.initial_tokens = pos.tokens
            pos.cost_sol += f.sol
            pos.peak_mcap = max(pos.peak_mcap, t.mcap_sol)
            self._log(now, f"BUY  {t.symbol or o.mint[:6]:<10} {f.sol:.4f} SOL @ mcap {t.mcap_sol:.1f} – {o.reason}")
        else:
            if not pos:
                return
            amount = min(o.token_amount, pos.tokens)
            o.token_amount = amount
            f = self.exec.execute(o, t, now)
            if not f:
                return
            self.cash += f.sol
            pos.tokens -= amount
            pos.proceeds_sol += f.sol
            self._log(now, f"SELL {t.symbol or o.mint[:6]:<10} +{f.sol:.4f} SOL @ mcap {t.mcap_sol:.1f} – {o.reason}")
            if pos.tokens <= pos.initial_tokens * 1e-6:
                pos.closed, pos.closed_ts, pos.exit_reason = True, now, o.reason
                self.risk.on_close(pos.pnl_sol, now)
                self.alloc.record(pos.strategy, pos.pnl_sol)
                self.closed.append(self.positions.pop(o.mint))
                self._log(now, f"     → geschlossen, PnL {pos.pnl_sol:+.4f} SOL")
                if self.journal:
                    self.journal.write(json.dumps(asdict(pos)) + "\n")
                    self.journal.flush()

    def _log_smart_money(self, ev: Event, t: TokenState | None) -> None:
        self.smart_seen += 1
        rec = {"ts": ev.ts, "wallet": self.watch_wallets[ev.trader], "side": ev.kind, "sol": round(ev.sol_amount, 4),
               "mint": ev.mint, "mcap_sol": round(ev.mcap_sol, 2), "tracked": t is not None}
        if t is not None:
            rec.update({
                "symbol": t.symbol, "name": t.name, "age_s": round(t.age(ev.ts), 2),
                "mcap_at_launch": round(t.history[0][1], 2) if t.history else None,
                "dev_initial_pct": round(t.dev_initial_tokens / 1e7, 2), "buyers_so_far": len(t.buyers),
                "buy_sol_so_far": round(t.buy_sol, 2), "sell_sol_so_far": round(t.sell_sol, 2), "meta": t.meta,
            })
            info = f"{t.symbol or t.mint[:6]} nach {rec['age_s']}s (dev {rec['dev_initial_pct']}%)"
        else:
            info = f"{ev.mint[:6]}… (älterer Coin, nicht verfolgt)"
        self._log(ev.ts, f"SMART {rec['wallet']:<10} {ev.kind:<4} {ev.sol_amount:.2f} SOL {info} @ mcap {ev.mcap_sol:.1f}")
        if self.smart_log:
            self.smart_log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.smart_log.flush()

    def close_all(self, now: float, reason: str = "Ende") -> None:
        for mint in list(self.positions):
            pos = self.positions[mint]
            self._fill(Order(mint, "sell", token_amount=pos.tokens, reason=reason, strategy=pos.strategy),
                       self.tokens[mint], now)

    # ------------------------------------------------------------------ Pflege
    def _prune(self, now: float) -> None:
        if len(self.tokens) <= self.max_tracked:
            return
        mom_min = self.cfg["strategies"].get("momentum", {}).get("min_mcap_sol", 1e18)
        for mint, t in sorted(self.tokens.items(), key=lambda kv: kv[1].created_ts):
            if len(self.tokens) <= self.max_tracked:
                break
            if mint not in self.positions and t.mcap_sol < mom_min:
                del self.tokens[mint]
                self.on_untrack(mint)

    def on_untrack(self, mint: str) -> None:
        """Wird vom Live-Feed überschrieben, um Trade-Abos zu beenden."""

    def _log(self, now: float, msg: str) -> None:
        if self.verbose:
            import datetime as dt
            print(f"{dt.datetime.fromtimestamp(now, dt.timezone.utc):%H:%M:%S} {msg}")

    # ----------------------------------------------------------------- Bericht
    def report(self) -> dict:
        trades = self.closed
        wins = [p for p in trades if p.pnl_sol > 0]
        by = {}
        for p in trades:
            b = by.setdefault(p.strategy, {"trades": 0, "pnl_sol": 0.0, "wins": 0})
            b["trades"] += 1
            b["pnl_sol"] += p.pnl_sol
            b["wins"] += p.pnl_sol > 0
        open_value = sum(p.cost_sol for p in self.positions.values())
        return {
            "closed_trades": len(trades),
            "win_rate_pct": round(100 * len(wins) / len(trades), 1) if trades else 0.0,
            "realized_pnl_sol": round(sum(p.pnl_sol for p in trades), 4),
            "avg_win_sol": round(sum(p.pnl_sol for p in wins) / len(wins), 4) if wins else 0.0,
            "avg_loss_sol": round(sum(p.pnl_sol for p in trades if p.pnl_sol <= 0) / max(1, len(trades) - len(wins)), 4),
            "open_positions": len(self.positions),
            "open_cost_sol": round(open_value, 4),
            "cash_sol": round(self.cash, 4),
            "by_strategy": by,
            "allocation_factors": self.alloc.summary(),
            "smart_money_events": self.smart_seen,
            "sniper_rejections": getattr(self.strategies.get("sniper"), "rejections", {}),
            "flip_rejections": getattr(self.strategies.get("flip"), "rejections", {}),
            "flash_rejections": getattr(self.strategies.get("flash"), "rejections", {}),
        }
