"""Öffentliche Trefferliste: jedes Urteil wird mit Preis und Market Cap gespeichert (ein Eintrag pro Coin und Tag)
und nach 24 h nachgeprüft. So sieht jeder, wie oft «Finger weg» wirklich tot war und wie oft «Keine Warnsignale» trotzdem gerugged hat.

Ergebnis nach 24 h:
  tot       Market Cap unter 10 % des Werts beim Urteil, oder kein Handelspaar mehr
  gefallen  unter 50 %
  gehalten  50 % bis 200 %
  gestiegen über 200 %
Speicher: JSON-Lines-Datei (COINCHECK_DATEN, sonst coincheck/daten/urteile.jsonl)."""
from __future__ import annotations

import json
import os
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATEI = os.environ.get("COINCHECK_DATEN", os.path.join(HERE, "daten", "urteile.jsonl"))
NACH = 24 * 3600
_LOCK = threading.Lock()


def _lade() -> list[dict]:
    if not os.path.exists(DATEI):
        return []
    with open(DATEI, encoding="utf-8") as f:
        return [json.loads(z) for z in f if z.strip()]


def _schreibe(eintraege: list[dict]):
    os.makedirs(os.path.dirname(DATEI), exist_ok=True)
    tmp = DATEI + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for e in eintraege:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, DATEI)


def speichere(r: dict) -> None:
    """Erstes Urteil pro Coin und Kalendertag (UTC) festhalten; spätere Prüfungen am selben Tag zählen nicht doppelt."""
    if r.get("fehler"):
        return
    tag = time.strftime("%Y-%m-%d", time.gmtime(r["zeit"]))
    with _LOCK:
        alle = _lade()
        if any(e["ca"] == r["ca"] and e["tag"] == tag for e in alle):
            return
        alle.append({"ca": r["ca"], "name": r["name"], "symbol": r["symbol"], "tag": tag, "zeit": r["zeit"],
                     "farbe": r["urteil"]["farbe"], "mc": r["markt"]["mc"], "preis": r["markt"]["preis"],
                     "rot": [s["de"] for g in r["gruppen"].values() for s in g if s["stufe"] == "rot"][:3]})
        _schreibe(alle)


def ergebnis(mc_vorher: float, mc_jetzt: float | None) -> str:
    if not mc_jetzt or not mc_vorher:
        return "tot" if not mc_jetzt else "gehalten"
    q = mc_jetzt / mc_vorher
    return "tot" if q < 0.10 else "gefallen" if q < 0.5 else "gehalten" if q <= 2 else "gestiegen"


def offene(now: float | None = None) -> list[dict]:
    now = now or time.time()
    return [e for e in _lade() if "ergebnis" not in e and now - e["zeit"] >= NACH]


def trage_ein(mcs: dict[str, float | None], now: float | None = None) -> int:
    """mcs: CA -> aktuelle Market Cap (None = kein Handelspaar). Gibt zurück, wie viele Einträge ein Ergebnis bekamen."""
    now = now or time.time()
    n = 0
    with _LOCK:
        alle = _lade()
        for e in alle:
            if "ergebnis" in e or now - e["zeit"] < NACH or e["ca"] not in mcs:
                continue
            e["mc_24h"] = mcs[e["ca"]]
            e["ergebnis"] = ergebnis(e["mc"], mcs[e["ca"]])
            e["geprueft"] = now
            n += 1
        if n:
            _schreibe(alle)
    return n


def statistik(eintraege: list[dict] | None = None) -> dict:
    """Pro Urteilsfarbe: wie viele geprüft, wie viele davon nach 24 h tot / gestiegen."""
    eintraege = _lade() if eintraege is None else eintraege
    out = {}
    for farbe in ("rot", "gelb", "gruen"):
        e = [x for x in eintraege if x["farbe"] == farbe and "ergebnis" in x]
        out[farbe] = {"geprueft": len(e), "tot": sum(x["ergebnis"] == "tot" for x in e),
                      "gestiegen": sum(x["ergebnis"] == "gestiegen" for x in e),
                      "offen": sum(1 for x in eintraege if x["farbe"] == farbe and "ergebnis" not in x)}
    return out


def liste(limit: int = 200) -> list[dict]:
    return sorted(_lade(), key=lambda e: -e["zeit"])[:limit]
