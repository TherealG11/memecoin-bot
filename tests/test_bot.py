import json
import os
import tempfile
import unittest

import yaml

from bot.analysis.wallet_analyzer import per_token, summarize, to_fills
from bot.backtest import run_backtest
from bot.engine import Engine
from bot.execution.paper import PaperExecutor
from bot.models import Event
from bot.risk import RiskManager

ROOT = os.path.dirname(os.path.dirname(__file__))
CFG = yaml.safe_load(open(os.path.join(ROOT, "config.example.yaml")))


TEST_CFG = json.loads(json.dumps(CFG))
TEST_CFG["strategies"]["sniper"].update({"observe_seconds": 8, "min_unique_buyers": 8})
CFG = TEST_CFG


def engine(cfg=CFG):
    c = cfg["costs"]
    return Engine(cfg, PaperExecutor(c["fee_pct"], c["slippage_pct"], c["priority_fee_sol"]), verbose=False)


def launch(mint="M1", t0=1000.0, dev_tokens=30e6, mcap=28.0):
    return Event(t0, "create", mint, "DEV", 1.0, dev_tokens, mcap, symbol="TEST")


def healthy_buys(mint="M1", t0=1000.0, n=10, mcap0=28.0):
    return [Event(t0 + 0.5 + 0.4 * i, "buy", mint, f"W{i}", 0.5, 10e6, mcap0 + i) for i in range(n)]


class SniperTests(unittest.TestCase):
    def test_enters_after_observation_and_takes_profit(self):
        e = engine()
        e.on_event(launch())
        for ev in healthy_buys():
            e.on_event(ev)
        e.tick(1016)
        self.assertIn("M1", e.positions)
        # Preis verdoppelt sich → alle Take-Profits
        for i, mc in enumerate([50, 60, 80, 90]):
            e.on_event(Event(1020 + i, "buy", "M1", "X", 1, 1e6, mc))
        self.assertNotIn("M1", e.positions)
        self.assertGreater(e.closed[0].pnl_sol, 0)

    def test_skips_when_dev_holds_too_much(self):
        e = engine()
        e.on_event(launch(dev_tokens=200e6))
        for ev in healthy_buys():
            e.on_event(ev)
        e.tick(1016)
        self.assertNotIn("M1", e.positions)
        self.assertEqual(e.strategies["sniper"].rejections.get("dev_haelt_zu_viel"), 1)

    def test_dev_sell_triggers_exit(self):
        e = engine()
        e.on_event(launch())
        for ev in healthy_buys():
            e.on_event(ev)
        e.tick(1016)
        e.on_event(Event(1017, "sell", "M1", "DEV", 1.0, 30e6, 30))
        self.assertNotIn("M1", e.positions)
        self.assertEqual(e.closed[0].exit_reason, "Dev hat verkauft")

    def test_stop_loss(self):
        e = engine()
        e.on_event(launch())
        for ev in healthy_buys():
            e.on_event(ev)
        e.tick(1016)
        e.on_event(Event(1020, "sell", "M1", "W1", 3, 10e6, 20))
        self.assertNotIn("M1", e.positions)
        self.assertLess(e.closed[0].pnl_sol, 0)


class RiskTests(unittest.TestCase):
    def test_daily_kill_switch(self):
        r = RiskManager(0.1, 5, 0.25, 100)
        r.on_close(-0.3, now=0)
        self.assertFalse(r.check_buy(0.1, 0, 10, now=10)[0])
        self.assertTrue(r.check_buy(0.1, 0, 10, now=86400 + 10)[0])   # neuer Tag

    def test_position_cap(self):
        r = RiskManager(0.1, 5, 1, 100)
        self.assertFalse(r.check_buy(0.2, 0, 10, now=0)[0])
        self.assertFalse(r.check_buy(0.1, 5, 10, now=0)[0])

    def test_loss_streak_pause(self):
        r = RiskManager(0.1, 5, 10, 100, loss_streak_pause=3, loss_streak_pause_min=30)
        for _ in range(3):
            r.on_close(-0.01, now=100)
        self.assertFalse(r.check_buy(0.1, 0, 10, now=200)[0])
        self.assertTrue(r.check_buy(0.1, 0, 10, now=100 + 1801)[0])


class MomentumTests(unittest.TestCase):
    def test_ladders_in(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["strategies"]["sniper"]["enabled"] = False
        e = engine(cfg)
        e.on_event(launch(mcap=3000))
        t = 1000
        mc = 3000
        for i in range(40):
            t += 3
            mc *= 1.004
            e.on_event(Event(t, "buy", "M1", f"W{i}", 5, 1e6, mc))
        pos = e.positions.get("M1") or e.closed[0]
        self.assertGreater(pos.cost_sol, cfg["risk"]["base_position_sol"] / 4)   # mehr als 1 Tranche


class CopyTests(unittest.TestCase):
    def test_follows_leader_buy_and_sell(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["strategies"]["sniper"]["enabled"] = False
        cfg["strategies"]["momentum"]["enabled"] = False
        cfg["strategies"]["copy"].update({"enabled": True, "wallets": ["LEADER"]})
        e = engine(cfg)
        e.on_event(launch())
        e.on_event(Event(1001, "buy", "M1", "LEADER", 1.0, 30e6, 32))
        self.assertIn("M1", e.positions)
        e.on_event(Event(1050, "sell", "M1", "LEADER", 1.5, 30e6, 45))   # Vorbild verkauft alles
        self.assertNotIn("M1", e.positions)
        self.assertGreater(e.closed[0].pnl_sol, 0)
        self.assertTrue(e.closed[0].exit_reason.startswith("Copy"))


class AllocatorTests(unittest.TestCase):
    def test_weights_follow_results(self):
        from bot.allocator import Allocator
        a = Allocator(0.1, window=30, min_trades=5)
        self.assertEqual(a.factor("x"), 1.0)
        for _ in range(5):
            a.record("x", -0.05)
        self.assertLess(a.factor("x"), 1.0)
        for _ in range(10):
            a.record("y", 0.03)
        self.assertGreater(a.factor("y"), 1.0)
        self.assertLessEqual(a.factor("y"), 2.0)


class BacktestTests(unittest.TestCase):
    def test_backtest_runs(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for ev in [launch()] + healthy_buys() + [Event(1100, "buy", "M1", "Z", 1, 1e6, 70)]:
                f.write(json.dumps(ev.__dict__) + "\n")
        rep = run_backtest(CFG, f.name)
        self.assertEqual(rep["closed_trades"], 1)
        self.assertGreater(rep["realized_pnl_sol"], 0)


class AnalyzerTests(unittest.TestCase):
    def test_parses_buy_and_sell(self):
        me = "ME"
        txs = [
            {"timestamp": 100, "signature": "a", "accountData": [{"account": me, "nativeBalanceChange": -1_000_000_000}],
             "tokenTransfers": [{"toUserAccount": me, "fromUserAccount": "POOL", "mint": "TOK", "tokenAmount": 50e6}]},
            {"timestamp": 400, "signature": "b", "accountData": [{"account": me, "nativeBalanceChange": 1_350_000_000}],
             "tokenTransfers": [{"toUserAccount": "POOL", "fromUserAccount": me, "mint": "TOK", "tokenAmount": 50e6}]},
        ]
        fills = to_fills(me, txs)
        self.assertEqual([f["side"] for f in fills], ["buy", "sell"])
        self.assertAlmostEqual(fills[0]["mcap_sol"], 20.0)
        rows = per_token(fills)
        s = summarize(me, fills, rows, 160)
        self.assertEqual(s["trefferquote_pct"], 100.0)
        self.assertAlmostEqual(s["haltedauer_min_median"], 5.0)

    def test_wsol_wrap_not_double_counted(self):
        # Swap über ein kurzlebiges WSOL-Konto: SOL darf nur einmal zählen.
        me, wsol = "ME", "So11111111111111111111111111111111111111112"
        tbc = lambda amt: [{"account": "ATA", "nativeBalanceChange": 0, "tokenBalanceChanges": [
            {"userAccount": me, "tokenAccount": "ATA", "mint": "TOK",
             "rawTokenAmount": {"tokenAmount": str(int(amt * 1e6)), "decimals": 6}}]}]
        txs = [
            {"timestamp": 100, "signature": "a",
             "accountData": [{"account": me, "nativeBalanceChange": -3_000_000_000, "tokenBalanceChanges": []}] + tbc(4e6),
             "tokenTransfers": [{"fromUserAccount": me, "toUserAccount": "POOL", "mint": wsol, "tokenAmount": 2.97},
                                {"fromUserAccount": "POOL", "toUserAccount": me, "mint": "TOK", "tokenAmount": 4e6}]},
            {"timestamp": 110, "signature": "b",
             "accountData": [{"account": me, "nativeBalanceChange": 3_300_000_000, "tokenBalanceChanges": []}] + tbc(-4e6),
             "tokenTransfers": [{"fromUserAccount": "POOL", "toUserAccount": me, "mint": wsol, "tokenAmount": 3.3},
                                {"fromUserAccount": me, "toUserAccount": "POOL", "mint": "TOK", "tokenAmount": 4e6}]},
        ]
        fills = to_fills(me, txs)
        self.assertEqual([f["side"] for f in fills], ["buy", "sell"])
        self.assertAlmostEqual(fills[0]["sol"], 3.0)
        self.assertAlmostEqual(fills[1]["sol"], 3.3)


if __name__ == "__main__":
    unittest.main()
