import unittest

from forward.dip_forward import PARAMS, replay

H = 3600


def candles(closes, highs=None, lows=None):
    out = []
    for i, cl in enumerate(closes):
        o = closes[i - 1] if i else cl
        out.append([i * H, o, (highs or {}).get(i, max(o, cl)), (lows or {}).get(i, min(o, cl)), cl, 1000])
    return out


class ForwardDipTest(unittest.TestCase):
    def test_buy_after_drop_and_take_profit(self):
        c = candles([1, 1, 1, 1, 1, 0.7, 0.72, 0.85, 0.85])          # Stunde 5: -30 % in 4 h
        closed, op = replay(c, 0, 100 * H)
        self.assertIsNone(op)
        self.assertEqual(len(closed), 1)
        t = closed[0]
        self.assertEqual(t["reason"], "ziel")
        self.assertAlmostEqual(t["entry"], 0.7)                        # Eröffnung der Stunde 6
        self.assertAlmostEqual(t["pnl_pct"], round(100 * (PARAMS["tp"] - PARAMS["cost"]), 2))

    def test_stop_and_small_drop_ignored(self):
        closed, _ = replay(candles([1, 1, 1, 1, 1, 0.9, 0.9, 0.9]), 0, 100 * H)
        self.assertEqual(closed, [])                                   # nur -10 %
        c = candles([1, 1, 1, 1, 1, 0.7, 0.7, 0.71], lows={7: 0.5})
        closed, _ = replay(c, 0, 100 * H)
        self.assertEqual(closed[0]["reason"], "stop")
        self.assertAlmostEqual(closed[0]["exit"], 0.7 * 0.8)

    def test_signals_before_start_are_ignored(self):
        c = candles([1, 1, 1, 1, 1, 0.7, 0.72, 0.85, 0.85])
        closed, op = replay(c, 7 * H, 100 * H)                         # Signale der Stunden 5 und 6 liegen vor dem Start
        self.assertEqual((closed, op), ([], None))

    def test_open_position_and_time_exit(self):
        c = candles([1, 1, 1, 1, 1, 0.7] + [0.72] * 10)
        closed, op = replay(c, 0, 100 * H)
        self.assertEqual(closed, [])
        self.assertAlmostEqual(op["entry"], 0.7)                       # noch keine 24 Stunden gehalten
        c = candles([1, 1, 1, 1, 1, 0.7] + [0.72] * 30)
        closed, op = replay(c, 0, 100 * H)
        self.assertEqual(closed[0]["reason"], "zeit")
        self.assertAlmostEqual(closed[0]["exit"], 0.72)

    def test_unfinished_hour_gives_no_signal(self):
        c = candles([1, 1, 1, 1, 1, 0.7, 0.7])
        closed, op = replay(c, 0, 5 * H + 100)                         # Stunde 5 läuft noch
        self.assertEqual((closed, op), ([], None))


if __name__ == "__main__":
    unittest.main()
