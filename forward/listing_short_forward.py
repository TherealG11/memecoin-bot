#!/usr/bin/env python3
"""Vorwärtstest im Paper-Modus: neu gelistete Binance-Perps shorten, mit BTC long abgesichert.

Es wird kein echtes Geld bewegt, kein Konto und kein API-Schlüssel benutzt. Das Skript liest nur
öffentliche Kursdateien von data.binance.vision und rechnet die Regel seit dem Start lückenlos nach.
Welche Perps es schon vor dem Start gab, ist in perps_bekannt.json festgelegt (21.11.2026). Deshalb
ist das ein echter Vorwärtstest, egal wann das Skript läuft.

Regel (identisch zum Backtest in reports/neue_perps_short_2026-11-20.md):
  Neuer USDT-Perp an Tag L (erste Kerze an Tag L, UTC).
  Short zum Schluss von Tag L (= 00:00 UTC von Tag L+1), gleichzeitig gleich viel BTCUSDT long.
  Stop: Stundenhoch >= Einstieg * 1,5 -> raus zum Stop-Kurs (oder zur schlechteren Eröffnung) plus 0,2 %.
  Sonst raus nach 14 Tagen (Schluss der letzten Stunde).
  Kosten 0,1 % pro Seite und Bein (Gebühr plus Slippage). Funding wird eingerechnet, sobald
  Binance die Monatsdatei veröffentlicht hat (Anfang des Folgemonats), vorher zählt es als 0.
  Fehlt bei Binance die Tagesdatei des ersten Handelstags, ist der Einstieg vorläufig einen Tag zu spät.
  Sobald die Monatsdatei erscheint, wird der Trade automatisch mit dem richtigen Tag neu gerechnet.
  Neue Einstiege vom 22.11.2026 bis 07.02.2027, damit am 21.02.2027 alle Trades abgeschlossen sind. Paper-Einsatz 200 $ pro Bein.

Variante "einzeln": dieselbe Regel, aber ein neuer Trade wird nur eröffnet, wenn gerade keiner offen ist.

Aufruf: python3 forward/listing_short_forward.py [--state-dir DIR]
"""
import argparse, csv, datetime as dt, io, json, os, re, time, urllib.error, urllib.request, zipfile

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
H, D = 3600_000, 86400_000
START = 1795305600000      # 22.11.2026 00:00 UTC, frühester Einstieg
END = 1801958400000        # 07.02.2027 00:00 UTC, letzter Einstieg (alle Trades sind bis 21.02.2027 zu)
FIRST_LISTING_DAY = START - D
P = dict(hold_days=14, stop=0.5, stop_slip=0.002, fee=0.001, stake=200.0)
HERE = os.path.dirname(os.path.abspath(__file__))


def ts_date(t):
    return dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc)


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"nicht erreichbar: {url}")


def s3_list(prefix, delimiter=True):
    """Alle Keys (oder Unterordner) unter einem Präfix."""
    out, marker = [], ""
    while True:
        u = f"{S3}?prefix={prefix}" + ("&delimiter=/" if delimiter else "") + (f"&marker={marker}" if marker else "")
        x = get(u).decode()
        tag = "Prefix" if delimiter else "Key"
        found = re.findall(rf"<{tag}>([^<]+)</{tag}>", x)
        out += [f for f in found if f != prefix]
        m = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        trunc = "<IsTruncated>true</IsTruncated>" in x
        if not trunc:
            return out
        marker = m.group(1) if m else found[-1]


def csv_rows(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    text = z.read(z.namelist()[0]).decode()
    return [r for r in text.splitlines() if r[:1].isdigit()]


def ms(t):
    return t // 1000 if t > 1e14 else t


def monthly_hours(sym, month, cache):
    """Stundenkerzen eines ganzen Monats (erscheint erst Anfang des Folgemonats), sonst None."""
    key = f"{sym}-1h-{month}"
    if key not in cache:
        blob = get(f"{S3}/data/futures/um/monthly/klines/{sym}/1h/{key}.zip")
        if blob is None:
            return None
        cache[key] = [[ms(int(r.split(",")[0]))] + [float(x) for x in r.split(",")[1:5]] for r in csv_rows(blob)]
    return cache[key]


def hourly(sym, day0, days, cache):
    """Stundenkerzen (ts, o, h, l, c) für die Tage day0 .. day0+days-1, soweit veröffentlicht.
    Nimmt die Monatsdatei, wenn es sie schon gibt, sonst die Tagesdateien."""
    out = []
    for k in range(days):
        t = day0 + k * D
        mon = monthly_hours(sym, ts_date(t).strftime("%Y-%m"), cache) if ts_date(t).strftime("%Y-%m") < ts_date(time.time() * 1000).strftime("%Y-%m") else None
        if mon:
            day = [h for h in mon if t <= h[0] < t + D]
            if day:
                out += day
                continue
        d = ts_date(t).strftime("%Y-%m-%d")
        key = f"{sym}-1h-{d}"
        if key not in cache:
            blob = get(f"{S3}/data/futures/um/daily/klines/{sym}/1h/{key}.zip")
            if blob is None:
                break                   # Tag noch nicht veröffentlicht
            cache[key] = [[ms(int(r.split(",")[0]))] + [float(x) for x in r.split(",")[1:5]] for r in csv_rows(blob)]
        out += cache[key]
    return sorted(out)


def funding(sym, t_from, t_to, cache):
    """Summe der Funding-Raten in (t_from, t_to]. None, wenn eine Monatsdatei noch fehlt."""
    total, d = 0.0, ts_date(t_from).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    while d <= ts_date(t_to):
        mo = d.strftime("%Y-%m")
        key = f"{sym}-fr-{mo}"
        if key not in cache:
            blob = get(f"{S3}/data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{mo}.zip")
            if blob is None:
                return None
            cache[key] = [[ms(int(r.split(",")[0])), float(r.split(",")[-1])] for r in csv_rows(blob)]
        total += sum(r for t, r in cache[key] if t_from < t <= t_to)
        d = (d + dt.timedelta(days=32)).replace(day=1)
    return total


def simulate(entry, t0, hours, p=P):
    """Reine Logik. entry = Schluss von Tag L, t0 = 00:00 von Tag L+1, hours = Stundenkerzen ab t0.
    Gibt (Ergebnis Short-Bein ohne Funding und Kosten, Ausstiegszeit, Grund, fertig?) zurück."""
    hs = [h for h in hours if t0 <= h[0] < t0 + p["hold_days"] * D]
    if not hs:
        return None
    for h in hs:
        if h[2] >= entry * (1 + p["stop"]):
            ex = max(entry * (1 + p["stop"]), h[1]) * (1 + p["stop_slip"])
            return -(ex / entry - 1), h[0] + H, "Stop +50 %", True
    last = hs[-1]
    done = last[0] + H >= t0 + p["hold_days"] * D
    return -(last[4] / entry - 1), last[0] + H, "14 Tage" if done else "offen", done


def find_new(known):
    syms = [s.rstrip("/").split("/")[-1] for s in s3_list("data/futures/um/daily/klines/")]
    return sorted(s for s in syms if s.endswith("USDT") and "_" not in s and "SETTLED" not in s and s not in known)


def listing_day(sym, cache):
    """Erster Handelstag. Binance lässt die Tagesdatei des ersten Tages manchmal weg. Dann ist der Tag
    vorläufig einen Tag zu spät und wird korrigiert, sobald die Monatsdatei erscheint."""
    keys = s3_list(f"data/futures/um/daily/klines/{sym}/1h/", delimiter=False)
    days = sorted(re.findall(r"-1h-(\d{4}-\d{2}-\d{2})\.zip$", k)[0] for k in keys if k.endswith(".zip"))
    if not days:
        return None, False
    first = int(dt.datetime.strptime(days[0], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    this_month = ts_date(time.time() * 1000).strftime("%Y-%m")
    for t in (first - D, first):
        mo = ts_date(t).strftime("%Y-%m")
        if mo < this_month:
            mon = monthly_hours(sym, mo, cache)
            if mon:
                return (min(h[0] for h in mon) // D) * D, True
    return first, False


def run(state_dir):
    os.makedirs(state_dir, exist_ok=True)
    cpath = os.path.join(state_dir, "cache.json")
    cache = json.load(open(cpath)) if os.path.exists(cpath) else {}
    known = set(json.load(open(os.path.join(HERE, "perps_bekannt.json")))["symbole"])
    now = int(time.time() * 1000)
    trades = []
    for sym in find_new(known):
        L, sure = cache.get("L:" + sym) or listing_day(sym, cache)
        if not L:
            continue
        if sure:
            cache["L:" + sym] = [L, True]
        t0 = L + D
        if L < FIRST_LISTING_DAY or t0 < START or t0 > END:
            continue
        day_l = hourly(sym, L, 1, cache)
        if not day_l:
            continue
        entry = day_l[-1][4]
        hs = hourly(sym, t0, P["hold_days"], cache)
        sim = simulate(entry, t0, hs)
        if not sim:
            trades.append(dict(coin=sym, gelistet=ts_date(L).strftime("%Y-%m-%d"), einstieg_zeit=ts_date(t0).strftime("%Y-%m-%d %H:%M"),
                               einstieg=entry, status="wartet auf Kurse"))
            continue
        short_r, t_exit, why, done = sim
        btc = hourly("BTCUSDT", t0, (t_exit - t0 + D - 1) // D, cache)
        b_in = next((h[1] for h in btc if h[0] == t0), None)
        b_out = next((h[4] for h in btc if h[0] + H == t_exit), None)
        if b_in is None or b_out is None:
            continue
        f = funding(sym, t0, t_exit, cache)
        fb = funding("BTCUSDT", t0, t_exit, cache)
        cost = 4 * P["fee"]
        total = short_r + (f or 0) + (b_out / b_in - 1) - (fb or 0) - cost
        trades.append(dict(coin=sym, gelistet=ts_date(L).strftime("%Y-%m-%d"), einstieg_zeit=ts_date(t0).strftime("%Y-%m-%d %H:%M"),
                           einstieg=entry, ausstieg_zeit=ts_date(t_exit).strftime("%Y-%m-%d %H:%M"), grund=why,
                           status="abgeschlossen" if done else "offen",
                           short_pct=round(short_r * 100, 2), btc_pct=round((b_out / b_in - 1) * 100, 2),
                           funding_pct=None if f is None or fb is None else round((f - fb) * 100, 3),
                           kosten_pct=round(cost * 100, 2), ergebnis_pct=round(total * 100, 2),
                           ergebnis_usd=round(total * P["stake"], 2)))
    json.dump(cache, open(cpath, "w"))
    trades.sort(key=lambda t: (t["einstieg_zeit"], t["coin"]))
    # Variante "einzeln": nur ein Trade gleichzeitig
    busy_until = ""
    for t in trades:
        t["einzeln"] = bool(t.get("ausstieg_zeit")) and t["einstieg_zeit"] >= busy_until
        if t["einzeln"]:
            busy_until = t["ausstieg_zeit"] if t["status"] == "abgeschlossen" else "9999"
    write(state_dir, trades, now)
    return trades


def summary(ts):
    done = [t for t in ts if t["status"] == "abgeschlossen"]
    if not done:
        return "noch keine abgeschlossenen Trades"
    r = [t["ergebnis_pct"] for t in done]
    w = sum(1 for x in r if x > 0)
    return (f"{len(done)} abgeschlossen, {w} Gewinner ({w / len(done):.0%}), im Mittel {sum(r) / len(r):+.2f} % pro Trade, "
            f"zusammen {sum(t['ergebnis_usd'] for t in done):+.2f} $ bei {P['stake']:.0f} $ pro Trade")


def write(state_dir, trades, now):
    cols = ["coin", "gelistet", "einstieg_zeit", "einstieg", "ausstieg_zeit", "grund", "status", "short_pct", "btc_pct",
            "funding_pct", "kosten_pct", "ergebnis_pct", "ergebnis_usd", "einzeln"]
    with open(os.path.join(state_dir, "trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        [w.writerow({c: t.get(c, "") for c in cols}) for t in trades]
    op = [t for t in trades if t["status"] == "offen"]
    lines = [
        "# Paper-Vorwärtstest: neue Perps shorten",
        "",
        "Kein echtes Geld. Regel und Daten: `forward/listing_short_forward.py`.",
        "",
        f"Stand: {ts_date(now).strftime('%d.%m.%Y %H:%M')} UTC. Einstiege vom 22.11.2026 bis 07.02.2027, Schlussauswertung am 22.02.2027.",
        "",
        f"- **Alle neuen Perps:** {summary(trades)}",
        f"- **Nur ein Trade gleichzeitig:** {summary([t for t in trades if t['einzeln']])}",
        f"- Offen: {len(op)}" + (" (" + ", ".join(f"{t['coin']} {t['ergebnis_pct']:+.1f} %" for t in op) + ")" if op else ""),
        "",
        "Erwartung aus dem Backtest: im Mittel etwa +3,5 % pro Trade, 61 % Gewinner, starke Schwankungen.",
        "Ein Urteil gibt es frühestens nach rund 50 abgeschlossenen Trades.",
        "",
        "| Coin | Einstieg (UTC) | Ausstieg | Grund | Ergebnis |",
        "|---|---|---|---|---|",
    ]
    for t in trades:
        lines.append(f"| {t['coin']} | {t['einstieg_zeit']} | {t.get('ausstieg_zeit', '')} | {t.get('grund', t['status'])} | "
                     + (f"{t['ergebnis_pct']:+.2f} %" if "ergebnis_pct" in t else "") + " |")
    open(os.path.join(state_dir, "STATUS.md"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", default=os.path.join(HERE, "listing_state"))
    a = ap.parse_args()
    ts = run(a.state_dir)
    print(open(os.path.join(a.state_dir, "STATUS.md")).read())
