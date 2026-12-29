"""Memecoin-Bot – Einstiegspunkt.

  python main.py paper                      # live Daten, simuliertes Geld (Standard)
  python main.py backtest data/events.jsonl # aufgezeichnete Daten durchspielen
  python main.py analyze <WALLET> [<WALLET> …]   # Trader-Wallets analysieren (HELIUS_API_KEY nötig)
  python main.py live                       # echtes Geld – erst nach langem Paper-Test!
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

import yaml


def load_cfg(path: str) -> dict:
    if not os.path.exists(path):
        path = "config.example.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def cmd_run(cfg: dict, live: bool) -> None:
    from bot.data.feed import run_feed
    from bot.engine import Engine
    from bot.execution.paper import PaperExecutor

    c = cfg["costs"]
    if live:
        if cfg.get("mode") != "live":
            sys.exit("config.yaml: mode muss 'live' sein.")
        from bot.execution.live import LiveExecutor
        rpc = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
        executor = LiveExecutor(rpc, c)
    else:
        executor = PaperExecutor(c["fee_pct"], c["slippage_pct"], c["priority_fee_sol"])
    os.makedirs("data", exist_ok=True)
    eng = Engine(cfg, executor, journal_path="data/journal.jsonl")
    print(f"Modus: {'LIVE' if live else 'PAPER'} | Startkapital {eng.cash} SOL | Strategien: {', '.join(eng.strategies)}")
    try:
        asyncio.run(run_feed(eng, cfg["feed"]["url"], cfg["feed"].get("record_file"), cfg["feed"].get("rpc_ws"),
                             tick_s=cfg["feed"].get("tick_s", 1.0)))
    except KeyboardInterrupt:
        pass
    finally:
        print(json.dumps(eng.report(), indent=2, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("paper")
    sub.add_parser("live")
    b = sub.add_parser("backtest")
    b.add_argument("events")
    b.add_argument("-v", action="store_true")
    a = sub.add_parser("analyze")
    a.add_argument("wallets", nargs="+")
    a.add_argument("--max-tx", type=int, default=None)
    args = ap.parse_args()
    cfg = load_cfg(args.config)

    if args.cmd in ("paper", "live"):
        cmd_run(cfg, live=args.cmd == "live")
    elif args.cmd == "backtest":
        from bot.backtest import run_backtest
        print(json.dumps(run_backtest(cfg, args.events, verbose=args.v), indent=2, ensure_ascii=False))
    elif args.cmd == "analyze":
        from bot.analysis.wallet_analyzer import analyze
        key = os.environ.get("HELIUS_API_KEY")
        if not key:
            print("Kein HELIUS_API_KEY – nutze den öffentlichen RPC (langsam, nur Stichprobe).")
        for w in args.wallets:
            max_tx = args.max_tx or (50000 if key else 300)
            print(json.dumps(analyze(w, key, cfg.get("sol_usd", 160), max_tx), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
