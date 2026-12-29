import json
import unittest

from bot.models import Event
from tests.test_bot import CFG, engine, launch


def flip_engine():
    cfg = json.loads(json.dumps(CFG))
    for k in ("sniper", "momentum", "flash", "copy"):
        cfg["strategies"][k]["enabled"] = False
    cfg["strategies"]["flip"]["enabled"] = True
    return engine(cfg)


class FlipTests(unittest.TestCase):
    def test_buys_immediately_and_sells_after_hold(self):
        e = flip_engine()
        e.on_event(launch())
        self.assertIn("M1", e.positions)                 # sofort gekauft, ohne Tick
        e.tick(1000.5)
        self.assertIn("M1", e.positions)                 # Haltezeit noch nicht erreicht
        e.tick(1001.0)
        self.assertEqual(len(e.closed), 1)
        self.assertTrue(e.closed[0].exit_reason.startswith("Zeit-Exit"))

    def test_dev_sell_exits_before_hold_time(self):
        e = flip_engine()
        e.on_event(launch())
        e.on_event(Event(1000.2, "sell", "M1", "DEV", 0.5, 10e6, 27.0))
        self.assertEqual(len(e.closed), 1)
        self.assertTrue(e.closed[0].exit_reason.startswith("Dev-Sell"))

    def test_skips_late_launch_and_big_dev(self):
        e = flip_engine()
        e.on_event(launch(mint="M2", dev_tokens=200e6))
        self.assertNotIn("M2", e.positions)
        self.assertEqual(e.report()["flip_rejections"], {"dev_haelt_zu_viel": 1})


if __name__ == "__main__":
    unittest.main()
