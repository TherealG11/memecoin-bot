import unittest

from forward.listing_short_forward import D, H, simulate


def hours(t0, closes, highs=None):
    highs = highs or closes
    return [[t0 + i * H, c, h, c, c] for i, (c, h) in enumerate(zip(closes, highs))]


class ListingForwardTests(unittest.TestCase):
    def test_exit_after_14_days(self):
        hs = hours(0, [100.0] * (14 * 24 - 1) + [80.0] + [10.0] * 5)
        r, t_exit, why, done = simulate(100.0, 0, hs)
        self.assertAlmostEqual(r, 0.2)          # Short verdient 20 %
        self.assertEqual(t_exit, 14 * D)
        self.assertTrue(done)

    def test_stop_at_plus_50_percent(self):
        hs = hours(0, [100.0, 120.0, 130.0], [100.0, 160.0, 130.0])
        r, t_exit, why, done = simulate(100.0, 0, hs)
        self.assertAlmostEqual(r, -(150.0 * 1.002 / 100.0 - 1))
        self.assertEqual(t_exit, 2 * H)
        self.assertTrue(done)

    def test_gap_above_stop_uses_open(self):
        hs = [[0, 200.0, 210.0, 190.0, 200.0]]
        r, _, _, _ = simulate(100.0, 0, hs)
        self.assertAlmostEqual(r, -(200.0 * 1.002 / 100.0 - 1))

    def test_open_trade_not_done(self):
        hs = hours(0, [100.0] * 30 + [90.0])
        r, _, why, done = simulate(100.0, 0, hs)
        self.assertFalse(done)
        self.assertAlmostEqual(r, 0.1)


if __name__ == "__main__":
    unittest.main()
