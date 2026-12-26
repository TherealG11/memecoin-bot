"""Paper-Vorwärtstest "Rückfall bei grossen Coins, mit und ohne früheres Comeback" (kein echtes Geld).

Idee von Amen (26.12.2026): Coins, die schon über 1 Mio. MC waren, fallen und kommen oft wieder. Nur kaufen,
wenn der Coin schon mindestens ein Comeback hatte. Die Auswertung vom 26.12. (research/comeback_2026-12-26/)
zeigte rückwirkend KEINEN Vorteil durch ein früheres Comeback. Dieser Test prüft das an neuen Coins.

Gruppen (je 70 CHF pro Trade, getrennt gezählt):
  comeback : Hoch >= 1 Mio, danach schon mind. 1 Mal Fall auf <= 50 % und wieder 2 Stundenschlüsse >= 1 Mio
  ohne     : Hoch >= 1 Mio, noch kein Comeback (Vergleich)
Signal: aktueller MC <= 50 % vom letzten Zwischenhoch UND < 700K UND >= 100K, Liquidität >= 20K.
Ausstieg: Stop -30 %, Ziel +100 %, spätestens nach 7 Tagen. Kosten 1,5 % pro Seite.
Jeder Coin wird pro Gruppe nur einmal gekauft.

Schutz gegen schlechte Daten:
  - nur Mints, die auf "pump" enden
  - "echtes Hoch": 2 Stundenschlüsse in Folge über der Schwelle und mind. 300K $ Volumen bis dahin
  - Jupiter-MC und Kerzen-MC dürfen höchstens Faktor 1.5 auseinanderliegen (sonst falscher Kurs)
  - Kopien mit gleichem Symbol: nur der Coin mit dem meisten 24h-Volumen zählt (Kopien werden geloggt)

Aufruf: python3 -m forward.comeback_forward --state-dir forward/comeback_state [--once | --hours 168]
Neustart jederzeit möglich, alles liegt im state-dir.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
JUP = "https://lite-api.jup.ag/tokens/v2"
SUPPLY = 1e9
COST = 0.015
CHF = 70.0
REAL_MC = 1e6
MIN_VOL = 3e5
DIP = 0.5
SIG_MAX = 7e5
SIG_MIN = 1e5
MIN_LIQ = 20000.0
STOP, TARGET = 0.30, 1.00
LATE = 0.40          # Einstieg unter 40 % vom Zwischenhoch = "spaet" (Rückblick kaufte direkt beim Fall auf 50 %)
MAX_HOLD_S = 7 * 86400
GROUPS = ("comeback", "ohne")
KNOWN = "/mnt/project-files/memecoin-bot/research/comeback_2026-12-26/big.json"


def log(*a):
    print(dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def http(url, tries=4):
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={"accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(15 * (a + 1) if e.code == 429 else 5)
        except Exception:
            time.sleep(5 * (a + 1))
    return None


class State:
    def __init__(self, d):
        self.d = d
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "state.json")
        s = json.load(open(p)) if os.path.exists(p) else {}
        self.pools = s.get("pools", {})        # mint -> pool
        self.open = s.get("open", [])
        self.bought = {g: set(s.get("bought", {}).get(g, [])) for g in GROUPS}
        self.seen = s.get("seen", {})          # mint -> letzter Befund

    def save(self):
        s = {"pools": self.pools, "open": self.open, "seen": self.seen,
             "bought": {g: sorted(v) for g, v in self.bought.items()}}
        p = os.path.join(self.d, "state.json")
        json.dump(s, open(p + ".tmp", "w"))
        os.replace(p + ".tmp", p)

    def trade_row(self, row):
        p = os.path.join(self.d, "trades.csv")
        new = not os.path.exists(p)
        with open(p, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["gruppe", "symbol", "mint", "comebacks", "kauf_zeit", "kauf_mc", "zwischenhoch", "verkauf_zeit",
                            "verkauf_mc", "grund", "ergebnis_pct", "chf", "einstieg"])
            w.writerow(row)


def candles(pool, pages=4):
    """Stundenkerzen, bis zu pages*1000 Stunden zurück (sonst fehlen Comebacks aus älteren Wochen)."""
    rows, before = {}, int(time.time()) + 3600
    for _ in range(pages):
        d = http(f"{GT}/pools/{pool}/ohlcv/hour?limit=1000&currency=usd&aggregate=1&before_timestamp={before}")
        try:
            lst = d["data"]["attributes"]["ohlcv_list"]
        except Exception:
            break
        if not lst:
            break
        for r in lst:
            rows[int(r[0])] = r
        if len(lst) < 1000:
            break
        before = min(int(r[0]) for r in lst)
        time.sleep(2.5)
    return sorted([(t,) + tuple(float(v) * SUPPLY for v in r[1:5]) + (float(r[5]),) for t, r in rows.items()])


def athline(c):
    a = cv = 0
    out = []
    for i, x in enumerate(c):
        cv += x[5]
        if i and cv >= MIN_VOL:
            a = max(a, min(x[4], c[i - 1][4]))
        out.append(a)
    return out


def cycles(c):
    """Zählt Comebacks und gibt (Anzahl, Zwischenhoch, Zustand) zurück. Zustand 'dn' = aktuell im Fall."""
    A = athline(c)
    H = 0.0
    state, n = "up", 0
    for i in range(1, len(c)):
        cl = min(c[i][4], c[i - 1][4])
        if A[i] < REAL_MC:
            continue
        if state == "up":
            H = max(H, cl, A[i] if H == 0 else 0)
            if c[i][4] <= (1 - DIP) * H and c[i][4] < SIG_MAX:
                state = "dn"
        else:
            if cl >= REAL_MC:
                n += 1
                state, H = "up", cl
    return n, H, state, A[-1]


def discover(st):
    mints = {}
    for kind in ("toptraded/24h", "toptrending/24h"):
        d = http(f"{JUP}/{kind}?limit=100") or []
        for t in d:
            if t["id"].endswith("pump"):
                mints[t["id"]] = t
    for pg in range(1, 6):
        d = http(f"{GT}/dexes/pumpswap/pools?page={pg}&sort=h24_volume_usd_desc")
        time.sleep(2.5)
        for p in (d or {}).get("data", []):
            try:
                m = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
            except Exception:
                continue
            if m.endswith("pump"):
                st.pools.setdefault(m, p["attributes"]["address"])
                mints.setdefault(m, None)
    if os.path.exists(KNOWN):
        for m in json.load(open(KNOWN)):
            mints.setdefault(m, None)
    return mints


def jup_info(mints):
    out = {}
    ms = list(mints)
    for i in range(0, len(ms), 100):
        for t in http(f"{JUP}/search?query=" + ",".join(ms[i:i + 100])) or []:
            out[t["id"]] = t
    return out


def pool_of(st, m):
    if m not in st.pools:
        d = http(f"{GT}/tokens/{m}/pools?page=1")
        time.sleep(2.5)
        try:
            st.pools[m] = d["data"][0]["attributes"]["address"]
        except Exception:
            st.pools[m] = None
    return st.pools[m]


def scan(st):
    mints = discover(st)
    info = jup_info(mints)
    log("Kandidaten", len(mints), "Jupiter-Infos", len(info))
    # Kopien: gleiches Symbol -> nur grösstes 24h-Volumen
    best = {}
    for m, t in info.items():
        v = ((t.get("stats24h") or {}).get("buyVolume") or 0) + ((t.get("stats24h") or {}).get("sellVolume") or 0)
        k = (t.get("symbol") or "").lower()
        if k not in best or v > best[k][1]:
            best[k] = (m, v)
    ok_mints = {v[0] for v in best.values()}
    now = int(time.time())
    for m, t in info.items():
        if m not in ok_mints:
            st.seen[m] = {"zeit": now, "befund": "kopie"}
            continue
        mc_pre, liq_pre = t.get("mcap") or 0, t.get("liquidity") or 0
        if not (SIG_MIN <= mc_pre <= SIG_MAX) or liq_pre < MIN_LIQ:
            st.seen[m] = {"zeit": now, "sym": t.get("symbol"), "befund": "mc_ausserhalb_oder_wenig_liquiditaet", "mc": round(mc_pre)}
            continue
        pool = pool_of(st, m)
        if not pool:
            continue
        c = candles(pool)
        time.sleep(2.5)
        if len(c) < 24:
            continue
        mc_j = t.get("mcap") or 0
        if not mc_j or not (1 / 1.5 <= c[-1][4] / mc_j <= 1.5):
            st.seen[m] = {"zeit": now, "befund": "kurs_passt_nicht"}
            continue
        n, H, state, ath = cycles(c)
        if ath < REAL_MC:
            st.seen[m] = {"zeit": now, "befund": "nie_1M"}
            continue
        liq = t.get("liquidity") or 0
        mc = mc_j
        sig = state == "dn" and SIG_MIN <= mc <= min(SIG_MAX, (1 - DIP) * H) and liq >= MIN_LIQ
        st.seen[m] = {"zeit": now, "sym": t.get("symbol"), "comebacks": n, "hoch": round(ath), "zwischenhoch": round(H),
                      "mc": round(mc), "zustand": state, "signal": bool(sig)}
        if not sig:
            continue
        g = "comeback" if n >= 1 else "ohne"
        if m in st.bought[g]:
            continue
        st.bought[g].add(m)
        st.open.append({"g": g, "m": m, "sym": t.get("symbol"), "pool": pool, "n": n, "H": H, "t0": now,
                        "mc0": mc, "entry": mc * (1 + COST),
                        "einstieg": "am_signal" if mc >= LATE * H else "spaet"})
        log("KAUF", g, t.get("symbol"), m[:6], f"mc {mc/1e3:.0f}K zwischenhoch {H/1e6:.2f}M comebacks {n}")
    st.save()


def check_open(st):
    """Rechnet Stop und Ziel aus den Stundenkerzen seit dem Kauf nach (ein verspäteter Lauf schadet nicht).
    Erste Kerze ist die Kaufstunde selbst, sie zählt nicht. Treffen Stop und Ziel in derselben Kerze, gilt der Stop."""
    keep = []
    now = int(time.time())
    for p in st.open:
        c = candles(p["pool"], pages=1)
        time.sleep(2.5)
        if not c:
            keep.append(p)
            continue
        why, tx, mc = None, now, c[-1][4]
        for x in c:
            if x[0] <= p["t0"] - p["t0"] % 3600:
                continue
            lo, hi = x[3], x[2]
            if lo <= p["mc0"] * (1 - STOP):
                why, tx, mc = "stop", x[0], min(x[1], p["mc0"] * (1 - STOP))
                break
            if hi >= p["mc0"] * (1 + TARGET):
                why, tx, mc = "ziel", x[0], max(x[1], p["mc0"] * (1 + TARGET))
                break
        if not why and now - p["t0"] >= MAX_HOLD_S:
            why, tx, mc = "7_tage", now, c[-1][4]
        p["last_mc"] = round(c[-1][4])
        ret = mc * (1 - COST) / p["entry"] - 1
        if why:
            st.trade_row([p["g"], p["sym"], p["m"], p["n"], dt.datetime.fromtimestamp(p["t0"], dt.timezone.utc).isoformat(),
                          round(p["mc0"]), round(p["H"]), dt.datetime.fromtimestamp(tx, dt.timezone.utc).isoformat(), round(mc), why,
                          round(ret * 100, 1), round(CHF * ret, 2), p.get("einstieg", "")])
            log("VERKAUF", p["g"], p["sym"], why, f"{ret:+.0%}")
        else:
            keep.append(p)
    st.open = keep
    st.save()


def status(st):
    lines = ["# Rückfall bei grossen Coins: Paper-Test", f"Stand {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC", ""]
    rows = list(csv.DictReader(open(os.path.join(st.d, "trades.csv")))) if os.path.exists(os.path.join(st.d, "trades.csv")) else []
    for g in GROUPS:
        r = [float(x["ergebnis_pct"]) for x in rows if x["gruppe"] == g]
        o = [p for p in st.open if p["g"] == g]
        avg = f"{sum(r)/len(r):+.1f} %" if r else "-"
        win = f"{sum(x > 0 for x in r)/len(r):.0%}" if r else "-"
        lines.append(f"- **{g}**: {len(r)} abgeschlossen (Ø {avg}, Treffer {win}), {len(o)} offen")
        for e in ("am_signal", "spaet"):
            re_ = [float(x["ergebnis_pct"]) for x in rows if x["gruppe"] == g and x.get("einstieg") == e]
            oe = [p for p in o if p.get("einstieg") == e]
            lines.append(f"  - Einstieg {e}: {len(re_)} abgeschlossen" + (f" (Ø {sum(re_)/len(re_):+.1f} %)" if re_ else "") + f", {len(oe)} offen")
    lines += ["", "Aktuelle Kandidaten (Signal oder nahe dran):"]
    for m, s in st.seen.items():
        if s.get("signal"):
            lines.append(f"- {s['sym']} {m[:6]}: MC {s['mc']/1e3:.0f}K, Zwischenhoch {s['zwischenhoch']/1e6:.2f}M, Comebacks {s['comebacks']}")
    open(os.path.join(st.d, "STATUS.md"), "w").write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", default="forward/comeback_state")
    ap.add_argument("--hours", type=float, default=168)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    st = State(a.state_dir)
    end = time.time() + a.hours * 3600
    last_scan = 0
    while True:
        if time.time() - last_scan >= 3600 or a.once:
            scan(st)
            last_scan = time.time()
        check_open(st)
        status(st)
        if a.once or time.time() > end:
            break
        time.sleep(600)


if __name__ == "__main__":
    main()
