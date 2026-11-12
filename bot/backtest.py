"""Backtest: spielt aufgezeichnete Events durch exakt dieselbe Engine (Paper-Executor)."""
from __future__ import annotations

from bot.data.feed import load_events
from bot.engine import Engine
from bot.execution.paper import PaperExecutor


def run_backtest(cfg: dict, events_path: str, verbose: bool = False) -> dict:
    c = cfg["costs"]
    eng = Engine(cfg, PaperExecutor(c["fee_pct"], c["slippage_pct"], c["priority_fee_sol"]), verbose=verbose)
    last_tick = None
    now = 0.0
    for ev in load_events(events_path):
        now = ev.ts
        if last_tick is None:
            last_tick = now
        while now - last_tick >= 1.0:      # Sekundentakt nachbilden
            last_tick += 1.0
            eng.tick(last_tick)
        eng.on_event(ev)
    # Am Ende alle offenen Positionen zu Marktpreisen glattstellen
    eng.close_all(now)
    return eng.report()
