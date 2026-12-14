# Trader-Depot (Paper, kein echtes Geld)

Stand: Einstieg, noch kein abgeschlossener Tag seit dem Kauf (bewertet zum Einstiegskurs). Startgeld 100 $, Kosten 0,15 % je Kauf oder Verkauf.

**Wert: 99.95 $ (-0.05 %)**, davon 33.28 $ in Coins und 66.67 $ in USDT.

Hier handelt Claude wie ein Trader: mit Einschätzung der Lage, Einstieg in Teilen, festem Stopp und Gewinnmitnahmen. Jeder Plan wird vor dem Handel festgehalten und danach aus den Tageskursen nachgespielt. Die Trendregeln laufen getrennt und unverändert weiter (TREND_STATUS.md).

| Plan | Status | Position | Ergebnis | Stopp |
|---|---|---|---|---|
| btc-nach-crash | offen | 33.28 $ in BTC | -0.05 $ | Schluss unter 44.900 $ |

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

Zum Vergleich: dieselben 100 $ beim Einstieg komplett in BTC gekauft und gehalten wären jetzt 99.85 $.

| Tag (UTC) | Aktion | Kurs | Betrag | Grund |
|---|---|---|---|---|
| 14.12.2026 | kauf | 46.881 $ | 33.33 $ | Einstieg |
