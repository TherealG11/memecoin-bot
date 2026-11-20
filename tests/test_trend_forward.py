import unittest

from forward.trend_forward import COST, STAKE, replay

D = 86400


def candles(prices, start=0):
    return [(start + i * D, p) for i, p in enumerate(prices)]


class TrendForwardTests(unittest.TestCase):
    def test_hold_buys_at_start_and_pays_cost(self):
        c = candles([100.0] * 10 + [110.0])
        v, held, trades = replay(c, "halten", start_ts=5 * D)
        self.assertTrue(held)
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(v, STAKE * (1 - COST) * 1.1)

    def test_days_before_start_are_ignored(self):
        c = candles([50.0] * 5 + [100.0] * 6)
        v, _, trades = replay(c, "halten", start_ts=5 * D)
        self.assertEqual(trades[0][2], 100.0)
        self.assertAlmostEqual(v, STAKE * (1 - COST))

    def test_sma50_sells_below_average(self):
        prices = [100.0] * 60 + [200.0] * 5 + [50.0]
        v, held, trades = replay(candles(prices), "sma50", start_ts=62 * D)
        self.assertFalse(held)
        self.assertEqual([t[1] for t in trades], ["kauf", "verkauf"])
        self.assertAlmostEqual(v, STAKE * (1 - COST) / 200 * 50 * (1 - COST))

    def test_sma200_waits_for_enough_history(self):
        v, held, trades = replay(candles([100.0 + i for i in range(150)]), "sma200", start_ts=0)
        self.assertFalse(held)
        self.assertEqual(trades, [])
        self.assertEqual(v, STAKE)

    def test_donch_state_carries_over_start(self):
        # Ausbruch vor dem Start: am Starttag wird gekauft, obwohl kein neues Hoch entsteht
        prices = [100.0] * 25 + [120.0] + [119.0] * 3
        v, held, trades = replay(candles(prices), "donch", start_ts=27 * D)
        self.assertTrue(held)
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0][2], 119.0)


if __name__ == "__main__":
    unittest.main()
