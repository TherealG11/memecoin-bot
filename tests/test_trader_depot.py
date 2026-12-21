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


def days3(rows, first=DAY0 - 3 * D):
    """rows: Liste von (hoch, tief, schluss)."""
    return [(first + i * D, h, l, c) for i, (h, l, c) in enumerate(rows)]


def limit_plan(**einstieg):
    e = {"zeit_utc": T0, "usd": 30.0, "limit_kauf": 90.0}
    e.update(einstieg)
    return plan(einstieg=e, stopp_schluss_unter=85.0, stopp_nach_erstem_nachkauf=95.0)


# Vorlauf 11. bis 13.12., dann der Tag des Festlegens (14.12., T0 um 09:00 UTC)
VORLAUF = [(100, 80, 95), (100, 95, 98), (100, 95, 98), (100, 85, 98)]


class BedingterEinstiegTests(unittest.TestCase):
    def test_limit_fills_only_from_first_full_day_after_fixing(self):
        # Tiefs unter 90 am 11.12. und am Tag des Festlegens zählen nicht, erst der 15.12.
        r = replay(limit_plan(), days3(VORLAUF + [(99, 89, 92), (96, 91, 95)]))
        self.assertEqual(r["trades"], [("15.12.2026", "kauf", 90.0, 30.0, "Einstieg (Kauforder)")])
        q = 30 * (1 - COST) / 90
        self.assertAlmostEqual(r["value"], -30 + q * 95)
        self.assertFalse(r["waiting"])

    def test_stop_applies_on_the_fill_day(self):
        r = replay(limit_plan(), days3(VORLAUF + [(99, 80, 84)]))
        self.assertEqual([t[4] for t in r["trades"]], ["Einstieg (Kauforder)", "Stopp"])
        self.assertEqual(r["closed"], "15.12.2026")
        q = 30 * (1 - COST) / 90
        self.assertAlmostEqual(r["value"], -30 + q * 84 * (1 - COST))

    def test_breakout_buys_at_close_and_waits_a_day_for_targets_and_adds(self):
        p = plan(einstieg={"zeit_utc": T0, "usd": 30.0, "schluss_ueber": 110.0})
        # 15.12.: Hoch über Ziel 1 und Schluss über der Nachkaufmarke, aber das ist der Kauftag
        r = replay(p, days3(VORLAUF + [(135, 100, 112), (131, 110, 125)]))
        self.assertEqual([t[4] for t in r["trades"]], ["Einstieg (Ausbruch)", "Ziel 1"])
        self.assertEqual(r["trades"][0][:3], ("15.12.2026", "kauf", 112))
        self.assertEqual(r["trades"][1][0], "16.12.2026")

    def test_waiting_and_expired_without_fill(self):
        bis = {"gueltig_bis_utc": "2026-12-17T00:00:00Z"}
        r = replay(limit_plan(limit_kauf=50.0, **bis), days3(VORLAUF + [(99, 89, 92)]))
        self.assertTrue(r["waiting"])
        self.assertEqual((r["value"], r["trades"]), (0.0, []))
        r = replay(limit_plan(limit_kauf=50.0, **bis), days3(VORLAUF + [(99, 89, 92), (99, 89, 92)]))
        self.assertTrue(r["expired"])
        self.assertFalse(r["waiting"])
        # nach dem Verfall wird nicht mehr gekauft, auch wenn das Limit erreicht wird
        r = replay(limit_plan(**bis), days3(VORLAUF + [(99, 95, 96), (99, 95, 96), (99, 40, 45)]))
        self.assertTrue(r["expired"])
        self.assertEqual(r["trades"], [])

    def test_no_expiry_keeps_waiting(self):
        r = replay(limit_plan(limit_kauf=50.0), days3(VORLAUF + [(99, 89, 92)] * 5))
        self.assertTrue(r["waiting"])
        self.assertFalse(r["expired"])


if __name__ == "__main__":
    unittest.main()
