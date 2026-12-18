import unittest

from papierkonto import core


class T(unittest.TestCase):
    def test_tags(self):
        ev = {"title": "Call: Foo", "message": "https://x.com/a/status/1\nUNSICHER: Ankündigung\nCluster: 5 Wallets", "click": "https://gmgn.ai/sol/token/" + "A" * 40}
        t = core.tags_von(ev)
        self.assertEqual(t["art"], "Call Dritter")
        self.assertEqual(t["urteil"], "UNSICHER")
        self.assertEqual(t["cluster"], "Cluster-Warnung")
        self.assertEqual(core.extract_ca(ev), "A" * 40)

    def test_ca_aus_text(self):
        ca = "9" * 3 + "B" * 40
        self.assertEqual(core.extract_ca({"message": f"Foo\n{ca}\nMeme"}), ca)

    def test_phase(self):
        self.assertEqual(core.phase_von("pumpfun"), "Bonding Curve")
        self.assertEqual(core.phase_von("pumpswap"), "migriert")

    def test_varianten(self):
        sig = {"ca": "X", "ts": 0, "tags": {"art": "Welle"}}
        p = core.neue_position(sig, 1.0, 20000, "pumpfun", 3, 0)
        core.tick(p, 2.1, 60)
        self.assertEqual(p["exits"]["TP+100/SL-30"]["grund"], "ziel")
        core.tick(p, 0.5, 120)
        self.assertEqual(p["exits"]["TP+50/SL-20"]["grund"], "ziel")  # schon gesetzt, bleibt
        self.assertGreater(p["exits"]["TP+100/SL-30"]["ret"], 0.9)

    def test_stop_und_ende(self):
        p = core.neue_position({"ca": "X", "ts": 0, "tags": {"art": "Welle"}}, 1.0, 0, "", None, 0)
        core.tick(p, 0.5, 60)
        self.assertEqual(p["exits"]["TP+100/SL-30"]["grund"], "stop")
        core.tick(p, 0.5, core.MAX_TRACK_S + 1)
        self.assertFalse(p["offen"])
        self.assertIn("Meldungsart", core.bericht([p], 0, 1))

    def test_kein_kurs(self):
        p = core.neue_position({"ca": "X", "ts": 0, "tags": {"art": "Welle"}}, 1.0, 0, "", None, 0)
        core.tick(p, None, 600)
        self.assertEqual(p["exits"], {})
        core.tick(p, None, core.KEIN_KURS_S + 1)
        self.assertTrue(p["kein_kurs"])


if __name__ == "__main__":
    unittest.main()
