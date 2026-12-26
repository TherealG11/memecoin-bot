"""Projekt-Radar (narrativ/projekte.py): Regeln und ein nachgestellter Lauf mit TAPP, ohne Netz."""
import asyncio
import json
import time

import httpx
import pytest

from narrativ import projekte as p

CA, DEV = "2DJHA6raumg7j1t5GFxzyYLij3sGoEBBsvs1wSs3pump", "TAPP3drfAyoCqPjaPYwwydkzmeHFQPuD7dKiwMRLHM8"


def coin(**kw):
    seit = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - kw.pop("alter_min", 2.5) * 60))
    return {"id": CA, "symbol": "TAPP", "name": "tapp", "launchpad": "pump.fun", "website": "https://usetapp.fun", "twitter": "https://x.com/use_tapp", "dev": DEV,
            "totalSupply": 1e9, "mcap": 10_600, "audit": {"devMints": 1}, "firstPool": {"createdAt": seit}} | kw


@pytest.mark.parametrize("website,twitter,name,ok", [
    ("https://usetapp.fun", "https://x.com/use_tapp", "tapp", True),
    ("https://naked-wallet.pages.dev", "https://x.com/nakedonzec", "NAKED", True),                          # Baukasten-Adresse
    ("https://blasted.cash/", "https://x.com/blastedcash/status/2136964964661256663", "BLASTED", True),      # Post des eigenen Kontos
    ("https://github.com/excalidraw/excalidraw", "https://x.com/excalidraw", "Excalidraw", False),           # fremdes Projekt
    ("https://news.ycombinator.com/item?id=1", "https://x.com/bowhellokitty/status/1", "SI", False),
    ("https://usetapp.fun", "https://x.com/elonmusk", "tapp", False),                                        # fremdes X-Konto
    ("https://usetapp.fun", "https://x.com/i/communities/123", "tapp", False), ("", "https://x.com/use_tapp", "tapp", False), (None, None, "tapp", False)])
def test_eigenes_projekt(website, twitter, name, ok):
    assert p.eigenes_projekt({"website": website, "twitter": twitter, "name": name, "symbol": name}) is ok


def test_scam_grenze():
    tapp = {"dev_coins": 1, "start": 0.535, "dev_kauf": 0.034, "dev_haelt": 0.0, "dev_gruppe": 0.011}
    assert p.scam_grund(tapp) == ""                                              # viele Startkäufe und ein Dev, der 3 % verkauft hat, sind erlaubt
    assert "Dev hatte 35%" in p.scam_grund(tapp | {"dev_kauf": 0.353})
    assert "Dev hatte 50%" in p.scam_grund(tapp | {"dev_haelt": 0.5})             # erst nach dem Start gekauft
    assert "bezahlte Wallets halten 21%" in p.scam_grund(tapp | {"dev_gruppe": 0.21})
    assert "ersten 2 Sekunden" in p.scam_grund(tapp | {"start": 0.95})
    assert "Serien-Dev" in p.scam_grund(tapp | {"dev_coins": 117})
    assert p.scam_grund({"dev_coins": None, "start": None, "dev_kauf": None, "dev_haelt": None, "dev_gruppe": 0.0}) == ""


def test_kopie_nur_wenn_ein_anderer_coin_groesser_ist():
    alt, neu = "2026-12-25T10:00:00Z", "2026-12-25T18:00:00Z"
    ich = coin(firstPool={"createdAt": "2026-12-25T16:33:13Z"})
    andere = {"id": "X", "website": "https://www.usetapp.fun/", "mcap": 1_700, "firstPool": {"createdAt": alt}}
    assert p.original_aus(ich, [ich, andere]) == ""                                          # toter erster Versuch desselben Projekts
    assert p.original_aus(ich, [andere | {"mcap": 700_000}]) == "X"                          # Trittbrettfahrer neben dem grossen Original
    assert p.original_aus(ich, [andere | {"graduatedAt": alt}]) == "X"                       # Projekt ist schon gelaufen
    assert p.original_aus(ich, [andere | {"graduatedAt": neu, "firstPool": {"createdAt": neu}}]) == ""
    assert p.original_aus(ich, [andere | {"mcap": 700_000, "website": "https://andere.fun"}]) == ""


def _tx(slot, **netto):
    return {"slot": slot, "meta": {"preTokenBalances": [], "postTokenBalances": [{"mint": CA, "owner": o, "uiTokenAmount": {"uiAmount": v * 1e9}} for o, v in netto.items()]}}


def test_start_analyse_zaehlt_kurve_nicht_mit():
    txs = [_tx(100, KURVE=0.9658, **{DEV: 0.0342}), _tx(100, KURVE=0.83, A=0.14), _tx(103, B=0.10), _tx(110, C=0.30)]
    start, dev = p.start_analyse(txs, CA, DEV)
    assert dev == pytest.approx(0.0342) and start == pytest.approx(0.0342 + 0.14 + 0.10)    # KURVE und spätere Käufe zählen nicht
    assert p.start_analyse([], CA, DEV) == (0.0, 0.0)


def test_dev_gruppe():
    h = [{"address": "a", "amount": 1e8, "addressInfo": {"fundingAddress": DEV}}, {"address": "b", "amount": 2e8, "addressInfo": {"fundingAddress": "andere"}},
         {"address": "pool", "amount": 5e8, "tags": ["pool"], "addressInfo": {"fundingAddress": DEV}}, {"address": DEV, "amount": 1e8, "addressInfo": {"fundingAddress": DEV}}]
    assert p.dev_gruppe(h, DEV, 1e9) == pytest.approx(0.1) and p.dev_gruppe(h, None, 1e9) == 0.0


def test_erklaerung():
    assert p.erklaerung('<meta content="the live price of solana with boxes ahead of it. tap one." name="description"/>').startswith("the live price")
    assert p.erklaerung("<title>x</title><script>var a</script><div>Pick a fighter,\n join a side</div>") == "x Pick a fighter, join a side"


def _netz(gesendet, seite=None, dev_haelt=0.0, bundler=False):
    halter = [{"address": f"w{i}", "amount": 6e6, "addressInfo": {"fundingAddress": "gleiche Quelle", "fundingBlockTime": f"2026-12-2{i % 5}T0{i % 9}:00:00Z"}} for i in range(60)] if bundler else []

    def antwort(req):
        u = str(req.url)
        if "usetapp.fun" in u:
            return seite or httpx.Response(200, text='<meta name="description" content="the live price of solana with boxes ahead of it. tap one." />')
        if "fxtwitter" in u:
            return httpx.Response(200, json={"user": {"followers": 7, "following": 0, "tweets": 4, "joined": "Fri Dec 25 12:19:11 +0000 2026"}})
        if "helius" in u:
            m = json.loads(req.content)["method"]
            if m == "getTransactionsForAddress":
                return httpx.Response(200, json={"result": {"data": [_tx(100, KURVE=0.9658, **{DEV: 0.0342}), _tx(100, A=0.5)]}})
            return httpx.Response(200, json={"result": {"value": [{"account": {"data": {"parsed": {"info": {"tokenAmount": {"uiAmount": dev_haelt * 1e9}}}}}}]}})
        if "v1/holders" in u:
            return httpx.Response(200, json={"holders": halter})
        if "ntfy.sh" in u and req.method == "POST":
            gesendet.append((req.headers["Title"], req.content.decode()))
        return httpx.Response(200, json=[])
    return httpx.MockTransport(antwort)


@pytest.fixture
def umgebung(monkeypatch):
    from narrativ import holdercheck, scanner

    async def leer(*a, **k):
        return ""
    monkeypatch.setenv("NTFY_TOPIC", "test")
    monkeypatch.setenv("HELIUS_API_KEY", "test")
    monkeypatch.setattr(scanner, "_logge", leer)
    monkeypatch.setattr(scanner, "zeitspur", lambda *a, **k: None)
    scanner._GESENDET.clear()
    holdercheck._WALLET_CACHE.clear()
    schlaf = asyncio.sleep
    monkeypatch.setattr(p.asyncio, "sleep", lambda s: schlaf(0))


def _pruefe(asset, **kw):
    gesendet = []

    async def lauf():
        async with httpx.AsyncClient(transport=_netz(gesendet, **kw)) as c:
            await p.Radar(c).pruefen(asset, asset["mcap"], p.alter_min(asset))
    asyncio.run(lauf())
    return gesendet


def test_tapp_wird_vor_der_migration_gemeldet(umgebung):
    (titel, text), = _pruefe(coin())
    assert "PROJEKT VOR MIGRATION: TAPP" in titel and CA in text and "the live price of solana" in text
    assert "7 Follower" in text and "Dev: hat 3.4% gekauft und schon verkauft" in text and "Startkauf in den ersten 2 Sekunden: 53%" in text


def test_bundler_ist_nur_ein_hinweis(umgebung):
    (_, text), = _pruefe(coin(), bundler=True)
    assert "HINWEIS" in text and "Bundler: 60 von 60" in text


def test_klarer_scam_wird_nicht_gemeldet(umgebung, capsys):
    assert _pruefe(coin(), dev_haelt=0.4) == [] and _pruefe(coin(audit={"devMints": 117})) == []
    assert _pruefe(coin(alter_min=9)) == [] and _pruefe(coin(), seite=httpx.Response(404)) == []
    aus = capsys.readouterr().out
    assert all(g in aus for g in ("Dev hatte 40%", "Serien-Dev", "zu spät", "Website nicht erreichbar")) and aus.count(CA) == 4    # jede Ablehnung mit Grund und CA


def test_marke_muss_halten(umgebung, monkeypatch):
    geprueft, mc, uhr = [], [13_000], [1000.0]
    monkeypatch.setattr(p.time, "time", lambda: uhr[0])

    async def merken(self, b, *_):
        geprueft.append(b["id"])
    monkeypatch.setattr(p.Radar, "pruefen", merken)

    async def lauf():
        def antwort(req):
            assert json.loads(req.content)["recent"]["minMcap"] == p.MIN_MC
            return httpx.Response(200, json={"recent": {"pools": [{"baseAsset": coin(mcap=mc[0])}]}, "graduated": {"pools": []}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(antwort)) as c:
            r = p.Radar(c)
            for wert in (13_000, 13_000, 12_000, 13_000, 13_000, 13_000, 13_000, 13_000):    # nach 5 s wieder unter der Marke: von vorn
                mc[0] = wert
                await r.runde()
                uhr[0] += 5
                geprueft and geprueft.append(wert)
            await asyncio.sleep(0)
    asyncio.run(lauf())
    assert geprueft.count(CA) == 1
