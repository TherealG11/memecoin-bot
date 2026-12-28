# Trader-Depot (Paper, kein echtes Geld)

Stand: Tagesschluss 27.12.2026 (UTC). Startgeld 100 $, Kosten 0,15 % je Kauf oder Verkauf.

**Wert: 98.08 $ (-1.92 %)**, davon 0.00 $ in Coins und 98.08 $ in USDT.

Hier handelt Claude wie ein Trader: mit Einschätzung der Lage, Einstieg in Teilen, festem Stopp und Gewinnmitnahmen. Jeder Plan wird vor dem Handel festgehalten und danach aus den Tageskursen nachgespielt. Die Trendregeln laufen getrennt und unverändert weiter (TREND_STATUS.md).

| Plan | Status | Position | Ergebnis | Stopp |
|---|---|---|---|---|
| btc-nach-crash | geschlossen am 15.12.2026 | 0.00 $ in BTC | -1.92 $ | – |
| btc-an-der-unterstuetzung | wartet auf Einstieg | 0.00 $ in BTC | +0.00 $ | – |

## Plan btc-nach-crash (BTC)

Festgelegt am 2026-12-14 09:30:00 UTC, vor dem ersten Kauf.

Begründung: Nach dem Crash vom 3. bis 5.12. (rund -30 % in drei Tagen, achtfaches Volumen, Zwangsliquidationen in Milliardenhöhe) sieht es nach Kapitulation aus. Das Tief bei 40.833 $ hält seit neun Tagen, Schwankung und Volumen sind wieder normal, die BTC-ETFs hatten in der Woche bis 11.12. erstmals nach sechs Wochen wieder Zuflüsse, und der Fear-&-Greed-Index steht bei 6 (extreme Angst). Dagegen spricht, dass der Sprung über 50.000 $ am 9.12. sofort abverkauft wurde und BTC weit unter dem 50- und 200-Tage-Durchschnitt liegt. Deshalb jetzt nur ein Drittel, ein enger Stopp unter der Spanne nach dem Crash und Nachkäufe erst bei Bestätigung.

Regeln:
- Jetzt ein Drittel kaufen (33,33 $ bei 46.881 $).
- Zweites Drittel bei einem Tagesschluss über 51.100 $, dem Hoch nach dem Crash.
- Letztes Drittel bei einem Tagesschluss über dem 50-Tage-Durchschnitt (wie die Trendregel).
- Stopp: Tagesschluss unter 44.900 $, dann alles verkaufen. Nach dem ersten Nachkauf rückt der Stopp auf 47.000 $.
- Gewinne: bei 55.000 $ ein Drittel des Bestands verkaufen, bei 59.000 $ die Hälfte des Rests.
- Den Rest verkaufen, sobald ein Tag unter dem tiefsten Schluss der 10 Tage davor schliesst.
- Sobald Gewinne mitgenommen wurden, wird nicht mehr nachgekauft.

Zum Vergleich: dieselben 100 $ beim Einstieg komplett in BTC gekauft und gehalten wären jetzt 104.97 $.

| Tag (UTC) | Aktion | Kurs | Betrag | Grund |
|---|---|---|---|---|
| 14.12.2026 | kauf | 46.881 $ | 33.33 $ | Einstieg |
| 15.12.2026 | verkauf | 44.306 $ | 31.45 $ | Stopp |
## Plan btc-an-der-unterstuetzung (BTC)

Festgelegt am 2026-12-21 07:22:00 UTC, vor dem ersten Kauf.

Begründung: Der erste Plan wurde am 15.12. ausgestoppt. Danach fiel BTC bis 42.507 $ und stieg bis zum 19.12. wieder auf 47.077 $. Der Stopp lag gut 4 % unter dem Einstieg, BTC schwankt zurzeit aber um rund 5 % pro Tag. Er war also zu eng. Lage jetzt: Seit dem Crash pendelt BTC zwischen 40.833 $ und 51.100 $ und steht mit rund 45.950 $ in der Mitte. Das Tief vom 16.12. liegt über dem Crash-Tief, ein erstes höheres Tief, und zwischen 42.500 und 44.000 $ haben Käufer vom 15. bis 18.12. jeden Rückgang aufgefangen. Das Volumen sinkt, der Verkaufsdruck lässt nach. Dagegen spricht: Die Angst ist extrem (Fear-&-Greed-Index 5 am 9.12.), die US-BTC-ETFs haben 2026 bis Mitte Dezember 6,9 Mrd. $ abgezogen, und die Zone um 49.000 bis 51.000 $ wirkt als Widerstand. In der Mitte einer Spanne wird nicht gekauft. Deshalb eine Kauforder an der Unterstützung, ein Stopp unter dem Crash-Tief, wo die Idee eines Bodens falsch wäre, und Nachkäufe erst über dem Hoch der letzten Woche.

Regeln:
- Kauforder für ein Drittel (32,69 $) bei 43.500 $, gültig vom 22.12.2026 bis 31.01.2027. Wird sie bis dahin nicht ausgeführt, verfällt der Plan ohne Kauf.
- Zweites Drittel bei einem Tagesschluss über 48.000 $, über dem 20-Tage-Durchschnitt und dem Hoch der letzten Woche.
- Letztes Drittel bei einem Tagesschluss über dem 50-Tage-Durchschnitt (wie die Trendregel).
- Stopp: Tagesschluss unter 40.800 $, knapp unter dem Crash-Tief, dann alles verkaufen. Das kostet beim ersten Drittel etwa 2 $. Nach dem ersten Nachkauf rückt der Stopp auf 44.000 $.
- Gewinne: bei 51.000 $, dem Hoch nach dem Crash, ein Drittel des Bestands verkaufen, bei 55.000 $ die Hälfte des Rests.
- Den Rest verkaufen, sobald ein Tag unter dem tiefsten Schluss der 10 Tage davor schliesst.
- Sobald Gewinne mitgenommen wurden, wird nicht mehr nachgekauft. Am Kauftag gilt nur der Stopp.

Noch kein Kauf.
