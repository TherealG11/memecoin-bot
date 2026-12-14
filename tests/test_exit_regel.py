import importlib.util
import math
import os
import unittest

_p = os.path.join(os.path.dirname(__file__), "..", "research", "exit_regel", "sniper_eval.py")
_spec = importlib.util.spec_from_file_location("sniper_eval", _p)
se = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(se)

VREF = 31_000_000_000


def row(slot, t, f, user="X", buy=1):
    """Trade, nach dem der Marktpreis das f-fache des Einstiegspreises ist."""
    vs = VREF * math.sqrt(f)
    return [slot, t, slot * 10, buy, user, 0.1, 1000.0, vs, se.K0 / vs, None, None]


def launch(trades):
    dev = [100, 1000.0, 1, 1, "DEV", 1.0, 30e6, VREF, se.K0 / VREF, None, None]
    return {"cslot": 100, "crecv": 1000.0, "creator": "DEV", "tr": [dev] + trades}


def slot_at(t):
    return 100 + int((t - 1000) / 0.4)


CLK = se.Clock([[s, 1000 + (s - 100) * 0.4] for s in range(100, 100 + 6000)])
AMEN = ("amen", 0.2, 10)


def run(trades, rule=AMEN):
    L = launch(trades)
    es = se.entry_slot(L, CLK, "alle_b1", {})
    return se.simulate(L, CLK, es, rule, 0.1, 0.0, True, 1800.0)


class ExitRuleTests(unittest.TestCase):
    def test_entry_is_block_after_launch(self):
        self.assertEqual(se.entry_slot(launch([]), CLK, "alle_b1", {}), 101)

    def test_swing_then_back_at_entry(self):
        r = run([row(slot_at(t), t, f) for t, f in ((1004, 0.78), (1010, 0.74), (1030, 0.85), (1100, 0.99))])
        self.assertEqual(r["why"], "zurueck_beim_einstieg")
        self.assertAlmostEqual(r["ret"], 0.99 * (1 - se.FEE) ** 2 - 1, delta=0.01)

    def test_keeps_falling_exit_after_one_minute_without_more_trades(self):
        r = run([row(slot_at(t), t, f) for t, f in ((1004, 0.78), (1010, 0.70))])
        self.assertEqual(r["why"], "weiter_gefallen")
        self.assertAlmostEqual(r["ret"], 0.70 * (1 - se.FEE) ** 2 - 1, delta=0.01)

    def test_keeps_falling_sells_at_price_one_minute_later(self):
        r = run([row(slot_at(t), t, f) for t, f in ((1004, 0.78), (1010, 0.70), (1050, 0.60), (1080, 0.50))])
        self.assertEqual(r["why"], "weiter_gefallen")
        self.assertAlmostEqual(r["ret"], 0.60 * (1 - se.FEE) ** 2 - 1, delta=0.01)

    def test_quick_win_with_few_buyers_sells_everything(self):
        r = run([row(slot_at(1003), 1003, 1.1, "A"), row(slot_at(1005), 1005, 1.25, "B")])
        self.assertEqual(r["why"], "wenig_leute")
        self.assertAlmostEqual(r["ret"], 1.25 * (1 - se.FEE) ** 2 - 1, delta=0.01)

    def test_win_with_many_buyers_keeps_ten_percent(self):
        tr = [row(slot_at(1001 + i), 1001 + i, 1.0 + 0.01 * i, f"W{i}") for i in range(12)]
        tr.append(row(slot_at(1020), 1020, 1.25, "W99"))
        tr.append(row(slot_at(2000), 2000, 3.0, "W100"))
        r = run(tr)
        self.assertEqual(r["why"], "teilgewinn")
        expect = (0.9 * 1.25 + 0.1 * 3.0) * (1 - se.FEE) ** 2 - 1
        self.assertAlmostEqual(r["ret"], expect, delta=0.02)

    def test_few_people_after_two_minutes_exits_dead_coin(self):
        r = run([row(slot_at(1003), 1003, 0.95, "A")], rule=("amen", 0.2, 10, 120))
        self.assertEqual(r["why"], "wenig_leute_raus")
        self.assertAlmostEqual(r["ret"], 0.95 * (1 - se.FEE) ** 2 - 1, delta=0.01)

    def test_many_people_pass_the_two_minute_check(self):
        tr = [row(slot_at(1001 + i), 1001 + i, 1.0 - 0.001 * i, f"W{i}") for i in range(12)]
        tr.append(row(slot_at(1300), 1300, 0.97, "W50"))
        r = run(tr, rule=("amen", 0.2, 10, 120))
        self.assertEqual(r["why"], "fensterende")

    def test_simple_exit_leaves_when_dev_sells(self):
        L = launch([row(slot_at(1003), 1003, 1.05, "A"), row(slot_at(1006), 1006, 0.9, "DEV", buy=0)])
        es = se.entry_slot(L, CLK, "alle_b1", {})
        r = se.simulate(L, CLK, es, ("einfach", 0.3, 0.2, 600, True), 0.1, 0.0, True, 1800.0)
        self.assertEqual(r["why"], "dev_verkauft")


if __name__ == "__main__":
    unittest.main()
