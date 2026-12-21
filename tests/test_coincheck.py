import os
import tempfile
import unittest

from coincheck import pruefung as p


def paar(ca, name="Test", sym="TST", mc=10_000, liq=5_000, x="", t=1_000_000, dex="pumpswap"):
    d = {"chainId": "solana", "dexId": dex, "baseToken": {"address": ca, "name": name, "symbol": sym}, "marketCap": mc,
         "pairCreatedAt": t * 1000, "info": {"socials": [{"type": "twitter", "url": x}] if x else []}}
    if liq is not None:
        d["liquidity"] = {"usd": liq}
    return d


class KopienTest(unittest.TestCase):
    def test_original_mit_x_und_fake_kopien(self):
        # wie PSC: das Original hat X-Link, die Kopien zeigen hohe MC mit fast keiner Liquidität
        ps = [paar("ECHT", mc=30_000, liq=10_000, x="https://x.com/psc/status/1"), paar("K1", mc=124_000, liq=0),
              paar("K2", mc=28_000, liq=12), paar("K3", mc=31_000, liq=42_000)]
        rang = p.kopien_rang(ps, "Test", "TST", 1_000_000)
        self.assertEqual(rang[0]["ca"], "ECHT")
        self.assertEqual(p.kopie_urteil("ECHT", rang)["status"], "original")
        k = p.kopie_urteil("K2", rang)
        self.assertEqual((k["status"], k["original"]), ("kopie", "ECHT"))

    def test_x_link_wiederverwendet(self):
        ps = [paar("ALT", mc=5_000, x="https://x.com/proj", t=100), paar("NEU", mc=50_000, x="https://x.com/proj", t=200)]
        k = p.kopie_urteil("NEU", p.kopien_rang(ps, "Test", "TST", 200))
        self.assertEqual((k["status"], k["grund"]), ("kopie", "x_wiederverwendet"))

    def test_gleiches_symbol_nur_im_fenster(self):
        ps = [paar("A", name="Alpha"), paar("B", name="Beta", t=1_000_000 + 3 * 86400)]
        self.assertEqual(len(p.kopien_rang(ps, "Alpha", "TST", 1_000_000)), 1)

    def test_kurve_ohne_liquiditaet_ist_kein_fake(self):
        rang = p.kopien_rang([paar("C", liq=None, dex="pumpfun", mc=8_000)], "Test", "TST")
        self.assertEqual(rang[0]["score"], 8_000 * 0.5)


class LiquiditaetTest(unittest.TestCase):
    def test_fake_liquiditaet_rot(self):
        self.assertEqual(p.liq_signale(paar("A", mc=28_000, liq=12), [])[-1]["stufe"], "rot")

    def test_kurve_gruen(self):
        self.assertEqual(p.liq_signale(paar("A", liq=None, dex="pumpfun"), [])[-1]["stufe"], "gruen")

    def test_fake_nebenpool(self):
        haupt = paar("A", mc=4_000, liq=4_000)
        s = p.liq_signale(haupt, [haupt, paar("A", mc=25_000, liq=7)])
        self.assertTrue(any("Fake-Pool" in x["de"] for x in s))


class DevTest(unittest.TestCase):
    def tx(self, dev, mint, logs, pre=None, post=None, sol=(0, 0)):
        return {"blockTime": 1, "meta": {"err": None, "logMessages": logs, "preTokenBalances": pre or [], "postTokenBalances": post or [],
                                         "preBalances": [sol[0]], "postBalances": [sol[1]]},
                "transaction": {"message": {"accountKeys": [{"pubkey": dev}],
                                            "instructions": [{"programId": p.PUMP_PROGRAMM, "accounts": [mint]}]}}}

    def test_launches_nur_create(self):
        txs = [self.tx("D", "M1pump", ["Program log: Instruction: Create"]), self.tx("D", "M2pump", ["Program log: Instruction: CreateV2"]),
               self.tx("D", "X", ["Program log: Instruction: CreateFeeSharingConfig"]), self.tx("ANDERER", "M3", ["Program log: Instruction: Create"])]
        self.assertEqual([l["ca"] for l in p.launches_aus_tx(txs, "D")], ["M1pump", "M2pump"])

    def test_serien_launcher(self):
        z = p.dev_zusammenfassung([{"ca": "C"}] + [{"ca": f"x{i}", "mc": 1_000} for i in range(4)], "C")
        self.assertTrue(z["serie"])
        self.assertFalse(p.dev_zusammenfassung([{"ca": "C"}, {"ca": "a", "mc": 200_000}, {"ca": "b", "mc": 0}], "C")["serie"])

    def test_dev_gewinn(self):
        bal = lambda n: [{"mint": "M", "owner": "D", "uiTokenAmount": {"uiAmount": n}}]
        txs = [self.tx("D", "M", [], pre=[], post=bal(100), sol=(5e9, 4e9)), self.tx("D", "M", [], pre=bal(100), post=bal(0), sol=(4e9, 12e9))]
        h = p.dev_handel(txs, "D", "M")
        self.assertAlmostEqual(h["sol_netto"], 7.0)
        self.assertEqual(h["verkauft"], 100)


class UrteilTest(unittest.TestCase):
    def test_farben(self):
        g, y, r = p.signal("gruen", "", ""), p.signal("gelb", "", ""), p.signal("rot", "", "")
        self.assertEqual(p.urteil([g, g, r])["farbe"], "rot")
        self.assertEqual(p.urteil([g, y, y])["farbe"], "gelb")
        self.assertEqual(p.urteil([g, g, y])["farbe"], "gruen")
        self.assertEqual(p.urteil([y])["farbe"], "gelb")

    def test_ca_pruefung(self):
        self.assertTrue(p.gueltige_ca("3FhbkkAP7BWmxniSTuNmaknQcsRS4rShhuywrqjupump"))
        self.assertFalse(p.gueltige_ca("0xabc"))
        self.assertFalse(p.gueltige_ca("../etc/passwd"))


class VerlaufTest(unittest.TestCase):
    def test_speichern_und_nachpruefen(self):
        from coincheck import verlauf
        with tempfile.TemporaryDirectory() as d:
            verlauf.DATEI = os.path.join(d, "u.jsonl")
            r = {"ca": "A", "name": "a", "symbol": "a", "zeit": 1_000, "urteil": {"farbe": "rot"}, "markt": {"mc": 50_000, "preis": 1},
                 "gruppen": {"x": [{"stufe": "rot", "de": "Fake"}]}}
            verlauf.speichere(r)
            verlauf.speichere(r)   # gleicher Tag: nur einmal
            self.assertEqual(len(verlauf.liste()), 1)
            self.assertEqual(verlauf.trage_ein({"A": 2_000}, now=1_000 + 25 * 3600), 1)
            st = verlauf.statistik()
            self.assertEqual((st["rot"]["geprueft"], st["rot"]["tot"]), (1, 1))
        self.assertEqual(verlauf.ergebnis(10_000, None), "tot")
        self.assertEqual(verlauf.ergebnis(10_000, 30_000), "gestiegen")


if __name__ == "__main__":
    unittest.main()
