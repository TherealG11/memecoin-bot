import struct
from datetime import datetime, timezone

from narrativ import papiertest as p

JETZT = datetime(2026, 12, 26, 15, 0, tzinfo=timezone.utc)


def _pool(**kw):
    b = {"id": "CA", "website": "https://a.b", "twitter": "https://x.com/ab", "mcap": 9000, "holderCount": 120, "audit": {"devMints": 1},
         "stats5m": {"numNetBuyers": 40, "buyVolume": 900, "sellVolume": 700}}
    return {"createdAt": "2026-12-26T14:50:00Z", "baseAsset": {**b, **kw}}


def test_vorfilter():
    assert p.passt(_pool(), JETZT)
    assert not p.passt(_pool(website=None), JETZT)
    assert not p.passt(_pool(twitter="https://x.com/i/communities/1"), JETZT)
    assert not p.passt(_pool(mcap=6000), JETZT)
    assert not p.passt(_pool(audit={"devMints": 772}), JETZT)
    assert not p.passt(_pool(graduatedAt="2026-12-26T14:55:00Z"), JETZT)
    assert not p.passt({**_pool(), "createdAt": "2026-12-26T14:59:30Z"}, JETZT)


def test_takt_bundler():
    bund = (0.014, "Comp-Comp-Toke-ATok-6EF8-1111-1111", 5110)
    normal = (0.02, "FLAS-FLAS-1111", 21407)
    assert p.takt_analyse([bund] * 13 + [normal] * 51)[0]           # SolBall
    assert not p.takt_analyse([normal] * 60)[0]
    assert not p.takt_analyse([(0.02, bund[1], 505000)] * 5)[0]     # gleiche Bauart, aber mit Prioritätsgebühr


def test_ausschluss():
    gut = {"wallet_rot": [], "takt": False, "dev": "gesperrt", "start": 0.35}
    assert p.ausschluss(gut) == []
    assert p.ausschluss({**gut, "dev": "verkauft"}) == ["Dev verkauft"]
    assert p.ausschluss({**gut, "start": 0.5}) and p.ausschluss({**gut, "start": None}) and p.ausschluss({**gut, "takt": None})


def test_ergebnis_migration_erst_nach_verzug():
    pfad = [(0, 200.0), (60, 390.0), (70, 420.0), (76, 500.0), (90, 100.0)]
    gewinn, grund = p.ergebnis(pfad, mig=60)
    assert grund == "Migration" and abs(gewinn - (2.5 - 1.06)) < 1e-9


def test_ergebnis_stop_zum_kurs_nach_verzug():
    pfad = [(0, 200.0), (20, 129.0), (25, 90.0), (31, 60.0), (40, 300.0)]
    gewinn, grund = p.ergebnis(pfad, mig=None)
    assert grund == "Stop" and abs(gewinn - (0.3 - 1.06)) < 1e-9


def test_ergebnis_absturz_kurz_nach_migration_ist_kein_stop_danach():
    pfad = [(0, 300.0), (30, 410.0), (46, 420.0), (50, 50.0)]
    assert p.ergebnis(pfad, mig=30)[1] == "Migration"


def test_ergebnis_haelfte_frueher():
    pfad = [(0, 100.0), (10, 155.0), (20, 160.0), (30, 60.0), (40, 60.0)]
    gewinn, grund = p.ergebnis(pfad, mig=None, halb_bei=1.5)
    assert grund == "Stop" and abs(gewinn - ((1.6 + 0.6) / 2 - 1.06)) < 1e-9


def test_kurve_lesen():
    daten = b"\0" * 8 + struct.pack("<5Q", 1_073_000_000_000_000, 30_000_000_000, 793_100_000_000_000, 0, 1_000_000_000_000_000) + b"\0"
    mc, voll = p.kurve_lesen(daten)
    assert 27.9 < mc < 28.0 and not voll
