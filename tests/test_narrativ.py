import unittest
from narrativ.core import Coin, Waves, evaluate, pick_original


def coin(i, name, tw="", t=0.0):
    c = Coin(f"M{i}", name, "", f"dev{i}", t, meta={"twitter": tw})
    c.holdings[c.creator] = 20e6
    return c


class T(unittest.TestCase):
    def test_wave_and_original(self):
        w = Waves(900, 4)
        hot = []
        cs = [coin(0, "VoiceBot", "https://x.com/real_dev"), coin(1, "Voicebot Official", "https://x.com/real_dev", 5),
              coin(2, "VOICEBOT", "", 8), coin(3, "Voicebot x", "https://x.com/other", 9)]
        for c in cs:
            hot += w.add(c)
        self.assertIn("voicebot", hot)
        r = pick_original(w.members("voicebot", 20), author="real_dev")
        self.assertEqual(r[0][1].mint, "M0")  # Autor passt und frühester; Kopie M1 mit gleichem Link wird abgewertet
        self.assertEqual(r[0][1].mint, "M0")

    def test_red_signals(self):
        c = coin(0, "x", "https://x.com/a")
        c.mcap_sol = 100
        c.holdings["w"] = 400e6
        ev = evaluate(c, 3000, 150)
        self.assertEqual(ev["urteil"], "NEIN")
        self.assertTrue(any("älter" in r for r in ev["rot"]))
        self.assertTrue(any("Top 10" in r for r in ev["rot"]))

    def test_clean_is_unklar_not_ja(self):
        c = coin(0, "x", "https://x.com/a", t=1000)
        c.mcap_sol, c.mint_ok = 100, True
        for i in range(30):
            c.on_trade("buy", f"b{i}", 5e6, 100, 1100 + i)
        ev = evaluate(c, 1500, 150)
        self.assertEqual(ev["rot"], [])
        self.assertEqual(ev["urteil"], "UNKLAR")


if __name__ == "__main__":
    unittest.main()


class TG(unittest.TestCase):
    def test_parse_and_stats(self):
        from narrativ.telegram_tracker import parse_calls, kanal_statistik
        ca = "9" * 40 + "pump"
        page = (f'<div data-post="k/1"><div class="tgme_widget_message_text js-message_text">Buy {ca} now</div>'
                f'<time datetime="2026-12-16T10:00:00+00:00"></time></div>')
        r = parse_calls(page)
        self.assertEqual([x[0] for x in r], [ca])
        st = {"start": 0, "calls": {ca: {"kanal": "k", "p0": 1.0, "ts": 0, "m": {"5m": {"p": 2.5}, "24h": {"p": 0.05, "liq": 0}}}}}
        s = kanal_statistik(st, 1)["k"]
        self.assertEqual(s["quote_2x"], 1.0)
        self.assertEqual(s["rug_quote"], 1.0)

    def test_kategorie(self):
        from narrativ.core import kategorie
        self.assertEqual(kategorie({"website": "https://linktr.ee/x", "description": "x" * 80}), "Meme")
        self.assertEqual(kategorie({"website": "https://myvoice.ai", "description": "Voice assistant for developers, open beta" * 2}), "Projekt")
        self.assertEqual(kategorie(None), "Meme")


class SC(unittest.TestCase):
    def test_schnellcheck(self):
        from narrativ.telegram_tracker import schnellcheck
        self.assertEqual(schnellcheck({"alter_min": 5, "mcap": 20000})[0], "UNKLAR")
        self.assertEqual(schnellcheck({"alter_min": 90, "mcap": 5000})[0], "NEIN")
        self.assertEqual(schnellcheck({})[0], "UNKLAR")


class RD(unittest.TestCase):
    def test_noah_like(self):
        import time as _t
        from narrativ.radar import bewerte
        now = _t.time()
        iso = _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(now - 20 * 60))
        pool = {"attributes": {"pool_created_at": iso, "market_cap_usd": "49000"}}
        info = {"symbol": "LOOT", "websites": ["https://playloot.example"], "twitter_handle": "PlayLootSol",
                "description": "Browser FPS on Solana with real-money stakes, live servers and on-chain payouts.",
                "mint_authority": "no", "freeze_authority": "no", "developer_holding_percentage": "0.0",
                "holders": {"distribution_percentage": None}}
        b = bewerte(pool, info, 90, 10000, now)
        self.assertEqual(b["kat"], "Projekt")
        self.assertTrue(b["handle_passt"])
        self.assertEqual(b["rot"], [])
        info["developer_holding_percentage"] = "12"
        self.assertTrue(any("Dev" in r for r in bewerte(pool, info, 90, 10000, now)["rot"]))
        self.assertIsNone(bewerte(pool, info, 10, 10000, now))


class OR(unittest.TestCase):
    def test_original_copy(self):
        from narrativ.radar import original_oder_kopie, x_key
        k = x_key("alice/status/123")
        self.assertEqual(k, "post:123")
        g = {}
        self.assertEqual(original_oder_kopie("A", 100, k, g), (True, 0))
        self.assertEqual(original_oder_kopie("B", 200, k, g), (False, 1))
        self.assertEqual(x_key("https://x.com/Alice"), "acc:alice")
        self.assertEqual(x_key("i/status/9"), "post:9")


class XC(unittest.TestCase):
    def test_limits_and_handle(self):
        import os, tempfile
        import narrativ.xcheck as x
        x.STATE = os.path.join(tempfile.mkdtemp(), "s.json")
        os.environ["X_MAX_USD_DAY"], os.environ["X_MAX_USD_MONTH"] = "0.10", "1"
        self.assertTrue(x.can_spend(0.06))
        x.record(0.06)
        self.assertFalse(x.can_spend(0.06))          # Tageslimit
        self.assertEqual(x.handle_of("https://x.com/Alice/status/1"), "alice")
        self.assertEqual(x.handle_of("i/status/1"), "")

    def test_no_token(self):
        import asyncio, os
        import httpx
        import narrativ.xcheck as x
        os.environ.pop("X_BEARER_TOKEN", None)
        r = asyncio.run(x.pruefe(httpx.AsyncClient(), "CA", "alice"))
        self.assertFalse(r["ok"])


class XS(unittest.TestCase):
    def test_http_error_is_not_a_red_signal(self):
        import asyncio, os, httpx
        import narrativ.xcheck as x
        os.environ["X_BEARER_TOKEN"] = "t"
        def h(req): return httpx.Response(402, json={"title": "CreditsDepleted"})
        async def go():
            async with httpx.AsyncClient(transport=httpx.MockTransport(h)) as c:
                return await x.pruefe(c, "CA", "https://x.com/alice")
        r = asyncio.run(go())
        self.assertFalse(r["ok"])
        self.assertEqual(r["rot"], [])


class XF(unittest.TestCase):
    def test_fresh_coin_only_warns(self):
        import asyncio, os, httpx
        import tempfile
        import narrativ.xcheck as x
        x.STATE = os.path.join(tempfile.mkdtemp(), "s.json")
        os.environ["X_MAX_USD_DAY"], os.environ["X_MAX_USD_MONTH"] = "50", "500"
        os.environ["X_BEARER_TOKEN"] = "t"
        def h(req):
            if "users/by" in str(req.url):
                return httpx.Response(200, json={"data": {"created_at": "2020-01-01T00:00:00Z", "public_metrics": {"followers_count": 25000}}})
            return httpx.Response(200, json={"meta": {"result_count": 0}})
        async def go(age):
            async with httpx.AsyncClient(transport=httpx.MockTransport(h)) as c:
                return await x.pruefe(c, "CA", "https://x.com/alice", alter_min=age)
        self.assertEqual(asyncio.run(go(3))["rot"], [])
        self.assertEqual(len(asyncio.run(go(60))["rot"]), 1)


class XFirst(unittest.TestCase):
    def test_extract_and_poster(self):
        import time as _t
        from narrativ.xfirst import extract_cas, poster_ok, coin_urteil
        ca = "8yRF4gqzeL4EoDEBW8WgVABLKs66fNbncPEnHJPzADM"
        t = {"text": "launch", "entities": {"urls": [{"expanded_url": f"https://pump.fun/coin/{ca}"}]}}
        self.assertEqual(extract_cas(t), [ca])
        self.assertEqual(extract_cas({"text": "no ca here", "entities": {}}), [])
        now = _t.time()
        u = {"username": "proj", "created_at": "2020-01-01T00:00:00Z", "public_metrics": {"followers_count": 25000}}
        self.assertTrue(poster_ok(u, 5000, 180, now)[0])
        self.assertFalse(poster_ok({**u, "public_metrics": {"followers_count": 100}}, 5000, 180, now)[0])
        iso = _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(now - 600))
        pool = {"fdv_usd": "30000", "pool_created_at": iso}
        info = {"twitter_handle": "proj", "mint_authority": "no", "freeze_authority": "no", "developer_holding_percentage": "1"}
        self.assertEqual(coin_urteil(info, "proj")[0], [])
        self.assertTrue(coin_urteil(info, "other")[0])      # Poster != Coin-Konto = Kopie/Fake
        info2 = {**info, "developer_holding_percentage": "40"}
        self.assertEqual(coin_urteil(info2, "proj", pool, {"top9": 0.9, "max": 0.5})[0], [])   # Holder/Dev filtern nicht
        from narrativ.xfirst import kategorie_von
        self.assertEqual(kategorie_von({"websites": ["https://x.com/a"]}), "Meme")
        self.assertTrue(kategorie_von({"websites": ["https://adm.city"]}).startswith("Projekt"))


class XChart(unittest.TestCase):
    def test_chart_label(self):
        from narrativ.xfirst import chart_zustand
        self.assertIn("frisch", chart_zustand(20, 0.05, 2, 30, 5))
        z = chart_zustand(300, 0.6, 4, 8, 5)
        self.assertIn("schon gelaufen, -60% vom Hoch", z)
        self.assertIn("erholt sich", z)
        self.assertIn("fällt weiter", chart_zustand(300, 0.6, -2, -10, 5))


class XVol(unittest.TestCase):
    def test_volume_after_post(self):
        from narrativ.xfirst import volumen_nach_post
        # Kerzen: [ts, o, h, l, c, v], neueste zuerst; Post bei ts=1000
        mk = lambda vs: [[1000 + 300 * (len(vs) - i - 5), 1, 1, 1, 1, v] for i, v in enumerate(vs)]
        up = [[1900, 0, 0, 0, 0, 5000], [1600, 0, 0, 0, 0, 4000], [1300, 0, 0, 0, 0, 3000], [900, 0, 0, 0, 0, 500], [600, 0, 0, 0, 0, 400], [300, 0, 0, 0, 0, 600]]
        self.assertIn("zieht an", volumen_nach_post(up, 1000))
        dead = [[1900, 0, 0, 0, 0, 50], [1600, 0, 0, 0, 0, 40], [1300, 0, 0, 0, 0, 30], [900, 0, 0, 0, 0, 900], [600, 0, 0, 0, 0, 800]]
        self.assertIn("kein Volumen", volumen_nach_post(dead, 1000))
        self.assertIn("zu früh", volumen_nach_post([[1900, 0, 0, 0, 0, 5000]], 1800))


class Profil(unittest.TestCase):
    def test_profil(self):
        from narrativ.profile import bewerte, handle_von, links_von
        self.assertTrue(bewerte(True, True, True).startswith("GUT"))
        self.assertTrue(bewerte(False, True, True).startswith("UNSICHER"))
        self.assertEqual(handle_von("https://x.com/Foo/status/1"), "foo")
        self.assertEqual(links_von({"links": [{"type": "twitter", "url": "https://x.com/a"}, {"label": "Website", "url": "https://a.fun"}]})["twitter"], "https://x.com/a")


class Beobachter(unittest.TestCase):
    def test_schwellen_nur_einmal(self):
        from narrativ.beobachter import schwellen
        c = {"mc_unter": 25000, "mc_ueber": 50000}
        g = set()
        self.assertEqual(schwellen(30000, c, g), [])
        r = schwellen(20000, c, g)
        self.assertEqual(r[0][0], "unter")
        g.add("unter")
        self.assertEqual(schwellen(20000, c, g), [])
        self.assertEqual(schwellen(60000, c, g)[0][0], "ueber")


class DipTest(unittest.TestCase):
    def test_dip_registry(self):
        from narrativ.dipwatch import DipWatch, MAX_COINS
        d = DipWatch()
        d.add("a", "A", "", 1)            # ohne X-Konto nicht beobachtbar
        self.assertEqual(len(d.coins), 0)
        for i in range(MAX_COINS + 3):
            d.add(f"c{i}", "C", "x", 10000)
        self.assertEqual(len(d.coins), MAX_COINS)


class RaceTest(unittest.TestCase):
    def test_race(self):
        from narrativ.race import Rennen
        r = Rennen()
        res = [r.sehe("George The Hare", 100 + i * 10) for i in range(6)]
        self.assertEqual(res[:4], [None] * 4)
        self.assertEqual(res[4], "georgethehare")
        self.assertIsNone(res[5])                        # nur einmal
        r2 = Rennen()
        self.assertTrue(all(r2.sehe("Paul", t * 200) is None for t in range(1, 5)))   # zu weit auseinander


class SprungTest(unittest.TestCase):
    def test_sprung(self):
        import time as _t
        from narrativ.sprung import ist_sprung
        now = _t.time()
        iso = lambda m: _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(now - m * 60))
        a = {"fdv_usd": "60000", "pool_created_at": iso(5), "volume_usd": {"h1": "30000"}}
        self.assertTrue(ist_sprung(a, now, 50000, 15))
        self.assertFalse(ist_sprung({**a, "pool_created_at": iso(30)}, now, 50000, 15))   # zu alt
        self.assertFalse(ist_sprung({**a, "volume_usd": {"h1": "100"}}, now, 50000, 15))   # nur Startwert
        self.assertFalse(ist_sprung({**a, "fdv_usd": "20000"}, now, 50000, 15))           # MC zu klein


class HolderTest(unittest.TestCase):
    def test_holder_signal(self):
        from narrativ.sprung import holder_signal
        self.assertTrue(holder_signal(1150, 15))     # George
        self.assertFalse(holder_signal(200, 5))      # zu wenige
        self.assertFalse(holder_signal(500, 60))     # zu langsam


class HolderCheckTest(unittest.TestCase):
    def test_analyse(self):
        from narrativ.holdercheck import analyse
        supply = 1000.0
        sauber = [200, 40, 30, 25, 20, 15, 12, 10, 9, 8, 7, 6, 5, 4, 3, 2, 2, 1, 1, 1]
        self.assertEqual(analyse(sauber, supply)[0], [])
        gebuendelt = [200, 30] + [20] * 12 + [3] * 6
        self.assertTrue(any("gleiche" in r for r in analyse(gebuendelt, supply)[0]))
        konzentriert = [200, 90, 80, 70, 60, 50, 40, 30, 20, 10, 5, 4, 3, 2, 1, 1, 1, 1, 1, 1]
        self.assertTrue(analyse(konzentriert, supply)[0])
        self.assertEqual(analyse([1, 1], supply)[1], "Holder nicht prüfbar")


class ClusterTest(unittest.TestCase):
    def test_cluster_text(self):
        from narrativ.holdercheck import cluster_text
        t = [{"block_timestamp": "2026-12-18T10:18:54Z", "kind": "sell", "tx_from_address": f"w{i}"} for i in range(6)]
        self.assertIn("6 verschiedene Wallets", cluster_text(t))
        self.assertEqual(cluster_text(t[:3]), "")


class WelleTest(unittest.TestCase):
    def test_welle(self):
        from narrativ.welle import ist_welle
        self.assertTrue(ist_welle(441985, 281000))     # CatFi
        self.assertFalse(ist_welle(20000, 281000))     # zu wenig Volumen
        self.assertFalse(ist_welle(500000, 5000))      # zu kleine MC

    def test_revival(self):
        from narrativ.welle import ist_revival
        # ts, o, h, l, c, v: Anstieg auf 10, Fall auf 3, danach neuer Anstieg
        k = [[i, 1, h, l, 1, 1] for i, (h, l) in enumerate([(2, 1), (10, 5), (6, 4), (4, 3), (4, 3), (5, 3), (6, 4), (9, 5)])]
        self.assertTrue(ist_revival(k))
        self.assertFalse(ist_revival([[i, 1, 2 + i, 1 + i, 1, 1] for i in range(10)]))  # nur Anstieg


class MomentumTest(unittest.TestCase):
    def test_momentum(self):
        from narrativ.momentum import bewerte
        ok = {"dexId": "pumpfun", "txns": {"m5": {"buys": 120, "sells": 30}}, "volume": {"m5": 15000}, "marketCap": 9000}
        self.assertIsNotNone(bewerte(ok))
        self.assertIsNone(bewerte({**ok, "dexId": "pumpswap"}))
        self.assertIsNone(bewerte({**ok, "txns": {"m5": {"buys": 120, "sells": 80}}}))   # zu viele Verkäufe
        self.assertIsNone(bewerte({**ok, "txns": {"m5": {"buys": 20, "sells": 2}}}))     # zu wenige Käufe
        self.assertIsNone(bewerte({**ok, "marketCap": 2000}))
        # langsamer Start: wenig Käufe, aber MC >= 15K und 30+ Käufe
        self.assertIsNotNone(bewerte({**ok, "txns": {"m5": {"buys": 35, "sells": 8}}, "volume": {"m5": 4000}, "marketCap": 16000}))
        self.assertIsNotNone(bewerte({**ok, "txns": {"m5": {"buys": 35, "sells": 8}}, "volume": {"m5": 4000}, "marketCap": 9000}))   # neue Schwelle: 30 Käufe, 3K $
        self.assertIsNone(bewerte({**ok, "txns": {"m5": {"buys": 25, "sells": 5}}, "volume": {"m5": 4000}, "marketCap": 9000}))


class LivePaarTest(unittest.TestCase):
    def test_live_paar(self):
        from narrativ.momentum import live_paar, bewerte
        trades = [(i, True, 1.0, 50.0) for i in range(40)] + [(41, False, 1.0, 50.0)]
        p = live_paar(trades, 150.0)
        self.assertEqual(p["txns"]["m5"], {"buys": 40, "sells": 1})
        self.assertAlmostEqual(p["marketCap"], 7500.0)
        self.assertIsNotNone(bewerte(p))
        self.assertIsNone(bewerte(live_paar([], 150.0)))


class FundingTest(unittest.TestCase):
    def test_fund_analyse(self):
        from narrativ.holdercheck import fund_analyse
        an = {c: 0.02 for c in "abcdefgh"}
        rot, _ = fund_analyse({"a": "X", "b": "X", "c": "X", "d": "Y", "e": "Z"}, an)
        self.assertTrue(rot)                      # 3 mit gleicher Quelle
        rot, _ = fund_analyse({"a": "X", "b": "X", "c": "W", "d": "Y"}, an)
        self.assertFalse(rot)                     # 2 mit zusammen 4 % = kein Cluster
        rot, _ = fund_analyse({"a": "X", "b": "X"}, {"a": 0.05, "b": 0.05})
        self.assertTrue(rot)                      # 2 mit zusammen 10 %
        self.assertEqual(fund_analyse({}, {})[0], [])


class PlattformenTest(unittest.TestCase):
    def test_pool_zu_kandidat(self):
        import calendar, time
        from narrativ.plattformen import pool_zu_kandidat
        now = time.time()
        iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
        def pool(dex, alter_min):
            return {"relationships": {"dex": {"data": {"id": dex}}, "base_token": {"data": {"id": "solana_CA123"}}},
                    "attributes": {"pool_created_at": iso(now - alter_min * 60), "name": "AUTON / SOL"}}
        ca, k = pool_zu_kandidat(pool("raydium-launchlab", 5), now)
        self.assertEqual((ca, k.name, k.dex), ("CA123", "AUTON", "raydium-launchlab"))
        self.assertIsNone(pool_zu_kandidat(pool("pump-fun", 1), now))        # eigene Melder
        self.assertIsNone(pool_zu_kandidat(pool("raydium-launchlab", 90), now))   # zu alt
        self.assertIsNone(pool_zu_kandidat({}, now))
        def pool2(dex, ca):
            q = pool(dex, 5)
            q["relationships"]["base_token"]["data"]["id"] = "solana_" + ca
            return q
        self.assertIsNotNone(pool_zu_kandidat(pool2("pumpswap", "Abc123pump"), now))  # migrierter pump.fun-Coin: Läufer nach Migration
        self.assertIsNotNone(pool_zu_kandidat(pool2("pumpswap", "6tnF34oy1V414TLG5ESR7k1JpfVVgtUe2BgCVFh2rKgR"), now))   # OBLIT: anderswo gestartet


class FuehrerTest(unittest.TestCase):
    def test_fuehrer(self):
        from narrativ.race import fuehrer_problem
        mk = lambda mc, liq, x=True: {"marketCap": mc, "liquidity": {"usd": liq}, "info": {"socials": [{"type": "twitter"}] if x else []}}
        self.assertEqual(fuehrer_problem([(100, mk(50000, 9000)), (30, mk(10000, 3000))]), "")
        self.assertIn("X-Link", fuehrer_problem([(100, mk(50000, 9000, False))]))
        self.assertIn("klarer", fuehrer_problem([(100, mk(50000, 9000)), (80, mk(40000, 9000))]))
        self.assertIn("Liquidität", fuehrer_problem([(100, mk(50000, 2000))]))
        self.assertTrue(fuehrer_problem([]))


class EinstufungTest(unittest.TestCase):
    def test_einstufung(self):
        from narrativ.scanner import einstufung
        gut = "GUT: CA steht auf der Website\nX-Konto @a: 9,000 Follower\nCluster: grösste Gruppe mit gleicher Geldquelle: 1 von 12"
        self.assertEqual(einstufung(gut)[0], "HOCH")
        schlecht = "Cluster: ACHTUNG Funding-Cluster: 4 Top-Holder\nKOPIE-WELLE: 8 gleichnamige"
        self.assertEqual(einstufung(schlecht)[0], "NIEDRIG")
        mittel = "X-Post von @a (500 Follower): 90 Likes\nCluster: nicht geprüft (kein Helius-Schlüssel)"
        self.assertEqual(einstufung(mittel)[0], "MITTEL")   # +1 Follower, +1 Likes, -1 Funding nicht prüfbar
        self.assertIn(einstufung("")[0], ("NIEDRIG", "MITTEL"))


class PotenzialTest(unittest.TestCase):
    def test_potenzial(self):
        from narrativ.scanner import potenzial
        gut = {"txns": {"m5": {"buys": 240, "sells": 120}}, "volume": {"m5": 40000}, "marketCap": 200000,
               "liquidity": {"usd": 50000}, "priceChange": {"m5": 5}}
        self.assertEqual(potenzial(gut)[0], "HOCH")
        tot = {"txns": {"m5": {"buys": 2, "sells": 1}}, "volume": {"m5": 300}, "marketCap": 90000,
               "liquidity": {"usd": 900}, "priceChange": {"m5": 0}}
        self.assertEqual(potenzial(tot)[0], "NIEDRIG")
        self.assertEqual(potenzial(None)[0], "NIEDRIG")


class SelbstTest(unittest.TestCase):
    def test_klasse_art(self):
        from narrativ.selbst import klasse, art
        self.assertEqual(klasse(0.5), "Treffer")
        self.assertEqual(klasse(-0.5), "Fehlalarm")
        self.assertEqual(klasse(0.0), "neutral")
        self.assertEqual(art("[KURVE 5 %] Momentum: X"), "Momentum")
        self.assertEqual(art("[REVIVAL] Welle: X"), "Welle")

    def test_params_grenzen(self):
        from narrativ.params import lade, GRENZEN
        p = lade()
        for k, v in GRENZEN.items():
            self.assertTrue(v[1] <= p[k] <= v[2])


class BnbTest(unittest.TestCase):
    def test_kurve_signal(self):
        from narrativ.bnb import kurve_signal
        ok = {"transactions": {"m15": {"buyers": 30, "sellers": 5}}, "fdv_usd": "20000"}
        self.assertIsNotNone(kurve_signal(ok))
        self.assertIsNone(kurve_signal({**ok, "fdv_usd": "5000"}))
        self.assertIsNone(kurve_signal({**ok, "transactions": {"m15": {"buyers": 30, "sellers": 20}}}))
        self.assertIsNone(kurve_signal({**ok, "transactions": {"m15": {"buyers": 10, "sellers": 1}}}))


class KurveTest(unittest.TestCase):
    def test_kurve(self):
        from narrativ.kurve import kurve_von_paaren
        on, mc, pct = kurve_von_paaren([{"dexId": "pumpfun", "marketCap": 10000, "priceUsd": "0.00001", "priceNative": "0.0000001"}])
        self.assertTrue(on)
        self.assertGreater(pct, 0)
        self.assertFalse(kurve_von_paaren([{"dexId": "pumpswap", "marketCap": 50000}])[0])


def test_devwatch_treffer_und_hoch():
    from narrativ import devwatch
    from narrativ.scanner import einstufung
    devs = [{"wallet": "2w3zDW2e1KjYtM2pHTkgh78L8DjMrC6fuB9uhwKNigTs", "name": "PSC"}, {"wallet": "is6M…r8KV", "name": "Quelle"}]
    assert devwatch.treffer("2w3zDW2e1KjYtM2pHTkgh78L8DjMrC6fuB9uhwKNigTs", devs)["name"] == "PSC"
    assert devwatch.treffer("is6MabcdefgXYZr8KV", devs)["name"] == "Quelle"
    assert devwatch.treffer("is6MabcdefgXYZr8KX", devs) is None
    assert devwatch.treffer("", devs) is None
    t, x = devwatch.meldung({"mint": "CA1pump", "name": "Neu", "symbol": "N", "traderPublicKey": "w"}, devs[0])
    assert "CA1pump" in x and "WATCHLIST" in t
    assert einstufung(x)[0] == "HOCH"
    assert devwatch.lade()  # echte Liste ladbar


def test_nacht_pause(monkeypatch):
    from datetime import datetime
    from narrativ.xcheck import nacht_pause, can_spend
    for k in ("NACHT_VON", "NACHT_BIS"):
        monkeypatch.delenv(k, raising=False)
    assert nacht_pause(datetime(2026, 12, 21, 23, 30)) and nacht_pause(datetime(2026, 12, 22, 3)) and nacht_pause(datetime(2026, 12, 22, 7, 59))
    assert not nacht_pause(datetime(2026, 12, 22, 8)) and not nacht_pause(datetime(2026, 12, 21, 22, 59))
    monkeypatch.setenv("NACHT_VON", "aus")
    assert not nacht_pause(datetime(2026, 12, 22, 3))
    monkeypatch.delenv("NACHT_VON")
    monkeypatch.setenv("NACHT_VON", "0"); monkeypatch.setenv("NACHT_BIS", "24")
    assert not can_spend(0.01)   # Nachtpause sperrt bezahlte X-Abfragen

def test_aufsteiger_zol_und_neuer_coin():
    from narrativ.aufsteiger import ist_aufsteiger
    now = 1797891000
    zol = {"pool_created_at": "2026-11-20T03:51:19Z", "fdv_usd": "191000", "reserve_in_usd": "34000",
           "volume_usd": {"h1": "400000", "h24": "842000"}, "price_change_percentage": {"h1": "149", "h6": "511", "h24": "2162"},
           "transactions": {"h1": {"buys": 3000, "sells": 1500, "buyers": 900}}}
    ok, gr = ist_aufsteiger(zol, now)
    assert ok and len(gr) == 2
    neu = dict(zol, pool_created_at="2026-12-21T20:00:00Z")
    assert not ist_aufsteiger(neu, now)[0]
    flach = dict(zol, price_change_percentage={"h1": "5", "h6": "10", "h24": "20"})
    assert not ist_aufsteiger(flach, now)[0]
    dump = dict(zol, transactions={"h1": {"buys": 500, "sells": 2500, "buyers": 400}})
    assert not ist_aufsteiger(dump, now)[0]


def test_breit_analyse():
    from narrativ.holdercheck import breit_analyse
    stern = {f"h{i}": "HUB" for i in range(12)} | {f"x{i}": f"Q{i}" for i in range(8)}
    rot, _ = breit_analyse(stern)
    assert rot and "12 von 20" in rot[0]
    assert breit_analyse({f"h{i}": "HUB" for i in range(8)} | {f"x{i}": f"Q{i}" for i in range(12)})[0] == []   # Bundler dabei, aber nicht nur
    sauber = {f"h{i}": f"Q{i}" for i in range(20)} | {"a": "Q1"}
    assert breit_analyse(sauber)[0] == []
    assert breit_analyse({"a": "Q"})[0] == []   # zu wenige aufgelöst: nicht rot, aber Info


def test_breit_analyse_verbundene_zentren():
    from narrativ.holdercheck import breit_analyse
    # 3 Zentren (je 3 Holder), alle vom selben Eltern-Wallet finanziert; ein Rest mit einzelnen Quellen
    f = {f"a{i}": "Z1" for i in range(4)} | {f"b{i}": "Z2" for i in range(4)} | {f"c{i}": "Z3" for i in range(4)} | {f"x{i}": f"Q{i}" for i in range(8)}
    assert breit_analyse(f)[0] == []                                   # einzeln zu klein
    rot, _ = breit_analyse(f, {"Z1": "ROOT", "Z2": "ROOT", "Z3": "ROOT"})
    assert rot and "12 von 20" in rot[0]


def test_breit_cluster_mit_ratenlimit_und_hub():
    import asyncio, json, httpx
    from narrativ import holdercheck as hc
    hc._RPC_NAECHSTER = 0.0
    hc._BREIT_CACHE.clear()
    hc._RPC_ABSTAND = 0.0  # Test ohne Wartezeit
    owners = [f"W{i:03d}" for i in range(30)]
    n = {"c": 0}

    def handler(req):
        n["c"] += 1
        b = json.loads(req.content)
        m, p = b["method"], b["params"]
        if n["c"] % 7 == 0:
            return httpx.Response(429, json={})
        if m == "getTokenAccounts":
            return httpx.Response(200, json={"result": {"token_accounts": [{"owner": "POOL", "amount": "99999"}] + [{"owner": o, "amount": str(500 - i)} for i, o in enumerate(owners)]}})
        if m == "getSignaturesForAddress":
            return httpx.Response(200, json={"result": [{"signature": "sig_" + p[0]}]})
        o = p[0][4:]
        return httpx.Response(200, json={"result": {"transaction": {"message": {"instructions": [
            {"program": "system", "parsed": {"type": "transfer", "info": {"source": "HUB" if o in owners else "ROOT", "destination": o}}}]}}}})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as h:
            return await hc.breit_cluster(h, "CAX", "http://x")
    rot, info = asyncio.run(run())
    assert rot and "31 von 31" in rot[0]   # inkl. grösstem Eintrag (hier ebenfalls vom Hub-Stamm finanziert)


def test_breit_anteil_und_inner_fallback():
    from narrativ.holdercheck import breit_analyse
    f = {"big": "HUB", "a": "HUB", "b": "HUB"} | {f"x{i}": f"Q{i}" for i in range(12)}
    assert breit_analyse(f)[0] == []
    rot, info = breit_analyse(f, None, {"big": 0.25, "a": 0.03, "b": 0.03})
    assert rot and "31%" in info   # Hub finanziert auch die grösste Wallet: Anteil zählt


def test_dringlichkeit():
    from narrativ.scanner import dringlichkeit
    assert dringlichkeit("HOCH", "NIEDRIG", "x") == (True, True)
    assert dringlichkeit("MITTEL", "HOCH", "X-Post: 20 Likes") == (True, True)
    assert dringlichkeit("MITTEL", "MITTEL", "Ursprungspost ...") == (True, False)
    assert dringlichkeit("MITTEL", "HOCH", "kein Link") == (False, False)
    assert dringlichkeit("NIEDRIG", "HOCH", "Likes") == (False, False)


def test_breit_tor(monkeypatch):
    import asyncio
    from narrativ import holdercheck as hc
    monkeypatch.delenv("HELIUS_API_KEY", raising=False)
    monkeypatch.delenv("STRENG", raising=False)
    assert asyncio.run(hc.breit_tor(None, "CA"))[0] is False          # kein Schlüssel: nicht melden
    monkeypatch.setenv("STRENG", "aus")
    assert asyncio.run(hc.breit_tor(None, "CA"))[0] is True
    monkeypatch.delenv("STRENG")
    monkeypatch.setenv("HELIUS_API_KEY", "x")

    async def sauber(http, ca, url):
        return [], "breiter Funding-Check: grösste Quelle ABCDEF… finanziert 2 von 30 geprüften Holdern"

    async def unklar(http, ca, url):
        return [], "breiter Funding-Check nicht prüfbar (zu wenige Geldquellen aufgelöst)"

    async def rot(http, ca, url):
        return ["Bundler: eine Wallet finanziert 30 von 30"], "x"
    for fn, erwartet in ((sauber, True), (unklar, False), (rot, False)):
        monkeypatch.setattr(hc, "breit_cluster", fn)
        assert asyncio.run(hc.breit_tor(None, "CA"))[0] is erwartet


def test_breit_organisch():
    from narrativ.holdercheck import breit_analyse
    # Munara-Fall: nur 8 frische Quellen aufgelöst, aber 28 alte Wallets = organisch, kein Bundle
    f = {f"x{i}": f"Q{i}" for i in range(8)}
    rot, info = breit_analyse(f, None, None, 28)
    assert rot == [] and "nicht prüfbar" not in info and "28 alte" in info
    # Hub finanziert 9 von 12 frischen, dazu 5 alte: 9/17 = 53 % -> rot
    f2 = {f"h{i}": "HUB" for i in range(9)} | {f"x{i}": f"Q{i}" for i in range(3)}
    assert breit_analyse(f2, None, None, 5)[0]
    assert "nicht prüfbar" in breit_analyse({}, None, None, 0)[1]


def test_breit_nur_alte_wallets():
    from narrativ.holdercheck import breit_analyse
    rot, info = breit_analyse({}, None, None, 30)
    assert rot == [] and "grösste Quelle" in info and "nicht prüfbar" not in info


def test_kohorte_lion_score_munara():
    from narrativ.holdercheck import kohorte
    tag = 86400.0
    lion = [0.1 + 0.001 * i for i in range(1)] + [0.5 + 0.01 * i for i in range(14)] + [32.0 + 0.025 * i for i in range(25)]
    score = [6.1 + 0.09 * i for i in range(15)] + [52.2 + 0.1 * i for i in range(25)]
    munara = [0.0, 6.8, 73.5, 584, 0.3, 1.0, 77.9, 19.2, 74.3, 54.1, 35.3, 11.8, 9.0, 94.9, 11.5, 2.9, 37.4, 54.0, 5.1, 10.8,
              23.0, 33.9, 79.1, 30.3, 16.0, 25.8, 4.8, 36.0, 34.3, 138.4, 2.4, 2.9, 208.9, 23.4, 31.4, 50.2, 25.9, 7.9, 56.1, 6.9]
    ok = lambda ages: kohorte([1_000_000_000 - a * tag for a in ages])
    assert ok(lion)[0] >= 20 and ok(score)[0] >= 12
    n, m = ok(munara)
    assert n <= 5 and m == 40


def _halter(n, zeit, quelle, menge=1.0):
    from datetime import datetime, timezone
    return [{"address": f"w{i}", "amount": menge, "addressInfo": {
        "fundingAddress": quelle(i), "fundingBlockTime": datetime.fromtimestamp(zeit(i), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}} for i in range(n)]


def test_wallet_analyse():
    from narrativ.holdercheck import wallet_analyse
    t0, tag = 1_790_000_000, 86400
    alt = lambda i: t0 - i * 5 * tag
    eigene = lambda i: f"Q{i}"
    pool = {"address": "P", "amount": 900.0, "tags": [{"id": "Pool"}], "addressInfo": {"fundingAddress": "Q0", "fundingBlockTime": "2026-12-25T10:00:00Z"}}
    rot, info = wallet_analyse([pool] + _halter(90, alt, eigene), 1000)
    assert rot == [] and "Top 90" in info                                               # Pool zählt nicht mit
    rot, _ = wallet_analyse(_halter(90, lambda i: t0 - i * 60 if i < 30 else alt(i), eigene), 1000)
    assert len(rot) == 1 and "Bot-Farm: 3" in rot[0]                                     # 30+ von 90 gleichzeitig finanziert
    assert wallet_analyse(_halter(90, lambda i: t0 - i * 60 if i < 12 else alt(i), eigene), 1000)[0] == []
    rot, _ = wallet_analyse(_halter(90, alt, lambda i: f"Q{i // 3}" if i < 42 else f"X{i}"), 100_000)
    assert len(rot) == 1 and "42 von 90" in rot[0]                                       # viele kleine Gruppen
    gruppe = _halter(90, alt, lambda i: "HUB" if i < 6 else f"X{i}", 50.0)
    assert "30%" in wallet_analyse(gruppe, 1000)[0][0]                                   # wenige Wallets, aber grosser Anteil
    assert wallet_analyse(gruppe, None)[0] == []                                         # ohne Supply kein Anteil
    rot, info = wallet_analyse(_halter(10, lambda i: t0, eigene), 1000)
    assert rot == [] and "nicht prüfbar" in info


def test_wallet_check_stoppt_vor_helius(monkeypatch):
    import asyncio
    import httpx
    from narrativ import holdercheck as hc
    monkeypatch.setenv("HELIUS_API_KEY", "x")
    monkeypatch.delenv("STRENG", raising=False)
    farm = _halter(90, lambda i: 1_790_000_000 - i, lambda i: f"Q{i}")

    async def nie(*a):
        raise AssertionError("teurer Helius-Check trotz rotem Wallet-Check")

    def server(jupiter):
        def h(req):
            if "jup.ag" in str(req.url):
                return jupiter
            if b"getTokenSupply" in req.content:
                return httpx.Response(200, json={"result": {"value": {"uiAmount": 1000.0}}})
            return httpx.Response(200, json={"result": {"value": [{"uiAmount": 300.0}] + [{"uiAmount": 10.0 - i} for i in range(9)]}})
        return httpx.AsyncClient(transport=httpx.MockTransport(h))

    async def lauf(fn, jupiter):
        hc._WALLET_CACHE.clear()
        async with server(jupiter) as c:
            return await fn(c, "CAW")
    monkeypatch.setattr(hc, "funding_cluster", nie)
    monkeypatch.setattr(hc, "breit_cluster", nie)
    ok = httpx.Response(200, json={"holders": farm})
    assert "Bot-Farm" in asyncio.run(lauf(hc.pruefe, ok))[0][0]
    frei, grund = asyncio.run(lauf(hc.breit_tor, ok))
    assert not frei and "Bot-Farm" in grund

    async def sauber(*a):
        return [], "breiter Funding-Check: grösste Quelle ABCDEF… finanziert 1 von 30 geprüften Holdern"
    monkeypatch.setattr(hc, "funding_cluster", sauber)
    monkeypatch.setattr(hc, "breit_cluster", sauber)
    kaputt = httpx.Response(503)                                                         # Jupiter weg: bisherige Checks entscheiden
    rot, info = asyncio.run(lauf(hc.pruefe, kaputt))
    assert rot == [] and "Wallet-Check nicht prüfbar" in info
    assert asyncio.run(lauf(hc.breit_tor, kaputt))[0] is True


def test_sperrliste():
    from narrativ.scanner import gesperrt
    assert gesperrt("[pumpswap] Neu: SCORE", "x")
    assert gesperrt("[meteora-damm-v2] Neu: LION", "")
    assert gesperrt("[pumpswap] Neu: Foo", "9pkfSJSojbW5pjTciXpu6Ab3WZBFMPge3UhG5PWhBGgj")
    assert not gesperrt("[pumpswap] Neu: Munara", "6TgoFJeHY1ATAh1ZJPa5AGYBnJqJj22Vecra9g6hpump")


def test_enthaelt_ca():
    from narrativ.belegt import enthaelt_ca
    assert enthaelt_ca("CA: 6TgoFJeHY1ATAh1ZJPa5AGYBnJqJj22Vecra9g6hpump", "6TgoFJeHY1ATAh1ZJPa5AGYBnJqJj22Vecra9g6hpump")
    assert not enthaelt_ca("", "abc") and not enthaelt_ca("nur Text", "abc")


def test_x_vertrauen_regeln():
    from narrativ.vertrauen import konto_ok, x_links_aus
    assert konto_ok({"followers": 145, "following": 5, "tweets": 10, "alter_tage": 0, "verifiziert": True, "beschreibung": ""})[0]       # Munara
    assert konto_ok({"followers": 242, "following": 7, "tweets": 27, "alter_tage": 68, "verifiziert": True, "beschreibung": ""})[0]    # Qavvi
    assert not konto_ok({"followers": 40, "following": 20, "tweets": 100, "alter_tage": 90, "verifiziert": False, "beschreibung": ""})[0]
    assert not konto_ok({"followers": 500, "following": 4000, "tweets": 100, "alter_tage": 90, "verifiziert": False, "beschreibung": ""})[0]
    assert not konto_ok({"fehlt": True})[0] and not konto_ok(None)[0]
    assert x_links_aus("X: https://x.com/Wrizzy_/status/2135 und https://x.com/MunaraAgent") == ["https://x.com/Wrizzy_/status/2135", "https://x.com/MunaraAgent"]


def _x_quellen(fx=404, vx=None, einbettung=200):
    """Antworten der drei kostenlosen X-Quellen nachstellen."""
    import httpx

    def antwort(req):
        if "fxtwitter" in str(req.url):
            return httpx.Response(fx, json={})
        if "vxtwitter" in str(req.url):
            return httpx.Response(200, json=vx) if vx else httpx.Response(500)
        if "publish.x.com" in str(req.url):
            return httpx.Response(einbettung)
        return httpx.Response(404)
    return httpx.MockTransport(antwort)


def test_x_konto_zweite_quelle(monkeypatch):
    """fxtwitter meldete am 25.12. @use_tapp als gelöscht, obwohl es das Konto gab."""
    import asyncio
    import time

    import httpx

    from narrativ import vertrauen as v

    async def kurz(_):
        return None
    monkeypatch.setattr(v.asyncio, "sleep", kurz)

    async def urteil(**kw):
        async with httpx.AsyncClient(transport=_x_quellen(**kw)) as c:
            return (await v.x_urteil(c, ["https://x.com/use_tapp"]))[0]
    konto = {"followers_count": 1793, "following_count": 3, "tweet_count": 126, "created_at": "Fri Dec 25 12:19:11 +0000 2026", "fetched_on": time.time()}
    assert asyncio.run(urteil(vx=konto)) == "ok"
    assert asyncio.run(urteil(vx={**konto, "followers_count": 7, "tweet_count": 4})) == "klein"
    assert asyncio.run(urteil(vx={**konto, "followers_count": 7, "fetched_on": time.time() - 86400})) == "unlesbar"   # Zahl von gestern sagt nichts
    assert asyncio.run(urteil(vx={**konto, "followers_count": 7, "following_count": 4000})) == "nein"                 # Follow-Farm
    assert asyncio.run(urteil()) == "unlesbar"
    assert asyncio.run(urteil(einbettung=404)) == "nein"
    assert asyncio.run(urteil(einbettung=429)) == "nein"                                                             # nichts lesbar: wie bisher streng


def test_starker_handel_ersetzt_nur_kleines_oder_unlesbares_x_konto():
    from narrativ.vertrauen import markt_ersetzt_x
    assert markt_ersetzt_x("klein", 60_700, 0.3) and markt_ersetzt_x("unlesbar", 60_700, 300)
    assert not markt_ersetzt_x("klein", 60_700, 48) and not markt_ersetzt_x("klein", 49_000, 0.3)
    assert not markt_ersetzt_x("nein", 5_000_000, 0.3) and not markt_ersetzt_x("klein", 0.0, float("inf"))


def test_halterzahl_fehlt_ist_nicht_null(monkeypatch):
    import asyncio

    import httpx

    from narrativ import welle as w

    async def kurz(_):
        return None
    monkeypatch.setattr(w.asyncio, "sleep", kurz)

    async def zahl(gt, antwort):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req: antwort)) as c:
            return await w.halterzahl(c, "CA", gt)
    jup = httpx.Response(200, json=[{"id": "ANDERE", "holderCount": 9}, {"id": "CA", "holderCount": 2100}])
    assert asyncio.run(zahl({"holders": {"count": 700}}, httpx.Response(500))) == 700
    assert asyncio.run(zahl({}, jup)) == 2100
    assert asyncio.run(zahl({}, httpx.Response(429))) is None


def test_tapp_wird_kurz_nach_der_migration_gemeldet(monkeypatch, tmp_path):
    """Nachgestellt nach dem Log vom 25.12. 17:50: 61K MC, 11 Min nach der Migration, Wallet-Checks sauber, X-Konto mit 7 Followern."""
    import asyncio
    import time

    import httpx

    from narrativ import holdercheck as hc, profile as p, scanner as s
    ca, gesendet = "2DJHA6raumg7j1t5GFxzyYLij3sGoEBBsvs1wSs3pump", []

    async def kurz(_):
        return None

    async def sauber(*a):
        return [], "breiter Funding-Check: grösste Quelle 7iXodh… finanziert 1 von 39 geprüften Holdern"

    async def frei(*a):
        return True, "sauber"

    async def leer(*a, **k):
        return ""

    async def lauf(mc, pool_min, website="https://usetapp.fun"):
        def antwort(req):
            u = str(req.url)
            if "token-profiles" in u:
                return httpx.Response(200, json=[{"chainId": "solana", "tokenAddress": ca,
                                                  "links": [{"label": "Website", "url": website}, {"type": "twitter", "url": "https://x.com/use_tapp"}]}])
            if "tokens/v1/solana" in u:
                return httpx.Response(200, json=[{"dexId": "pumpswap", "baseToken": {"symbol": "TAPP", "address": ca}, "marketCap": mc, "liquidity": {"usd": 20000},
                                                  "pairCreatedAt": (time.time() - pool_min * 60) * 1000, "priceChange": {"h1": 300}}])
            if "vxtwitter" in u:
                return httpx.Response(200, json={"followers_count": 7, "following_count": 0, "tweet_count": 4, "created_at": "Fri Dec 25 12:19:11 +0000 2026",
                                                 "fetched_on": time.time()})
            if "ntfy.sh" in u and req.method == "POST":
                gesendet.append(req.content.decode())
                return httpx.Response(200)
            return httpx.Response(404)
        gesendet.clear()
        s._GESENDET.clear()
        async with httpx.AsyncClient(transport=httpx.MockTransport(antwort)) as c:
            await p.runde(c, {"ca": {}, "x": {}})
        return list(gesendet)
    monkeypatch.setenv("NTFY_TOPIC", "test")
    monkeypatch.setattr(asyncio, "sleep", kurz)
    monkeypatch.setattr(p, "STATE", str(tmp_path / "st.json"))
    monkeypatch.setattr(p, "holder_pruefen", sauber)
    monkeypatch.setattr(p, "cluster_pruefen", leer)
    monkeypatch.setattr(hc, "breit_tor", frei)
    monkeypatch.setattr(hc, "cluster_zeile", leer)
    monkeypatch.setattr(s, "_logge", leer)
    monkeypatch.setattr(s, "zeitspur", lambda *a, **k: None)
    m = asyncio.run(lauf(60_700, 11))
    assert len(m) == 1 and ca in m[0] and "WARNUNG: X-Konto zu klein" in m[0] and "7 Follower" in m[0]
    assert asyncio.run(lauf(30_000, 11)) == []                       # zu klein
    assert asyncio.run(lauf(60_700, 90)) == []                       # Migration zu lange her
    assert asyncio.run(lauf(60_700, 11, "https://t.me/tapp")) == []  # keine echte Website
