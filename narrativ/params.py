"""Automatisch angepasste Schwellen (innerhalb fester Grenzen). Die tägliche Selbstprüfung (narrativ.selbst) schreibt params.json."""
import json
import os

PFAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "daten", "params.json")
# name: (Standard, Minimum, Maximum, Schritt)
GRENZEN = {"momentum_min_kaeufe_5m": (80, 40, 200, 10), "momentum_min_vol_5m": (8000, 4000, 30000, 2000)}


def lade() -> dict:
    p = {k: v[0] for k, v in GRENZEN.items()}
    try:
        for k, v in json.load(open(PFAD)).items():
            if k in GRENZEN:
                p[k] = min(GRENZEN[k][2], max(GRENZEN[k][1], v))
    except (OSError, ValueError):
        pass
    return p
