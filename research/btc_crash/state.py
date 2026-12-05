import json, math, statistics as st, time, sys
d = json.load(open(sys.argv[1]))
now = time.time()
done = [k for k in d if k[6] / 1000 < now]          # nur abgeschlossene Tage
C = [float(k[4]) for k in done]; H = [float(k[2]) for k in done]; L = [float(k[3]) for k in done]
T = [time.strftime('%d.%m.%Y', time.gmtime(k[0] / 1000)) for k in done]
live = float(d[-1][4])
print("letzter abgeschlossener Tag:", T[-1], "Schluss", C[-1], "| laufender Tag", time.strftime('%d.%m', time.gmtime(d[-1][0]/1000)), "aktuell", live)
ath_i = max(range(len(H)), key=lambda i: H[i])
print(f"Allzeithoch (Tageshoch) {H[ath_i]:.0f} am {T[ath_i]}, Abstand jetzt {100*(live/H[ath_i]-1):+.1f} %")
sma = lambda n, i=len(C)-1: sum(C[i-n+1:i+1]) / n
print(f"SMA50 {sma(50):.0f} (Abstand {100*(live/sma(50)-1):+.1f} %), SMA200 {sma(200):.0f} (Abstand {100*(live/sma(200)-1):+.1f} %)")
hi20 = max(C[-20:]); lo10 = min(C[-10:])
print(f"höchster Schluss der letzten 20 Tage {hi20:.0f} (+{100*(hi20/live-1):.1f} % von hier), tiefster Schluss 10 Tage {lo10:.0f}")
# Wo liegt der SMA50 in 7/14/30 Tagen, wenn der Kurs auf dem aktuellen Niveau bleibt?
for k in (7, 14, 30):
    fut = C + [live] * k
    print(f"  SMA50 in {k} Tagen bei gleichbleibendem Kurs: {sum(fut[-50:])/50:.0f}")
# Volatilität
r = [math.log(C[i] / C[i-1]) for i in range(1, len(C))]
def vol(n, end=len(r)):
    return st.pstdev(r[end-n:end]) * math.sqrt(365) * 100
print(f"Schwankung (annualisiert): 7 Tage {vol(7):.0f} %, 30 Tage {vol(30):.0f} %, 365 Tage {vol(365):.0f} %")
# Perzentil der 7-Tage-Vola vor dem Crash (bis 02.12.)
i02 = T.index('02.12.2026')
v7_pre = vol(14, i02)
hist = [vol(14, e) for e in range(400, i02)]
print(f"14-Tage-Schwankung bis 02.12.: {v7_pre:.0f} %, Rang im letzten Jahr: {100*sum(h < v7_pre for h in hist[-365:])/365:.0f}. Perzentil")
rng = [(H[i]-L[i])/C[i-1]*100 for i in range(1, len(C))]
print(f"Tagesspanne Median letzte 365 Tage {st.median(rng[-365:]):.1f} %, letzte 3 Tage {[round(x,1) for x in rng[-3:]]}")
vols = [float(k[5]) for k in done]
print(f"Volumen Median 30 Tage vor dem Crash {st.median(vols[i02-30:i02]):.0f} BTC, letzte Tage {[round(v) for v in vols[-3:]]}")
