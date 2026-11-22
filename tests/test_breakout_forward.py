import unittest

from forward import breakout_forward as bf

H = 3600


def candles(prices, start=0):
    return [(start + (i + 1) * H, p * 1.001, p) for i, p in enumerate(prices)]


class BreakoutForwardTests(unittest.TestCase):
    def test_no_trade_without_breakout(self):
        c = candles([100.0 + (i % 5) * 0.1 for i in range(1500)])
        pnl, pos, trades = bf.replay(c, start_ts=0, stake=100)
        self.assertEqual(trades, [])
        self.assertIsNone(pos)

    def test_breakout_buys_and_sells_after_hold(self):
        p = [100.0 + (i % 2) * 0.5 for i in range(1300)] + [110.0] * 200
        c = candles(p)
        pnl, pos, trades = bf.replay(c, start_ts=0, stake=100)
        self.assertEqual(trades[0][1], "kauf")
        self.assertEqual(trades[1][1], "verkauf")
        buy_i = [t for t, *_ in c].index(trades[0][0])
        sell_i = [t for t, *_ in c].index(trades[1][0])
        self.assertEqual(sell_i - buy_i, bf.HOLD)
        self.assertLessEqual(trades[0][3], 100 * bf.FAKTOR)

    def test_hours_before_start_are_ignored(self):
        p = [100.0] * 1300 + [110.0] + [110.0] * 10
        c = candles(p)
        _, _, trades = bf.replay(c, start_ts=c[-1][0] + H, stake=100)
        self.assertEqual(trades, [])


if __name__ == "__main__":
    unittest.main()
