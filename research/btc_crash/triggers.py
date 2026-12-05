"""Ab welchem Schlusskurs würden die Trendregeln BTC wieder kaufen, wenn der Kurs bis dahin bei P bleibt?"""
import json, sys, time
d = json.load(open(sys.argv[1])); P = float(sys.argv[2])
now = time.time()
done = [k for k in d if k[6] / 1000 < now]
C = [float(k[4]) for k in done]
t0 = done[-1][0] / 1000 + 86400            # laufender Tag (05.12.)
print(f"Annahme: BTC schliesst bis zum jeweiligen Tag jeden Tag bei {P:.0f} $")
print(f"{'Tag':8s} {'50-Tage-Regel kauft ab':>24s} {'Ausbruch 20/10 kauft ab':>25s} {'200-Tage-Regel kauft ab':>25s}")
for k in range(0, 80):
    day = t0 + k * 86400
    hist = C + [P] * k                      # Schlüsse vor diesem Tag
    s50 = sum(hist[-49:]) / 49              # c > (Summe 49 vorherige + c)/50  <=>  c > Mittel der 49 vorherigen
    s200 = sum(hist[-199:]) / 199
    dch = max(hist[-20:])
    lab = time.strftime('%d.%m.', time.gmtime(day))
    if k in (0, 7, 14, 21, 28, 35, 42, 49, 56, 63, 70, 77):
        print(f"{lab:8s} {s50:>18.0f} ({100*(s50/P-1):+3.0f}%) {dch:>19.0f} ({100*(dch/P-1):+3.0f}%) {s200:>19.0f} ({100*(s200/P-1):+3.0f}%)")
