import unittest

from forward.dip_paper import PARAMS, ref_price, step


def new_state():
    return dict(hist={}, open={}, closed=[], runs=0, started=0)


class ForwardDipTest(unittest.TestCase):
    def test_ref_price_tolerance(self):
        hist = [[0, 1.0], [3600, 2.0]]
        self.assertEqual(ref_price(hist, 4 * 3600, 4), 1.0)        # genau 4 h alt
        self.assertIsNone(ref_price(hist, 9 * 3600, 4))            # zu alt

    def test_buy_after_drop_and_take_profit(self):
        s = new_state()
        H = 3600
        for i in range(5):                                           # 4 Stunden stabiler Kurs
            step(s, {"A": (1.0, 100000)}, i * H)
        self.assertEqual(s["open"], {})
        ev = step(s, {"A": (0.7, 100000)}, 5 * H)                    # -30 % gegenüber vor 4 h
        self.assertEqual([k for k, _ in ev], ["kauf"])
        ev = step(s, {"A": (0.82, 100000)}, 6 * H)                   # +17 % über Einstieg
        self.assertEqual(ev[0][0], "verkauf")
        self.assertEqual(ev[0][1]["reason"], "ziel")
        self.assertAlmostEqual(s["closed"][0]["pnl_pct"], round(100 * (0.82 / 0.7 - 1 - PARAMS["cost"]), 2))

    def test_stop_from_candle_and_no_small_drop(self):
        s = new_state()
        H = 3600
        for i in range(5):
            step(s, {"A": (1.0, 100000), "B": (1.0, 100000)}, i * H)
        ev = step(s, {"A": (0.7, 100000), "B": (0.9, 100000)}, 5 * H)
        self.assertEqual([t["pool"] for _, t in ev], ["A"])          # B fiel nur 10 %
        candles = {"A": [[5 * H, 0.7, 0.72, 0.5, 0.71, 1]]}          # Tief unter dem Stop, Kurs danach erholt
        ev = step(s, {"A": (0.71, 100000), "B": (0.9, 100000)}, 6 * H, candles=candles)
        self.assertEqual(ev[0][1]["reason"], "stop")
        self.assertAlmostEqual(ev[0][1]["exit"], 0.7 * 0.8)

    def test_low_liquidity_and_time_exit(self):
        s = new_state()
        H = 3600
        for i in range(5):
            step(s, {"A": (1.0, 100000), "C": (1.0, 1000)}, i * H)
        ev = step(s, {"A": (0.7, 100000), "C": (0.5, 1000)}, 5 * H)
        self.assertEqual([t["pool"] for _, t in ev], ["A"])          # C hat zu wenig Liquidität
        for i in range(6, 29):
            ev = step(s, {"A": (0.72, 100000)}, i * H)
            self.assertEqual([e for e in ev if e[0] == "verkauf"], [])
        ev = step(s, {"A": (0.72, 100000)}, 29 * H)                  # 24 h gehalten
        self.assertEqual(ev[0][1]["reason"], "zeit")


if __name__ == "__main__":
    unittest.main()
