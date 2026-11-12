"""Parameter-Sweep: spielt aufgezeichnete Events mit verschiedenen Sniper-Einstellungen durch.
  python sweep.py data/events.jsonl"""
from __future__ import annotations

import copy
import itertools
import sys

import yaml

from bot.backtest import run_backtest


def main(path: str) -> None:
    base = yaml.safe_load(open("config.example.yaml"))
    base["strategies"]["momentum"]["enabled"] = False
    grid = {
        "observe_seconds": [5, 10, 15],
        "max_entry_mcap_sol": [45, 80, 150],
        "min_unique_buyers": [5, 8, 12],
        "stop_loss_pct": [15, 25],
    }
    rows = []
    for combo in itertools.product(*grid.values()):
        cfg = copy.deepcopy(base)
        cfg["strategies"]["sniper"].update(dict(zip(grid, combo)))
        r = run_backtest(cfg, path)
        rows.append((r["realized_pnl_sol"], r["closed_trades"], r["win_rate_pct"], dict(zip(grid, combo))))
    rows.sort(key=lambda x: -x[0])
    print(f"{'PnL SOL':>9} {'Trades':>6} {'Win%':>5}  Parameter")
    for pnl, n, w, p in rows[:12]:
        print(f"{pnl:>9.4f} {n:>6} {w:>5.0f}  {p}")
    print("…")
    for pnl, n, w, p in rows[-3:]:
        print(f"{pnl:>9.4f} {n:>6} {w:>5.0f}  {p}")


if __name__ == "__main__":
    main(sys.argv[1])
