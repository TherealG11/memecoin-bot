"""Paper-Konto: kauft jede Radar-Meldung virtuell und wertet nach Methode (Meldungsart, GUT/UNSICHER, Cluster ...) getrennt aus.
Liest die Meldungen nur mit (ntfy-Topic), ändert nichts am Radar. Kauft nie echt. Kein Netzwerk in diesem Modul (testbar)."""
from __future__ import annotations

import re
import statistics
import time

STAKE_USD = 50.0          # fester virtueller Einsatz pro Meldung
FEE = 0.03                # 3 % Gebühr+Slippage pro Seite (wie im Bot)
MAX_TRACK_S = 24 * 3600   # so lange wird jede Position beobachtet
KEIN_KURS_S = 2 * 3600    # so lange ohne Kurs, dann gilt der letzte Kurs als Ausstieg

CA_RE = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")


def extract_ca(ev: dict) -> str:
    """CA aus Click-Link (gmgn.ai/sol/token/<CA>), sonst aus dem Text."""
    m = re.search(r"/token/([1-9A-HJ-NP-Za-km-z]{32,44})", ev.get("click", "") or "")
    if m:
        return m.group(1)
    for c in CA_RE.findall(ev.get("message", "") or ""):
        if not c.startswith(("http", "x.com")):
            return c
    return ""


def art_von(title: str) -> str:
    t = (title or "").strip()
    tl = t.lower()
    if tl.startswith("radar-treffer"): return "Radar-Treffer"
    if tl.startswith("welle"): return "Welle"
    if tl.startswith("call von") or tl.startswith("call:") or tl.startswith("call"): return "Call Dritter"
    if "andere plattform" in tl: return "Andere Plattform"
    if "x-post vor launch" in tl or tl.startswith("meme"): return "Meme/Post"
    if tl.startswith(("gut", "unsicher")): return "Launch"
    if tl.startswith("holder-wachstum"): return "Holder-Wachstum"
    if tl.startswith("sprung"): return "Sprung"
    if tl.startswith("kopie-rennen"): return "Kopie-Rennen"
    if tl.startswith("neuer post nach dip"): return "Dip"
    if tl.startswith("test, kanal"): return "Telegram-Call"
    if tl.startswith(("profil", "projekt", "website")): return "Profil"
    return t.split(":")[0][:30] or "Unbekannt"


def tags_von(ev: dict) -> dict:
    title, text = ev.get("title", "") or "", ev.get("message", "") or ""
    blob = f"{title}\n{text}".lower()
    return {
        "art": art_von(title),
        "urteil": "UNSICHER" if "unsicher" in blob else ("GUT" if re.search(r"\bgut\b", blob) else "ohne"),
        "cluster": "Cluster-Warnung" if "cluster" in blob else "kein Cluster",
        "kategorie": "Projekt" if "projekt" in blob else ("Meme" if "meme" in blob else "?"),
        "original": "Original" if ("erster coin" in blob) else ("Kopie" if "kopie" in blob and "0 kopie" not in blob else "?"),
    }


def eingang(mc: float) -> str:
    if mc <= 0: return "MC ?"
    return "MC <15K" if mc < 15_000 else "MC 15-30K" if mc < 30_000 else "MC 30-60K" if mc < 60_000 else "MC >60K"


def alter_klasse(min_: float | None) -> str:
    if min_ is None: return "Alter ?"
    return "Alter <5min" if min_ < 5 else "Alter 5-30min" if min_ < 30 else "Alter 30-120min" if min_ < 120 else "Alter >2h"


def phase_von(dex_id: str) -> str:
    d = (dex_id or "").lower()
    if not d: return "Phase ?"
    return "Bonding Curve" if d in ("pumpfun", "pump.fun", "moonshot", "launchlab") else "migriert"


# ---- Ausstiegs-Varianten, alle auf demselben Kursverlauf simuliert ----
def _ret(entry: float, exitp: float) -> float:
    return exitp * (1 - FEE) / (entry * (1 + FEE)) - 1


class Variante:
    def __init__(self, name: str, tp=None, sl=None, trail=None, trail_ab=0.3, halten_s=None):
        self.name, self.tp, self.sl, self.trail, self.trail_ab, self.halten_s = name, tp, sl, trail, trail_ab, halten_s

    def pruefe(self, entry: float, peak: float, price: float, age_s: float) -> str | None:
        x = price / entry - 1
        if self.halten_s is not None and age_s >= self.halten_s: return "zeit"
        if age_s >= MAX_TRACK_S: return "max24h"
        if self.sl is not None and x <= -self.sl and not (self.trail and peak / entry - 1 >= self.trail_ab): return "stop"
        if self.tp is not None and x >= self.tp: return "ziel"
        if self.trail and peak / entry - 1 >= self.trail_ab and price <= peak * (1 - self.trail): return "trail"
        return None


VARIANTEN = [
    Variante("TP+100/SL-30", tp=1.0, sl=0.30),
    Variante("TP+50/SL-20", tp=0.5, sl=0.20),
    Variante("Trail 25% ab +30%", sl=0.30, trail=0.25, trail_ab=0.3),
    Variante("Halten 1h", halten_s=3600),
    Variante("Halten 4h", halten_s=4 * 3600),
    Variante("Halten 24h", halten_s=24 * 3600),
]
HAUPT = VARIANTEN[0].name


def neue_position(sig: dict, price: float, mcap: float, dex_id: str, alter_min: float | None, now: float) -> dict:
    t = dict(sig["tags"])
    t.update(phase=phase_von(dex_id), mc=eingang(mcap), alter=alter_klasse(alter_min))
    return {"id": f"{sig['ca']}|{t['art']}", "ca": sig["ca"], "titel": sig.get("title", ""), "signal_ts": sig["ts"],
            "ts": now, "entry": price, "mcap": mcap, "tags": t, "peak": price, "last": price, "last_ts": now,
            "exits": {}, "offen": True}


def tick(pos: dict, price: float | None, now: float) -> None:
    """Aktualisiert Position mit neuem Kurs (None = kein Kurs)."""
    age = now - pos["ts"]
    if price is None:
        if now - pos["last_ts"] >= KEIN_KURS_S:
            price = pos["last"]
            pos["kein_kurs"] = True
        else:
            return
    else:
        pos["last"], pos["last_ts"] = price, now
        pos["peak"] = max(pos["peak"], price)
    for v in VARIANTEN:
        if v.name in pos["exits"]: continue
        grund = v.pruefe(pos["entry"], pos["peak"], price, age)
        if grund:
            pos["exits"][v.name] = {"ret": _ret(pos["entry"], price), "grund": grund, "ts": now}
    if len(pos["exits"]) == len(VARIANTEN):
        pos["offen"] = False


# ---- Auswertung ----
def gruppe(rets: list[float]) -> dict:
    n = len(rets)
    if not n: return {"n": 0}
    return {"n": n, "treffer": sum(r > 0 for r in rets) / n, "avg": sum(rets) / n, "med": statistics.median(rets),
            "x2": sum(r >= 1.0 for r in rets) / n, "rug": sum(r <= -0.8 for r in rets) / n, "pnl": sum(rets) * STAKE_USD}


DIMS = [("art", "Meldungsart"), ("urteil", "GUT / UNSICHER"), ("cluster", "Cluster"), ("kategorie", "Kategorie"),
        ("original", "Original"), ("phase", "Phase beim Kauf"), ("mc", "Marktwert beim Kauf"), ("alter", "Coin-Alter beim Kauf")]


def bericht(positionen: list[dict], start: float, ende: float, now: float | None = None) -> str:
    now = now or time.time()
    L = [f"# Paper-Konto Auswertung ({time.strftime('%Y-%m-%d %H:%M', time.gmtime(now))} UTC)",
         f"Laufzeit: {time.strftime('%d.%m.', time.gmtime(start))} bis {time.strftime('%d.%m.%Y', time.gmtime(ende))}. "
         f"Einsatz {STAKE_USD:.0f} $ pro Meldung, {FEE:.0%} Gebühr/Slippage pro Seite. Rendite netto pro Trade. "
         "Treffer = Rendite > 0, 2x = mindestens +100 %, Rug = mindestens -80 %.", ""]
    n_all = len(positionen)
    L.append(f"Positionen gesamt: {n_all}, davon noch offen: {sum(p['offen'] for p in positionen)}.\n")
    for v in VARIANTEN:
        done = [p for p in positionen if v.name in p["exits"]]
        g = gruppe([p["exits"][v.name]["ret"] for p in done])
        if g["n"]:
            L.append(f"- **{v.name}**: n={g['n']}, Ø {g['avg']:+.0%}, Median {g['med']:+.0%}, Summe {g['pnl']:+,.0f} $")
    L.append("")
    for var in [HAUPT] + [v.name for v in VARIANTEN[1:]]:
        L.append(f"## Ausstieg: {var}" + ("  (Hauptvariante)" if var == HAUPT else ""))
        done = [p for p in positionen if var in p["exits"]]
        if not done:
            L.append("Noch keine abgeschlossenen Trades.\n"); continue
        for key, name in DIMS:
            L += [f"\n**{name}**", "| Gruppe | n | Treffer | Ø Rendite | Median | 2x | Rug | Summe $ |", "|---|---|---|---|---|---|---|---|"]
            keys = sorted({p["tags"].get(key, "?") for p in done})
            rows = []
            for k in keys:
                g = gruppe([p["exits"][var]["ret"] for p in done if p["tags"].get(key, "?") == k])
                rows.append((g["avg"], f"| {k} | {g['n']} | {g['treffer']:.0%} | {g['avg']:+.0%} | {g['med']:+.0%} | {g['x2']:.0%} | {g['rug']:.0%} | {g['pnl']:+,.0f} |"))
            L += [r for _, r in sorted(rows, reverse=True)]
        L.append("")
        if var == HAUPT:   # Ausstiege nach Hauptvariante nur kurz, damit der Bericht lesbar bleibt
            L.append("_Weitere Ausstiegs-Varianten unten, jeweils mit denselben Tabellen._\n")
    L.append("Hinweis: Wenig Trades pro Gruppe (n unter 20) sind Zufall, keine Aussage. Kurse kommen im Minutentakt von DexScreener; "
             "ein Ausstieg zählt zum beobachteten Kurs, nicht zur Schwelle (ehrlicher, aber oft schlechter).")
    return "\n".join(L)
