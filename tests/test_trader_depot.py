import unittest

from forward.trader_depot import COST, D, replay, ts

T0 = "2026-12-14T09:00:00Z"
DAY0 = ts(T0) - ts(T0) % D


def plan(**kw):
    p = {
        "einstieg": {"zeit_utc": T0, "kurs": 100.0, "usd": 30.0},
        "nachkauf": [{"usd": 30.0, "schluss_ueber": 110.0}, {"usd": 40.0, "schluss_ueber_sma": 3}],
        "stopp_schluss_unter": 95.0,
        "stopp_nach_erstem_nachkauf": 100.0,
        "ziele": [{"hoch_ueber": 130.0, "verkauf_anteil": 1 / 3}, {"hoch_ueber": 150.0, "verkauf_anteil": 0.5}],
        "rest_raus_unter_tief_tage": 2,
    }
    p.update(kw)
    return p


def days(rows, first=DAY0 - 3 * D):
    """rows: Liste von (hoch, schluss); Tief ist egal."""
    return [(first + i * D, h, 0.0, c) for i, (h, c) in enumerate(rows)]


class TraderDepotTests(unittest.TestCase):
    def test_stop_sells_everything_at_close(self):
        # drei Tage Vorlauf mit hohen Kursen (Durchschnitt bleibt oben), dann Einstiegstag und Absturz
        r = replay(plan(), days([(200, 200), (200, 200), (200, 200), (101, 99), (97, 94)]))
        self.assertEqual(r["closed"], "15.12.2026")
        self.assertEqual(r["qty"], 0.0)
        q = 30 * (1 - COST) / 100
        self.assertAlmostEqual(r["value"], -30 + q * 94 * (1 - COST))

    def test_first_add_moves_stop_but_not_above_price(self):
        r = replay(plan(), days([(200, 200), (200, 200), (200, 200), (101, 100), (112, 111), (105, 99)]))
        kinds = [t[4] for t in r["trades"]]
        self.assertEqual(kinds, ["Einstieg", "Nachkauf 1", "Stopp"])
        self.assertEqual(r["trades"][-1][2], 99)

    def test_targets_block_further_adds_and_trail_closes_rest(self):
        rows = [(90, 90), (90, 90), (90, 90), (101, 100), (112, 111), (131, 125), (128, 126), (126, 120)]
        r = replay(plan(), days(rows))
        kinds = [t[4] for t in r["trades"]]
        # Tag 4: Schluss 111 > 110 und > Durchschnitt -> beide Nachkäufe; Tag 5: Ziel 1 bei 130;
        # Tag 7: Schluss 120 unter dem tiefsten Schluss der 2 Tage davor -> Rest raus
        self.assertEqual(kinds, ["Einstieg", "Nachkauf 1", "Nachkauf 2", "Ziel 1", "Schluss unter 2-Tage-Tief"])
        self.assertEqual(r["qty"], 0.0)

    def test_open_position_is_valued_at_last_close(self):
        r = replay(plan(), days([(200, 200), (200, 200), (200, 200), (101, 100), (104, 102)]))
        self.assertIsNone(r["closed"])
        q = 30 * (1 - COST) / 100
        self.assertAlmostEqual(r["value"], -30 + q * 102)

    def test_days_before_entry_do_not_value_the_position(self):
        # nur Tage vor dem Einstieg abgeschlossen: Bewertung zum Einstiegskurs, nicht zum alten Schluss
        r = replay(plan(), days([(200, 200), (200, 200), (200, 200)]))
        self.assertIsNone(r["last_day"])
        q = 30 * (1 - COST) / 100
        self.assertAlmostEqual(r["value"], -30 + q * 100)


if __name__ == "__main__":
    unittest.main()
