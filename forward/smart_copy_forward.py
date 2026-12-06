"""Live-Paper-Test: Smart-Wallets kopieren (kein echtes Geld).

Regel (so wie Amen es will):
  * Eine Smart-Wallet kauft einen pump.fun-Coin -> wir kaufen sofort mit (0,1 SOL Paper).
  * Dieselbe Wallet verkauft (auch nur einen Teil) -> wir verkaufen sofort alles.
  * Notbremse: nach 60 Min ohne Verkauf der Wallet, oder wenn der Coin 30 Min keinen Trade mehr hat
    (z. B. Wechsel auf PumpSwap), schliessen wir zum letzten bekannten Preis.

Preise: echte Live-Trades aus den pump.fun-Programm-Logs (Solana-RPC). Unser Fill ist der Kurvenpreis
nach dem ersten Trade, der mindestens LAG Sekunden nach dem Signal kommt (realistisch: nächster Block).
Zum Vergleich läuft parallel die Variante "sofort" (Kurvenpreis direkt nach dem Trade der Wallet,
schneller geht es nicht).

Kosten pro Seite: pump.fun-Gebühr + Tip/Priority Fee + Slippage (siehe FEE_SIDE). Brutto und netto werden
beide gespeichert.

Smart-Wallets: Start-Liste forward/smart_wallets.json (an beiden Testtagen im Plus). Zusätzlich lernt der
Bot live mit: Alle 6 Stunden kommen die Wallets dazu, die in den letzten 24 Stunden am meisten verdient
haben (>= 5 Coins, >= 50 % im Plus) – so wie GMGN & Co. ihre Listen bauen.

Aufruf: python3 -m forward.smart_copy_forward --state-dir <ordner> [--hours 168]
Der Lauf lässt sich jederzeit neu starten, offene Positionen und Ergebnisse liegen im state-dir.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import csv
import datetime as dt
import json
import os
import time

from bot.data.feed import PUMP_PROGRAM, decode_trade_log

SIZE_SOL = 0.1
FEE_SIDE = 0.0125 + 0.005 + 0.005     # pump.fun-Gebühr 1,25 % + Tip/Priority ~0,5 % + Slippage ~0,5 %
LAG_S = 0.4                           # etwa ein Block
MAX_HOLD_S = 3600
STALE_S = 1800
REFRESH_S = 6 * 3600
LIVE_TOP = 100
VARIANTS = ("naechster_block", "sofort", "halten", "filter_halten", "hype_frisch", "hype_echt", "ausgesucht")
ENTRY_ACTIVE = ("hype_frisch", "hype_echt", "ausgesucht")     # Smart-Copy-Varianten seit 23.11. 23:00 (CH) gestoppt: klar im Minus
# hype_frisch (Amens Strategie): frische Coins mit echtem Hype früh kaufen (4-7k $ MC) und den Boom abwarten
H_MAX_AGE = 900                       # höchstens 15 Min alt
H_MCAP = (57.0, 100.0)                # ~4'000-7'000 $ bei ~70 $/SOL
ALARM_USD = (10000.0, 20000.0)        # Alarm für Amen: Market Cap ca. 12-20k $ (Ziel ~15k $)
H_MCAP_EARLY = 140.0                 # bis ~10'000 $, wenn der Coin höchstens 5 Min alt ist
H_MIN_BUYERS = 15; H_MIN_BUY_SOL = 5.0; H_BUY_SELL = 2.0
H_MAX_TOP_SHARE = 0.25                # kein einzelner Käufer > 25 % des Kaufvolumens (gegen Bundles)
H_MAX_RETAIL_AVG = 1.5               # Einzelhändler-Check: Ø Kauf pro Käufer höchstens 1.5 SOL (Bots kaufen gross und gleichmässig)
H_MAX_BUYS_PER_BUYER = 2.0            # gegen Wash-Trading (immer dieselben Wallets)
H_STOP = 0.35                         # Stop -35 % bis zum ersten Ziel
H_TPS = ((2.0, 1 / 3), (4.0, 1 / 3))  # bei 2x und 4x je ein Drittel verkaufen
H_TRAIL = 0.40                        # Rest: raus bei 40 % unter dem Hoch
H_MAX_HOLD = 6 * 3600
HYPE = ("hype_frisch", "hype_echt", "ausgesucht")
# ausgesucht (ab 24.11. CH): jeder Kandidat von hype_frisch wird einzeln geprüft (Steckbrief in pruefberichte.csv),
# gekauft wird nur, wenn alles passt, und höchstens 5 Coins pro Tag.
A_MAX_BUNDLE = 0          # keine fremden Wallets, die in den ersten 2 s gekauft haben
A_MAX_SELLERS = 2         # bisher höchstens 2 Verkäufer
A_MAX_DEV_PCT = 5.0       # Dev hält höchstens 5 %
A_MAX_TOP10 = 45.0        # Top 10 Holder höchstens 45 %
A_LINK_WALLETS = 3        # 3+ Top-Holder mit derselben Geldquelle = eine Person mit Bots
A_MAX_PAIRS = 2           # 2+ kleine 2er-Paare mit gleicher Geldquelle = Bot-Muster
A_LINK_PCT = 8.0          # oder 2+ verknüpfte Wallets, die zusammen mind. 8 % halten
A_PER_DAY = 50
# Teilverkauf bei Unsicherheit (Amen 24.11.): 25 % raus, wenn ein Warnzeichen kommt, höchstens 2-mal, mind. 60 s Abstand
W_FRAC = 0.25; W_MAX = 2; W_COOLDOWN = 60
W_SELL_RATIO = 1.5        # in 30 s 1,5x mehr verkauft als gekauft
W_DROP = 0.20             # 20 % unter dem Hoch                       # Amen 24.11.: heute ~50 Coins, damit es vielfältiger ist
# hype_echt (ab 23.11. 23:45 CH): wie hype_frisch, aber gegen Launch-Bundles: hype_frisch kaufte fast nur Coins
# in der ersten Sekunde (15 Wallets kaufen gleichzeitig = Bundle des Devs) und verlor 34 % pro Trade.
E_MIN_AGE = 90                        # frühestens 90 s nach dem Launch
E_SKIP_FIRST_S = 5                    # Käufe der ersten 5 s zählen nicht (Bundles)
E_MIN_SECONDS = 15                    # Käufe verteilt auf mind. 15 verschiedene Sekunden
E_RECENT_BUYERS = 8                   # mind. 8 Käufer in den letzten 20 s (Hype läuft noch)
COPY_EXIT = ("naechster_block", "sofort")   # verkaufen, wenn die Wallet verkauft
# Eigener Ausstieg (Amens Idee: nicht sofort mitverkaufen, länger halten)
STOP = 0.30            # Stop bei -30 %
TRAIL_START = 0.30     # ab +30 % ...
TRAIL = 0.25           # ... raus, wenn 25 % vom Hoch gefallen
# Coin-Filter für filter_halten: frisch, Hype, mehrere Smart-Wallets
F_MAX_AGE = 1800; F_MIN_BUYERS = 10; F_MIN_BUY_SOL = 3.0; F_BUY_SELL = 1.5
F_MCAP = (30.0, 400.0); F_MIN_SMART = 2
# Grösser setzen nur bei starkem Signal (Amen: "riskieren, aber nur wenn es Potenzial gibt")
STRONG_SMART = 3; STRONG_BUYERS = 20; STRONG_CHF = 140.0
TRADE_CHF = 70.0                      # Amens Einsatz pro Trade
SOL_CHF = 57.0                        # ~70 $ je SOL x 0,81 CHF/$ (Stand 23.11.2026, grob)
TRADE_SOL = TRADE_CHF / SOL_CHF       # ~1,2 SOL
CURVE_K = 30.0 * 1.073e9              # virtuelle SOL x virtuelle Token der pump.fun-Kurve
FEE_70 = 0.0125 + 0.005               # Gebühr + Tip pro Seite; Slippage kommt aus der Kurve selbst

FIELDS = ["variante", "mint", "wallet", "quelle", "signal_ts", "entry_ts", "entry_px", "exit_ts", "exit_px",
          "grund", "brutto_pct", "netto_pct", "netto_sol", "filter", "einsatz_chf"]


def utc(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class SmartCopy:
    def __init__(self, state_dir: str, seed_file: str):
        self.dir = state_dir
        os.makedirs(state_dir, exist_ok=True)
        self.seed = {w["wallet"] for w in json.load(open(seed_file))}
        st = self._load("state.json", {})
        self.live_smart: set = set(st.get("live_smart", []))
        self.open: dict = st.get("open", {})                 # key variante|mint -> position
        self.uptime: dict = st.get("uptime", {})             # Tag -> Sekunden gelaufen
        self.last_refresh = st.get("last_refresh", 0.0)
        self.started = st.get("started", time.time())
        self.price: dict = {}                                # mint -> (ts, px)
        self.first_buyer: dict = {}                          # mint -> erste gesehene Käufer-Wallet (meist Dev)
        self.pending: list = []                              # Fills, die auf den nächsten Trade warten
        self.hist: dict = {}                                 # mint -> deque (ts, wallet, buy, sol), letzte 60 s
        self.first_seen: dict = {}
        self.smart_buys: dict = {}                           # mint -> {wallet: ts}
        self.pnl = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])   # (w,m) -> in, out, tok, ts
        self.trades_seen = 0
        self.signals = 0
        self.dev_sold: set = set()
        self.hype_done: set = set(st.get("hype_done", []))
        self.coin: dict = {}                                 # junge Coins: Holder, Käufer, Verkäufer seit Launch
        self.names: dict = {}
        import concurrent.futures
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=2)
        self.checks: dict = {}
        self.recent_names = collections.deque()              # (ts, Wörter) aller Launches, für den Trend-Check
        self.picked_day: dict = st.get("picked_day", {})
        self.alarm_done: set = set()
        self._strong = False

    # ---------- Dateien ----------
    def _load(self, name, default):
        try:
            return json.load(open(os.path.join(self.dir, name)))
        except (OSError, ValueError):
            return default

    def save(self):
        tmp = os.path.join(self.dir, "state.json.tmp")
        json.dump({"live_smart": sorted(self.live_smart), "open": self.open, "uptime": self.uptime,
                   "last_refresh": self.last_refresh, "started": self.started,
                   "hype_done": sorted(self.hype_done)[-50000:],
                   "picked_day": self.picked_day}, open(tmp, "w"))
        os.replace(tmp, os.path.join(self.dir, "state.json"))

    def _write_trade(self, row):
        path = os.path.join(self.dir, "trades.csv")
        new = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerow(row)

    @property
    def smart(self):
        return self.seed | self.live_smart

    # ---------- Handel ----------
    def on_trade(self, ts, mint, wallet, is_buy, sol, tok, mcap):
        self.trades_seen += 1
        px = mcap / 1e9
        self.price[mint] = (ts, px)
        self.first_buyer.setdefault(mint, wallet if is_buy else "")
        self.first_seen.setdefault(mint, ts)
        c = self.coin.get(mint)
        if c is None and ts - self.first_seen[mint] < 5:
            c = self.coin[mint] = {"t0": self.first_seen[mint], "dev": wallet if is_buy else "", "bal": collections.defaultdict(float),
                                   "first_buy": {}, "sellers": set()}
        if c is not None and ts - c["t0"] < 1200:
            c["bal"][wallet] += tok if is_buy else -tok
            if is_buy:
                c["first_buy"].setdefault(wallet, ts)
            else:
                c["sellers"].add(wallet)
        elif c is not None:
            del self.coin[mint]
        h = self.hist.setdefault(mint, collections.deque())
        h.append((ts, wallet, is_buy, sol))
        while h and h[0][0] < ts - 60:
            h.popleft()
        p = self.pnl[(wallet, mint)]
        if is_buy:
            p[0] += sol; p[2] += tok
        else:
            p[1] += sol; p[2] -= tok
        p[3] = ts
        # Fills, die auf diesen Zeitpunkt gewartet haben
        still = []
        for f in self.pending:
            if f["mint"] == mint and ts >= f["due"]:
                self._fill(f, ts, px)
            else:
                still.append(f)
        self.pending = still
        if not is_buy and wallet and wallet == self.first_buyer.get(mint):
            self.dev_sold.add(mint)
        self._own_exits(ts, mint, px)
        self._hype_exits(ts, mint, px, wallet, is_buy, tok)
        for v in HYPE:
            if (mint if v == "hype_frisch" else f"{v}|{mint}") not in self.hype_done:
                self._hype_entry(ts, mint, px, v)
        self._alarm_check(ts, mint, px)

        if wallet not in self.smart:
            return
        src = "start" if wallet in self.seed else "live"
        if is_buy:
            if self.first_buyer.get(mint) == wallet:
                return                                   # erster Käufer = fast immer der Dev selbst
            self.smart_buys.setdefault(mint, {})[wallet] = ts
            ok, why = self._filter(ts, mint, px)
            for v in VARIANTS:
                key = f"{v}|{mint}"
                if key in self.open or any(f["key"] == key for f in self.pending):
                    continue
                if v not in ENTRY_ACTIVE or v in HYPE:
                    continue
                if v == "filter_halten" and not ok:
                    continue
                self.signals += 1
                f = {"key": key, "variante": v, "mint": mint, "wallet": wallet, "quelle": src, "side": "buy",
                     "signal_ts": ts, "due": ts + (0 if v == "sofort" else LAG_S), "filter": why,
                     "einsatz_chf": STRONG_CHF if (v == "filter_halten" and self._strong) else TRADE_CHF}
                if v == "sofort":
                    self._fill(f, ts, px)
                else:
                    self.pending.append(f)
        else:
            for v in COPY_EXIT:
                key = f"{v}|{mint}"
                pos = self.open.get(key)
                if pos and pos["wallet"] == wallet and not pos.get("closing"):
                    pos["closing"] = True
                    f = {"key": key, "variante": v, "mint": mint, "side": "sell", "grund": "Wallet verkauft",
                         "due": ts + (LAG_S if v == "naechster_block" else 0)}
                    if v == "sofort":
                        self._fill(f, ts, px)
                    else:
                        self.pending.append(f)

    def _filter(self, ts, mint, px):
        """Lohnt sich der Coin? Frisch, Hype (viele Käufer, mehr Kauf als Verkauf), mehrere Smart-Wallets."""
        h = self.hist.get(mint, ())
        buyers = {w for t, w, b, _ in h if b}
        buy = sum(x for _, _, b, x in h if b); sell = sum(x for _, _, b, x in h if not b)
        smart_n = sum(1 for t in self.smart_buys.get(mint, {}).values() if t >= ts - 300)
        age = ts - self.first_seen.get(mint, ts)
        mcap = px * 1e9
        why = f"Alter {age / 60:.0f} Min, {len(buyers)} Käufer/60s, Kauf {buy:.1f} / Verkauf {sell:.1f} SOL, {smart_n} Smart, MC {mcap:.0f} SOL"
        self._strong = smart_n >= STRONG_SMART and len(buyers) >= STRONG_BUYERS
        ok = (age <= F_MAX_AGE and len(buyers) >= F_MIN_BUYERS and buy >= F_MIN_BUY_SOL
              and buy >= F_BUY_SELL * max(sell, 1e-9) and F_MCAP[0] <= mcap <= F_MCAP[1] and smart_n >= F_MIN_SMART)
        return ok, why

    def _hype_entry(self, ts, mint, px, v="hype_frisch"):
        """Echter Hype auf einem frischen Coin? Dann früh rein."""
        done_key = mint if v == "hype_frisch" else f"{v}|{mint}"
        t0 = self.first_seen.get(mint, ts)
        age = ts - t0
        if age > H_MAX_AGE:
            self.hype_done.add(done_key)
            return
        if v == "hype_echt" and age < E_MIN_AGE:
            return
        mcap = px * 1e9
        if not (H_MCAP[0] <= mcap <= (H_MCAP_EARLY if age <= 300 else H_MCAP[1])) or mint in self.dev_sold:
            return
        h = self.hist.get(mint, ())
        if v == "hype_echt":
            h = [e for e in h if e[0] > t0 + E_SKIP_FIRST_S]
            secs = {int(e[0]) for e in h if e[2]}
            recent = {e[1] for e in h if e[2] and e[0] >= ts - 20}
            if len(secs) < E_MIN_SECONDS or len(recent) < E_RECENT_BUYERS:
                return
        per = collections.defaultdict(float); nbuys = 0
        sell = 0.0
        for _, w, b, x in h:
            if b:
                per[w] += x; nbuys += 1
            else:
                sell += x
        buy = sum(per.values())
        if len(per) < H_MIN_BUYERS or buy < H_MIN_BUY_SOL or buy < H_BUY_SELL * sell:
            return
        if max(per.values()) > H_MAX_TOP_SHARE * buy or nbuys / len(per) > H_MAX_BUYS_PER_BUYER:
            return
        if v == "ausgesucht":
            self.hype_done.add(done_key)
            if not self._pruefen(ts, mint, mcap, len(per), buy, sell):
                return
        self.hype_done.add(done_key)
        self.signals += 1
        why = (f"Alter {age / 60:.1f} Min, MC {mcap:.0f} SOL (~{mcap * SOL_CHF / 0.81 / 1000:.1f}k $), {len(per)} Käufer/60s, "
               f"Kauf {buy:.1f} / Verkauf {sell:.1f} SOL, grösster Käufer {max(per.values()) / buy * 100:.0f} %")
        self.pending.append({"key": f"{v}|{mint}", "variante": v, "mint": mint, "wallet": "",
                             "quelle": "hype", "side": "buy", "signal_ts": ts, "due": ts + LAG_S, "filter": why,
                             "einsatz_chf": TRADE_CHF})

    def _alarm_check(self, ts, mint, px):
        """Alarm für Amen: ein richtig guter Coin bei ca. 12-20k $ Market Cap (kein Handel, nur Meldung in alerts.jsonl).
        Gleiche Prüfung wie 'ausgesucht' (keine Bundles, Dev/Top-10 ok, keine verknüpften Wallets) plus echter Hype."""
        if mint in self.alarm_done or mint in self.dev_sold or mint in self.checks:
            return
        mcap = px * 1e9
        usd = mcap * SOL_CHF / 0.81
        age = ts - self.first_seen.get(mint, ts)
        if age > 1100:
            self.alarm_done.add(mint)
            return
        if not (ALARM_USD[0] <= usd <= ALARM_USD[1]):
            return
        h = self.hist.get(mint, ())
        per = collections.defaultdict(float); nbuys = 0; sell = 0.0
        for _, w, b, x in h:
            if b:
                per[w] += x; nbuys += 1
            else:
                sell += x
        buy = sum(per.values())
        if len(per) < H_MIN_BUYERS or buy < H_MIN_BUY_SOL or buy < H_BUY_SELL * sell:
            return
        if max(per.values()) > H_MAX_TOP_SHARE * buy or nbuys / len(per) > H_MAX_BUYS_PER_BUYER:
            return
        sizes = sorted(per.values())
        if buy / len(per) > H_MAX_RETAIL_AVG or sizes[len(sizes) // 2] > 1.0:
            return
        self.alarm_done.add(mint)
        self._pruefen(ts, mint, mcap, len(per), buy, sell, alarm=True)

    def _pruefen(self, ts, mint, mcap, buyers60, buy60, sell60, alarm=False):
        """Coin einzeln anschauen: Steckbrief schreiben, dann entscheiden."""
        c = self.coin.get(mint)
        day = utc(ts)[:10]
        if mint not in self.names:
            nm = fetch_name(mint)
            if nm:
                self.names[mint] = nm
        sb = {"zeit": utc(ts), "mint": mint, "name": self.names.get(mint, ("", ""))[0],
              "symbol": self.names.get(mint, ("", ""))[1], "alter_s": round(ts - self.first_seen.get(mint, ts)),
              "mc_dollar": round(mcap * SOL_CHF / 0.81), "kaeufer_60s": buyers60, "kauf_sol_60s": round(buy60, 1),
              "verkauf_sol_60s": round(sell60, 1)}
        gruende = []
        if c is None:
            gruende.append("Launch nicht gesehen")
        else:
            holders = {w: v for w, v in c["bal"].items() if v > 1}
            top = sorted(holders.values(), reverse=True)
            bundle = [w for w, t in c["first_buy"].items() if t - c["t0"] <= 2 and w != c["dev"]]
            sb.update({"dev_haelt_pct": round(holders.get(c["dev"], 0) / 1e7, 1), "bundle_wallets": len(bundle),
                       "top10_pct": round(sum(top[:10]) / 1e7, 1), "holder": len(holders),
                       "verkaeufer": len(c["sellers"]), "kaeufer_total": len(c["first_buy"])})
            if len(bundle) > A_MAX_BUNDLE: gruende.append(f"{len(bundle)} Bundle-Wallets")
            if len(c["sellers"]) > A_MAX_SELLERS: gruende.append(f"schon {len(c['sellers'])} Verkäufer")
            if sb["dev_haelt_pct"] > A_MAX_DEV_PCT: gruende.append(f"Dev hält {sb['dev_haelt_pct']} %")
            if sb["top10_pct"] > A_MAX_TOP10: gruende.append(f"Top 10 halten {sb['top10_pct']} %")
        # Meme-Check: nur Name und Symbol sind lesbar (Bild und Socials liegen auf Seiten, die von hier gesperrt sind)
        name, sym = sb["name"], sb["symbol"]
        letters = sum(ch.isalpha() for ch in name + sym)
        words = {w.lower() for w in (name + " " + sym).replace("$", " ").split() if len(w) >= 3}
        recent = [n for t, n in self.recent_names if t >= ts - 7200]
        sb["trend_treffer"] = sum(1 for n in recent if words & n)
        if name and letters < 3:
            gruende.append("Name ohne Sinn")
        if not alarm and not gruende and self.picked_day.get(day, 0) >= A_PER_DAY:
            gruende.append(f"schon {A_PER_DAY} Coins heute")
        if gruende:
            if not alarm:
                sb["entscheid"] = "abgelehnt: " + ", ".join(gruende)
                self._write_report(sb)
            else:
                sb["entscheid"] = "abgelehnt: " + ", ".join(gruende)
                self._write_alarm_check(sb)
            return False
        # Letzter Schritt: verknüpfte Wallets (gleiche Geldquelle) unter den Top-10-Holdern suchen. Das dauert ein paar
        # Sekunden (Solana-RPC), läuft im Hintergrund; gekauft wird erst danach, zum dann aktuellen Kurs.
        holders = {w: v for w, v in c["bal"].items() if v > 1}
        top = sorted(holders.items(), key=lambda x: -x[1])[:10]
        sb["_top"] = dict(top); sb["_buyers"] = buyers60
        if alarm:
            sb["_alarm"] = True
        self.checks[mint] = (self.pool.submit(linked_wallets, top), sb, ts)
        return False

    def _write_alarm_check(self, sb):
        """Abgelehnte Alarm-Kandidaten (Coin erreichte 12-20k $ mit Hype, fiel aber durch die Prüfung)."""
        with open(os.path.join(self.dir, "alarm_abgelehnt.jsonl"), "a") as f:
            f.write(json.dumps({k: v for k, v in sb.items() if not k.startswith("_")}, ensure_ascii=False) + "\n")

    def _write_alert(self, sb):
        """Meldung für Amen: eine Zeile pro Coin in alerts.jsonl (wird beobachtet)."""
        a = {k: v for k, v in sb.items() if not k.startswith("_")}
        a["link"] = f"https://gmgn.ai/sol/token/{sb['mint']}"
        a["text"] = (f"{sb.get('name', '')} ({sb.get('symbol', '')}) MC ~{sb['mc_dollar']} $, Alter {sb['alter_s']} s, "
                     f"{sb['kaeufer_60s']} Käufer/60s, Kauf {sb['kauf_sol_60s']} / Verkauf {sb['verkauf_sol_60s']} SOL, "
                     f"Dev {sb.get('dev_haelt_pct')} %, Bundles {sb.get('bundle_wallets')}, Top10 {sb.get('top10_pct')} %, "
                     f"Holder {sb.get('holder')}, {sb.get('verknuepft')}")
        with open(os.path.join(self.dir, "alerts.jsonl"), "a") as f:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")

    def _write_report(self, sb):
        path = os.path.join(self.dir, "pruefberichte.csv")
        cols = ["zeit", "mint", "name", "symbol", "alter_s", "mc_dollar", "kaeufer_60s", "kauf_sol_60s", "verkauf_sol_60s",
                "dev_haelt_pct", "bundle_wallets", "top10_pct", "holder", "verkaeufer", "kaeufer_total", "trend_treffer",
                "verknuepft", "entscheid"]
        new = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.DictWriter(f, cols, extrasaction="ignore")
            if new: w.writeheader()
            w.writerow(sb)

    def poll_checks(self, now):
        for mint, (fut, sb, ts) in list(self.checks.items()):
            if not fut.done() and now - ts < 60:
                continue
            del self.checks[mint]
            try:
                res = fut.result(timeout=0)
            except Exception:
                res = None
            day = utc(now)[:10]
            if res is None:
                sb["verknuepft"] = "Prüfung fehlgeschlagen"
                ok = False
            else:
                size, pct, n_checked, pairs = res
                sb["verknuepft"] = f"grösste Gruppe {size} Wallets mit {pct:.1f} %, {pairs} verknüpfte Paare/Gruppen (von {n_checked} geprüft)"
                ok = not (size >= A_LINK_WALLETS or (size >= 2 and pct >= A_LINK_PCT) or pairs >= A_MAX_PAIRS)
            if sb.get("_alarm"):
                if ok:
                    self._write_alert(sb)
                else:
                    sb["entscheid"] = "abgelehnt: verknüpfte Wallets / Prüfung fehlgeschlagen"
                    self._write_alarm_check(sb)
                continue
            if ok and self.picked_day.get(day, 0) >= A_PER_DAY:
                ok = False; sb["entscheid"] = f"abgelehnt: schon {A_PER_DAY} Coins heute"
            elif ok:
                sb["entscheid"] = "GEKAUFT"
            else:
                sb.setdefault("entscheid", "abgelehnt: verknüpfte Wallets (eine Person mit mehreren Wallets)")
            self._write_report(sb)
            if not ok or f"ausgesucht|{mint}" in self.open:
                continue
            self.picked_day[day] = self.picked_day.get(day, 0) + 1
            self.signals += 1
            self.pending.append({"key": f"ausgesucht|{mint}", "variante": "ausgesucht", "mint": mint, "wallet": "",
                                 "quelle": "hype", "side": "buy", "signal_ts": ts, "due": now + LAG_S,
                                 "filter": f"{sb.get('name', '')} | MC {sb['mc_dollar']} $ | Top10 {sb.get('top10_pct')} % | {sb['verknuepft']}",
                                 "einsatz_chf": TRADE_CHF, "top_holders": sb.get("_top", {}),
                                 "buyers_entry": sb.get("_buyers", 0)})

    def _hype_exits(self, ts, mint, px, wallet="", is_buy=True, tok=0.0):
        for v in HYPE:
            if v == "ausgesucht":
                self._warn_sell(ts, mint, px, wallet, is_buy, tok)
            self._hype_exit(ts, mint, px, v)

    def _warn_sell(self, ts, mint, px, wallet, is_buy, tok):
        """Bei Unsicherheit schon vor dem Stop einen Teil (25 %) verkaufen. Der Bot entscheidet anhand von Warnzeichen."""
        key = f"ausgesucht|{mint}"
        pos = self.open.get(key)
        if not pos or pos.get("closing") or pos["entry_px"] <= 0 or pos.get("warn_n", 0) >= W_MAX:
            return
        if ts - pos.get("warn_ts", 0) < W_COOLDOWN or ts - pos["entry_ts"] < 10:
            return
        h = [e for e in self.hist.get(mint, ()) if e[0] >= ts - 30]
        buy = sum(e[3] for e in h if e[2]); sell = sum(e[3] for e in h if not e[2])
        buyers60 = len({e[1] for e in self.hist.get(mint, ()) if e[2]})
        peak = max(pos.get("peak", pos["entry_px"]), px)
        top = pos.get("top_holders", {})
        warn = None
        if not is_buy and wallet in top and tok >= 0.5 * top[wallet]:
            warn = "grosser Holder verkauft"
        elif sell >= 1.0 and sell > W_SELL_RATIO * buy:
            warn = "Verkäufe überwiegen (30 s)"
        elif px <= peak * (1 - W_DROP) and px > pos["entry_px"] * (1 - H_STOP):
            warn = f"{W_DROP * 100:.0f} % unter dem Hoch"
        elif pos.get("buyers_entry") and buyers60 < 0.5 * pos["buyers_entry"] and ts - pos["entry_ts"] > 60:
            warn = "Käufer werden weniger"
        if warn:
            pos["warn_n"] = pos.get("warn_n", 0) + 1; pos["warn_ts"] = ts
            self.pending.append({"key": key, "variante": "ausgesucht", "mint": mint, "side": "sell",
                                 "grund": f"Warnung: {warn} (25 % verkauft)", "due": ts + LAG_S, "frac": W_FRAC})

    def _hype_exit(self, ts, mint, px, v):
        key = f"{v}|{mint}"
        pos = self.open.get(key)
        if not pos or pos.get("closing") or pos["entry_px"] <= 0:
            return
        pos["peak"] = max(pos.get("peak", pos["entry_px"]), px)
        m = px / pos["entry_px"]
        done = pos.setdefault("tp_done", 0)
        sell = None
        if mint in self.dev_sold:
            sell = ("Dev verkauft", None)
        elif done < len(H_TPS) and m >= H_TPS[done][0]:
            pos["tp_done"] = done + 1
            sell = (f"Teilverkauf bei {H_TPS[done][0]:.0f}x", H_TPS[done][1])
        elif done == 0 and m <= 1 - H_STOP:
            sell = ("Stop -35 %", None)
        elif done > 0 and (px <= pos["peak"] * (1 - H_TRAIL) or m <= 1.0):
            sell = ("Rest: 40 % unter Hoch" if m > 1.0 else "Rest: zurück auf Einstieg", None)
        if sell:
            grund, frac = sell
            if frac is None:
                pos["closing"] = True
            self.pending.append({"key": key, "variante": v, "mint": mint, "side": "sell",
                                 "grund": grund, "due": ts + LAG_S, "frac": frac})

    def _own_exits(self, ts, mint, px):
        for v in VARIANTS:
            if v in COPY_EXIT or v in HYPE:
                continue
            key = f"{v}|{mint}"
            pos = self.open.get(key)
            if not pos or pos.get("closing") or pos["entry_px"] <= 0:
                continue
            pos["peak"] = max(pos.get("peak", pos["entry_px"]), px)
            r = px / pos["entry_px"] - 1
            peak_r = pos["peak"] / pos["entry_px"] - 1
            h = self.hist.get(mint, ())
            buy = sum(x for _, _, b, x in h if b); sell = sum(x for _, _, b, x in h if not b)
            grund = None
            if r <= -STOP:
                grund = "Stop -30 %"
            elif peak_r >= TRAIL_START and px <= pos["peak"] * (1 - TRAIL):
                grund = "Trailing 25 % vom Hoch"
            elif ts - pos["entry_ts"] > 120 and r < 0 and sell > 2 * buy and sell > 1:
                grund = "Hype vorbei (Verkäufe überwiegen)"
            if grund:
                pos["closing"] = True
                self.pending.append({"key": key, "variante": v, "mint": mint, "side": "sell", "grund": grund,
                                     "due": ts + LAG_S})

    def _fill(self, f, ts, px):
        if f["side"] == "buy":
            self.open[f["key"]] = {"variante": f["variante"], "mint": f["mint"], "wallet": f["wallet"],
                                   "quelle": f["quelle"], "signal_ts": f["signal_ts"], "entry_ts": ts,
                                   "entry_px": px, "filter": f.get("filter", ""),
                                   "einsatz_chf": f.get("einsatz_chf", TRADE_CHF)}
            for k in ("top_holders", "buyers_entry"):
                if k in f:
                    self.open[f["key"]][k] = f[k]
        else:
            pos = self.open.get(f["key"])
            if pos and f.get("frac"):
                frac = min(f["frac"], pos.get("rest", 1.0))
                pos["realized"] = pos.get("realized", 0.0) + frac * px
                pos["rest"] = pos.get("rest", 1.0) - frac
                pos.setdefault("teile", []).append(f["grund"])
                if pos["rest"] > 1e-9:
                    return
                px = pos["realized"] / 1.0
            elif pos and pos.get("realized"):
                px = pos["realized"] + pos.get("rest", 1.0) * px      # Mischpreis aus Teilverkäufen + Rest
            grund = f["grund"] if not (pos and pos.get("teile")) else " + ".join(pos["teile"] + [f["grund"]])
            self._close(f["key"], ts, px, grund)

    def _close(self, key, ts, px, grund):
        pos = self.open.pop(key, None)
        if not pos or pos["entry_px"] <= 0:
            return
        gross = px / pos["entry_px"] - 1
        net = (1 + gross) * (1 - FEE_SIDE) ** 2 - 1
        self._write_trade({"variante": pos["variante"], "mint": pos["mint"], "wallet": pos["wallet"],
                           "quelle": pos["quelle"], "signal_ts": utc(pos["signal_ts"]),
                           "entry_ts": utc(pos["entry_ts"]), "entry_px": f"{pos['entry_px']:.6e}",
                           "exit_ts": utc(ts), "exit_px": f"{px:.6e}", "grund": grund,
                           "brutto_pct": f"{gross * 100:.2f}", "netto_pct": f"{net * 100:.2f}",
                           "netto_sol": f"{net * SIZE_SOL:.5f}", "filter": pos.get("filter", ""),
                           "einsatz_chf": f"{pos.get('einsatz_chf', TRADE_CHF):.0f}"})

    def tick(self, now):
        self.poll_checks(now)
        # wartende Fills ohne neuen Trade: zum letzten bekannten Preis ausführen
        still = []
        for f in self.pending:
            if now >= f["due"] + 2:
                lp = self.price.get(f["mint"])
                if lp:
                    self._fill(f, now, lp[1])
            else:
                still.append(f)
        self.pending = still
        for key, pos in list(self.open.items()):
            lp = self.price.get(pos["mint"])
            last_ts = lp[0] if lp else pos["entry_ts"]
            last_px = lp[1] if lp else pos["entry_px"]
            hold = H_MAX_HOLD if pos["variante"] in HYPE else MAX_HOLD_S
            if pos.get("realized"):
                last_px = pos["realized"] + pos.get("rest", 1.0) * last_px
            if now - pos["entry_ts"] > hold:
                self._close(key, now, last_px, "6 Std gehalten" if pos["variante"] in HYPE else "60 Min gehalten")
            elif now - max(last_ts, pos["entry_ts"]) > STALE_S:
                self._close(key, now, last_px, "keine Trades mehr")
        if now - self.last_refresh > REFRESH_S and now - self.started > REFRESH_S:
            self.refresh(now)

    def refresh(self, now):
        """Live-Smart-Money: beste Wallets der letzten 24 h (wie die Tracker)."""
        per = collections.defaultdict(list)
        for (w, m), (si, so, tk, ts) in list(self.pnl.items()):
            if ts < now - 86400:
                del self.pnl[(w, m)]
                continue
            if si <= 0 or self.first_buyer.get(m) == w:
                continue
            val = so + max(tk, 0) * self.price.get(m, (0, 0))[1] - si
            per[w].append(val)
        rows = []
        for w, vals in per.items():
            if 5 <= len(vals) <= 1000 and sum(v > 0 for v in vals) / len(vals) >= 0.5 and sum(vals) > 0:
                rows.append((sum(vals), w))
        rows.sort(reverse=True)
        self.live_smart = {w for _, w in rows[:LIVE_TOP]}
        self.last_refresh = now
        print(f"[smart] Live-Liste neu: {len(self.live_smart)} Wallets (aus {len(per)} aktiven)", flush=True)

    # ---------- Status ----------
    def write_status(self, now):
        rows = []
        try:
            rows = [r for r in csv.DictReader(open(os.path.join(self.dir, "trades.csv")))
                    if r.get("variante") in VARIANTS and r.get("exit_ts") and r.get("netto_pct")]
        except (OSError, csv.Error):
            pass
        days = sorted({r["exit_ts"][:10] for r in rows} | set(self.uptime))
        out = ["# Live-Paper-Test: Smart-Wallets kopieren", "",
               "Kein echtes Geld. Regel: Smart-Wallet kauft -> wir kaufen sofort, sie verkauft -> wir verkaufen sofort. "
               f"Einsatz {SIZE_SOL} SOL pro Trade, Kosten {FEE_SIDE * 100:.2f} % pro Seite "
               "(pump.fun-Gebühr, Tip/Priority, Slippage).", "",
               f"Start: {utc(self.started)} UTC. Stand: {utc(now)} UTC. "
               f"Smart-Wallets: {len(self.seed)} aus der Start-Liste + {len(self.live_smart)} live gelernt.", "",
               "**naechster_block** = realistisch (Fill im ersten Trade 0,4 s nach dem Signal). "
               "**sofort** = schneller geht es nicht (Preis direkt nach dem Trade der Wallet). "
               "Beide verkaufen, sobald die Wallet verkauft.", "",
               "**halten** = kauft mit wie naechster_block, verkauft aber NICHT mit der Wallet, sondern selbst: "
               "Stop -30 %, ab +30 % raus bei 25 % unter dem Hoch, raus wenn der Hype vorbei ist (Verkäufe > 2x Käufe "
               "in 60 s und im Minus), spätestens nach 60 Min.", "",
               "**filter_halten** = wie halten, kauft aber nur, wenn der Coin passt: höchstens 30 Min alt, in den letzten "
               "60 s mind. 10 Käufer und 3 SOL Kaufvolumen, 1,5x mehr Kauf als Verkauf, Market Cap 30–400 SOL, "
               "und mind. 2 Smart-Wallets in 5 Min gekauft. Starkes Signal (mind. 3 Smart-Wallets und 20 Käufer in 60 s): "
               "140 CHF statt 70 CHF Einsatz.", "",
               "**hype_frisch** (Amens Strategie, ohne Smart-Wallets, seit 23.11. 23:00 CH): Coin höchstens 15 Min alt, "
               "Market Cap ~4'000-7'000 $ (bis ~10'000 $, wenn höchstens 5 Min alt), echter Hype in den letzten 60 s: "
               "mind. 15 verschiedene Käufer, mind. 5 SOL Kauf, doppelt so viel Kauf wie Verkauf, kein Käufer über 25 % "
               "(gegen Bundles), höchstens 2 Käufe pro Wallet (gegen Wash-Trading), Dev hat nicht verkauft. "
               "Ausstieg: bei 2x und 4x je ein Drittel verkaufen, Rest raus bei 40 % unter dem Hoch oder zurück auf Einstieg; "
               "vorher Stop -35 %; Dev verkauft = alles raus; spätestens nach 6 Std. Wechselt der Coin auf PumpSwap, "
               "sieht der Bot keine Kurse mehr und schliesst nach 30 Min zum letzten Kurs.", "",
               "**hype_echt** (seit 23.11. 23:45 CH): wie hype_frisch, aber gegen Launch-Bundles: frühestens 90 s nach "
               "dem Launch, Käufe der ersten 5 s zählen nicht, Käufe verteilt auf mind. 15 verschiedene Sekunden, "
               "und mind. 8 Käufer in den letzten 20 s.", "",
               "**ausgesucht** (seit 24.11. CH): jeder Kandidat von hype_frisch wird einzeln angeschaut und bekommt einen "
               "Steckbrief in pruefberichte.csv (Dev-Anteil, Bundle-Wallets, Top-10-Holder, Verkäufer, Holder). Gekauft wird nur, "
               "wenn keine Bundle-Wallets, höchstens 2 Verkäufer, Dev höchstens 5 %, Top 10 höchstens 45 %, der Name Sinn macht "
               "(Meme-Check: Name bekannt, mind. 3 Buchstaben; trend_treffer = wie viele Launches der letzten 2 Std dasselbe Wort "
               "im Namen haben). Zum Schluss werden die Top-10-Holder auf verknüpfte Wallets geprüft (wer hat sie mit SOL "
               "aufgeladen?): 3 oder mehr Wallets mit derselben Geldquelle, oder 2 mit zusammen mind. 8 %, gelten als eine Person "
               "mit Bots = kein Kauf. Höchstens 50 Coins pro Tag. Bei Unsicherheit verkauft ausgesucht schon vor dem Stop 25 % "
               "(höchstens 2-mal, mind. 60 s Abstand): wenn ein Top-10-Holder die Hälfte verkauft, in 30 s 1,5x mehr verkauft als "
               "gekauft wird, der Kurs 20 % unter dem Hoch liegt, oder nur noch halb so viele Käufer wie beim Einstieg da sind.", "",
               "Die Smart-Copy-Varianten (die ersten vier) machen seit 23.11. 23:00 (CH) keine neuen Trades mehr, "
               "weil sie nach Tausenden Trades klar im Minus sind.", ""]
        for v in VARIANTS:
            out += [f"## {v}", "", "| Tag (UTC) | Bot lief | Trades | Treffer netto | Ø brutto | Ø netto | Summe netto |",
                    "|---|---|---|---|---|---|---|"]
            allr = [r for r in rows if r["variante"] == v]
            for d in days + ["Gesamt"]:
                rr = allr if d == "Gesamt" else [r for r in allr if r["exit_ts"].startswith(d)]
                up = sum(self.uptime.values()) if d == "Gesamt" else self.uptime.get(d, 0)
                if rr:
                    g = [float(r["brutto_pct"]) for r in rr]
                    n = [float(r["netto_pct"]) for r in rr]
                    s = sum(float(r["netto_sol"]) for r in rr)
                    out.append(f"| {d} | {up / 3600:.1f} h | {len(rr)} | {sum(x > 0 for x in n) / len(n) * 100:.0f} % | "
                               f"{sum(g) / len(g):+.1f} % | {sum(n) / len(n):+.1f} % | {s:+.3f} SOL |")
                else:
                    out.append(f"| {d} | {up / 3600:.1f} h | 0 | – | – | – | – |")
            out.append("")
        out += [f"## Mit {TRADE_CHF:.0f} CHF pro Trade", "",
                f"{TRADE_CHF:.0f} CHF = etwa {TRADE_SOL:.2f} SOL. Bei dieser Grösse verschiebt unser eigener Kauf und Verkauf den Kurs auf der "
                "pump.fun-Kurve. Das ist hier genau eingerechnet (Kurvenformel), dazu 1,75 % Gebühr und Tip pro Seite.", "",
                "| Variante | Trades | Treffer | Ø pro Trade | Gewinn/Verlust | höchstens gleichzeitig offen |", "|---|---|---|---|---|---|"]
        for v in VARIANTS:
            rr = [r for r in rows if r["variante"] == v]
            if not rr:
                out.append(f"| {v} | 0 | – | – | – | – |"); continue
            stakes = [float(r.get("einsatz_chf") or TRADE_CHF) for r in rr]
            rets = [ret_70chf(float(r["entry_px"]), float(r["exit_px"]), st / SOL_CHF) for r, st in zip(rr, stakes)]
            chf = sum(x * st for x, st in zip(rets, stakes))
            big = sum(1 for st in stakes if st > TRADE_CHF)
            out.append(f"| {v} | {len(rr)}{f' ({big} mit {STRONG_CHF:.0f} CHF)' if big else ''} | {sum(x > 0 for x in rets) / len(rets) * 100:.0f} % | "
                       f"{sum(rets) / len(rets) * 100:+.1f} % | {chf:+.2f} CHF | {max_open(rr)} |")
        out.append("")
        opn = [p for p in self.open.values()]
        out.append(f"Offen: {len(opn)} Positionen. Trades gesehen in diesem Lauf: {self.trades_seen}, Signale: {self.signals}.")
        tmp = os.path.join(self.dir, "STATUS.md.tmp")
        open(tmp, "w").write("\n".join(out) + "\n")
        os.replace(tmp, os.path.join(self.dir, "STATUS.md"))


def _rpc(method, params, rpc=None, timeout=8):
    rpc = rpc or (f"https://mainnet.helius-rpc.com/?api-key={os.environ['HELIUS_API_KEY']}" if os.environ.get("HELIUS_API_KEY") else "https://api.mainnet-beta.solana.com")
    import urllib.request
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(rpc, req, {"Content-Type": "application/json"}),
                                            timeout=timeout)).get("result")


def funder(wallet):
    """Wer hat diese Wallet zuerst mit SOL aufgeladen? (None = alte Wallet oder unbekannt)"""
    sigs = _rpc("getSignaturesForAddress", [wallet, {"limit": 1000}]) or []
    for _ in range(4):                       # bis 5000 Transaktionen zurück
        if len(sigs) % 1000 or not sigs:
            break
        more = _rpc("getSignaturesForAddress", [wallet, {"limit": 1000, "before": sigs[-1]["signature"]}]) or []
        if not more:
            break
        sigs += more
    if not sigs or len(sigs) >= 5000:
        return None
    tx = _rpc("getTransaction", [sigs[-1]["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}])
    if not tx:
        return None
    ins = list(tx["transaction"]["message"]["instructions"])
    for inner in (tx.get("meta") or {}).get("innerInstructions") or []:
        ins += inner["instructions"]
    for i in ins:
        p = i.get("parsed")
        if isinstance(p, dict) and p.get("type") in ("transfer", "createAccount", "transferWithSeed"):
            info = p.get("info", {})
            if info.get("destination") == wallet or info.get("newAccount") == wallet:
                return info.get("source")
    return None


def linked_wallets(top):
    """Top-Holder nach Geldquelle gruppieren. Antwort: (grösste Gruppe, deren Anteil in %, geprüfte Wallets)."""
    groups = collections.defaultdict(list); checked = 0
    for w, bal in top:
        try:
            f = funder(w)
        except Exception:
            f = None
        checked += 1
        if f:
            groups[f].append((w, bal))
        time.sleep(0.2)
    if not groups:
        return 1, 0.0, checked, 0
    best = max(groups.values(), key=lambda g: (len(g), sum(b for _, b in g)))
    pairs = sum(1 for g in groups.values() if len(g) >= 2)      # Gruppen mit 2+ Wallets (auch kleine 2er-Paare)
    return len(best), sum(b for _, b in best) / 1e7, checked, pairs


def fetch_name(mint, rpc="https://api.mainnet-beta.solana.com"):
    """Name und Symbol aus dem Token-2022-Metadaten des Mints (pump.fun-Coins), per Solana-RPC."""
    import urllib.request
    try:
        req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                          "params": [mint, {"encoding": "jsonParsed"}]}).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request(rpc, req, {"Content-Type": "application/json"}), timeout=4))
        for e in r["result"]["value"]["data"]["parsed"]["info"].get("extensions", []):
            if e.get("extension") == "tokenMetadata":
                return e["state"]["name"][:40], e["state"]["symbol"][:15]
    except Exception:
        return None
    return None


def decode_create_log(line):
    """pump.fun CreateEvent: Name, Symbol, Mint."""
    import base64, struct
    from bot.data.feed import b58encode
    try:
        d = base64.b64decode(line[len("Program data: "):]); o = 8; out = []
        for _ in range(3):
            n = struct.unpack_from("<I", d, o)[0]; o += 4
            out.append(d[o:o + n].decode("utf-8", "replace")); o += n
        return b58encode(d[o:o + 32]), out[0][:40], out[1][:15]
    except Exception:
        return None


def ret_70chf(entry_px, exit_px, size_sol=None):
    """Rendite eines Trades mit TRADE_SOL Einsatz, inkl. eigener Kursbewegung auf der Kurve."""
    size_sol = size_sol or TRADE_SOL
    vs = (CURVE_K * entry_px) ** 0.5; vt = CURVE_K / vs
    tokens = vt - CURVE_K / (vs + size_sol * (1 - FEE_70))
    # Kurve beim Ausstieg = beobachteter Stand plus unser eigener Kauf, der noch drin steckt
    vs2 = (CURVE_K * exit_px) ** 0.5 + size_sol * (1 - FEE_70); vt2 = CURVE_K / vs2
    sol_out = (vs2 - CURVE_K / (vt2 + tokens)) * (1 - FEE_70)
    return sol_out / size_sol - 1


def max_open(rows):
    ev = sorted([(r["entry_ts"], 1) for r in rows] + [(r["exit_ts"], -1) for r in rows], key=lambda x: (x[0], x[1]))
    cur = best = 0
    for _, d in ev:
        cur += d; best = max(best, cur)
    return best


async def run(state_dir, seed_file, hours, rpc_ws):
    import websockets
    bot = SmartCopy(state_dir, seed_file)
    end = time.time() + hours * 3600
    sub = {"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
           "params": [{"mentions": [PUMP_PROGRAM]}, {"commitment": "processed"}]}
    recent: dict = {}
    last_tick = last_status = last_up = time.time()
    print(f"[start] {len(bot.smart)} Smart-Wallets, {len(bot.open)} offene Positionen aus dem letzten Lauf", flush=True)
    while time.time() < end:
        try:
            async with websockets.connect(rpc_ws, ping_interval=20, max_size=2 ** 24) as ws:
                await ws.send(json.dumps(sub))
                print(f"[feed] verbunden {utc(time.time())}", flush=True)
                last_up = time.time()
                while time.time() < end:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                    except asyncio.TimeoutError:
                        raw = None
                    now = time.time()
                    if raw:
                        val = json.loads(raw).get("params", {}).get("result", {}).get("value", {})
                        if val and not val.get("err"):
                            for line in val.get("logs", []):
                                if line.startswith("Program data: G3KpTd7rY3Y"):
                                    nm = decode_create_log(line)
                                    if nm:
                                        bot.names[nm[0]] = nm[1:]
                                        bot.recent_names.append((now, {w.lower() for w in (nm[1] + " " + nm[2]).replace("$", " ").split() if len(w) >= 3}))
                                        while bot.recent_names and bot.recent_names[0][0] < now - 7200:
                                            bot.recent_names.popleft()
                                        if len(bot.names) > 200000:
                                            bot.names = dict(list(bot.names.items())[-100000:])
                                    continue
                                ev = decode_trade_log(line, now)
                                if not ev:
                                    continue
                                k = (ev.kind, ev.mint, ev.trader, round(ev.sol_amount, 9), round(ev.token_amount, 6))
                                if now - recent.get(k, 0) < 3:
                                    continue
                                recent[k] = now
                                bot.on_trade(now, ev.mint, ev.trader, ev.kind == "buy", ev.sol_amount,
                                             ev.token_amount, ev.mcap_sol)
                    if now - last_tick >= 1:
                        bot.tick(now)
                        day = utc(now)[:10]
                        bot.uptime[day] = bot.uptime.get(day, 0) + (now - last_up)
                        last_up = now
                        last_tick = now
                        if len(recent) > 200000:
                            recent = {k: t for k, t in recent.items() if t > now - 10}
                        if len(bot.price) > 300000:
                            cut = sorted(t for t, _ in bot.price.values())[len(bot.price) // 2]
                            bot.price = {m: v for m, v in bot.price.items() if v[0] >= cut or any(p["mint"] == m for p in bot.open.values())}
                            bot.first_buyer = {m: w for m, w in bot.first_buyer.items() if m in bot.price}
                            bot.first_seen = {m: t for m, t in bot.first_seen.items() if m in bot.price}
                            bot.hist = {m: h for m, h in bot.hist.items() if m in bot.price}
                            bot.smart_buys = {m: d for m, d in bot.smart_buys.items() if m in bot.price}
                    if now - last_status >= 60:
                        bot.save()
                        bot.write_status(now)
                        print(f"[status] {utc(now)} Trades {bot.trades_seen}, Signale {bot.signals}, offen {len(bot.open)}", flush=True)
                        last_status = now
        except (OSError, ValueError, websockets.WebSocketException) as e:
            print(f"[feed] getrennt ({e}), neuer Versuch in 5 s", flush=True)
            await asyncio.sleep(5)
    bot.save()
    bot.write_status(time.time())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", required=True)
    ap.add_argument("--seed", default=os.path.join(os.path.dirname(__file__), "smart_wallets.json"))
    ap.add_argument("--hours", type=float, default=168)
    ap.add_argument("--rpc-ws", default=os.environ.get("SOLANA_WS_URL", "wss://api.mainnet-beta.solana.com"))
    a = ap.parse_args()
    asyncio.run(run(a.state_dir, a.seed, a.hours, a.rpc_ws))


if __name__ == "__main__":
    main()
