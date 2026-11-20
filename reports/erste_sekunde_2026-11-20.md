# Paper-Test "In der ersten Sekunde rein, Sekunden später raus" (20.11.2026)

Alles hier ist Paper-Test. Es wurde kein echtes Geld bewegt und keine Transaktion gesendet.

## Kurzfassung

- **AntPositions macht das nicht.** In den letzten 30 Tagen hat er 166 Coins auf pump.fun gehandelt. Keinen davon hat er in den ersten 3 Blöcken gekauft. Meist kauft er rund eine Minute nach dem Launch, und auf der pump.fun-Kurve hat er dabei −50 SOL gemacht.
- **Das Geld in der ersten Sekunde verdienen der Dev und die Wallets, die im selben Block wie der Launch kaufen.** Das sind meist vorher abgesprochene Bundles des Devs. In diesen Block kommt man von aussen nicht hinein.
- **Schon einen Block später lohnt es sich nicht mehr.** Ein Block dauert inzwischen nur noch rund 0,2 Sekunden. Wer genau dann kauft, liegt vor Kosten bei etwa null und nach Kosten bei −3 bis −5 % pro Trade, mit grösseren Einsätzen bei −5 bis −9 %. Das gilt für jeden getesteten Ausstieg.
- Unser Datenstrom ist schnell genug, um 1 bis 3 Blöcke nach dem Launch zu kaufen. Das hilft aber nicht, weil schon Block +1 nach Kosten im Minus ist.

## 1. Wie früh kauft AntPositions?

Für seine 166 Käufe auf der pump.fun-Kurve in den letzten 30 Tagen habe ich den Block seines Kaufs mit dem Block des Launches verglichen:

| Abstand zum Launch | Käufe | Ergebnis |
|---|---|---|
| 0 bis 2 Blöcke (erste halbe Sekunde) | 0 | – |
| 3 bis 9 Blöcke | 3 | +1,1 SOL |
| 10 bis 49 Blöcke | 18 | −5,8 SOL |
| 50 bis 249 Blöcke | 59 | −24,4 SOL |
| 250 Blöcke und mehr | 86 | −20,4 SOL |

Im Median kauft er 282 Blöcke nach dem Launch, also rund eine Minute später, bei etwa dem Fünffachen des Startpreises. Über alle Börsen hat er in diesen 30 Tagen −55 SOL gemacht.

## 2. Der Live-Mitschnitt

- 20.11.2026, 11:10 bis 13:09 Uhr UTC, über den Helius-Datenstrom, nur eine kurze Unterbrechung
- 2.582 Launches und 162.907 Trades, jeweils mit Blocknummer, Empfangszeit und Reihenfolge
- gemessene Blockdauer: 0,215 Sekunden

**Wichtiger Datenfund:** Etwa zwei Drittel der neuen Coins (1.664 von 2.532) laufen auf einer anderen Kurvenart als der normalen SOL-Kurve. Ein Teil wird zum Beispiel in einem anderen Token statt in SOL gehandelt. Ihre Trade-Meldungen sehen aus wie normale, die Werte sind aber keine SOL-Beträge. Ausgewertet habe ich deshalb nur die **868 Launches auf der normalen SOL-Kurve**. Auch unsere früheren Mitschnitte enthielten solche Meldungen. Die Ergebnisse der früheren Sniper-Tests und der Sprung-Regel sind deshalb nicht exakt, sie waren aber schon dort negativ. Der Bot ignoriert diese Meldungen jetzt (Fix mit Tests).

## 3. Wie schnell können wir sein?

| | Blöcke nach dem Launch |
|---|---|
| Wann wir den Launch sehen | im selben Block, in dem er verarbeitet wird |
| Frühester Kauf bei sehr schnellem Senden (0,05 s) | meist +1 |
| Kauf bei normalem Senden (0,2 s) | +1 bis +2 |
| mit einem Block Reserve | +2 bis +3 |

Profi-Sniper sehen neue Blöcke noch früher (direkter Blockdatenstrom, Server neben den Validatoren) und zahlen Jito-Tips, um ganz vorne zu landen. Im Launch-Block selbst (+0) landen aber nur Käufe, die mit dem Launch zusammen eingereicht werden. Das sind praktisch immer Bundles des Devs. Bei 47 % der normalen Launches kauften dort fremde Wallets mit, im Schnitt mit fast 2 SOL pro Wallet.

## 4. Wer verdient in den ersten 2 Minuten?

Vor Gebühren. Was am Ende noch gehalten wird, ist anteilig mit dem SOL bewertet, das die Kurve auszahlen würde, wenn alle gleichzeitig verkaufen.

| Gruppe | Käufer | eingesetzt | Ergebnis |
|---|---|---|---|
| Dev | 526 | 909 SOL | **+41 %** |
| Kauf im Launch-Block (Bundles) | 1.327 | 2.573 SOL | **+19 %** |
| Block 1 bis 5 (0,2 bis 1 Sekunde) | 1.309 | 692 SOL | +3 % |
| Block 6 bis 25 (1 bis 5 Sekunden) | 2.411 | 1.472 SOL | +2 % |
| später | 14.235 | 7.092 SOL | **−11 %** |

Genau das Muster aus dem Chart: Dev und Bundle kaufen im Launch-Block und verkaufen in die Bots und Käufer hinein, die danach kommen. Wer ab Block 1 kauft, liegt vor Gebühren knapp im Plus. Nach 2,5 % Gebühren plus Tips ist das aber weg.

## 5. Paper-Trades

Kauf in einem festen Block nach dem Launch, Verkauf nach fester Zeit oder bei +30 % / −20 %. Gerechnet direkt auf der Bonding-Curve mit den echten Reserven, also mit der eigenen Preiswirkung. Gebühr 1,25 % pro Seite (so wie in den Trade-Meldungen gemessen). Die Reihenfolge innerhalb eines Blocks ist unbekannt, deshalb zwei Grenzen: "gut" heisst, wir sind die Ersten im Block, "schlecht" heisst, wir sind die Letzten.

**Einsatz 0,1 SOL, Tip 0,001 SOL pro Transaktion** (868 Launches):

| Kauf | Verkauf | gut | schlecht | Gewinner |
|---|---|---|---|---|
| Block +1 | nach 2 s | −3,0 % | −4,7 % | 14 % |
| Block +1 | nach 5 s | −3,4 % | −5,2 % | 14 % |
| Block +1 | nach 30 s | −4,4 % | −6,0 % | 14 % |
| Block +1 | +30 % / −20 % | −3,1 % | −4,9 % | 17 % |
| Block +2 | nach 5 s | −5,2 % | −5,5 % | 10 % |
| Block +3 | nach 5 s | −5,5 % | −5,8 % | 9 % |
| Block +5 | nach 5 s | −5,8 % | −5,9 % | 9 % |

Mit 0,5 SOL Einsatz und 0,005 SOL Tip liegen alle Varianten bei −5 bis −9 %. Die Schwankungsbreite (Bootstrap) liegt bei allen Varianten komplett unter null.

**Vor allen Kosten** (ohne Gebühr und Tip):

| Kauf | Verkauf nach 2 s |
|---|---|
| im Launch-Block, direkt nach dem Launch (nur für den Dev möglich) | +38 % |
| Block +1 | +1,5 % (gut) bis −0,2 % (schlecht) |
| Block +2 | −0,2 % bis −0,5 % |
| Block +3 | −0,5 % bis −1,0 % |

Weitere Prüfungen:

- Launches mit Bundle im Launch-Block sind etwas besser (−2,4 % gegen −4,4 % bei Block +1, Verkauf nach 5 s), aber auch im Minus.
- Erste und zweite Stunde getrennt: −3,5 % und −3,4 %. Das Ergebnis ist stabil.
- Bei 24 % der Launches gab es nach dem Launch-Block überhaupt keinen Trade mehr.

## 6. Was daraus folgt

1. Das Muster aus dem Chart ist echt, aber der Gewinn geht an den Dev und sein Bundle. Wer von aussen kommt, ist auch mit der schnellsten Technik einen Block zu spät.
2. Schnellere Technik (eigener Blockdatenstrom, Server neben den Validatoren, Jito-Tips) würde Geld kosten und das Ergebnis nicht ins Plus drehen. Selbst Block +1 ist nach Kosten negativ.
3. Ich würde diese Strategie nicht weiterverfolgen und auch kein echtes Geld darauf setzen. Der Trendfolge-Paper-Test läuft unverändert weiter.

## Dateien

- Mitschnitt: `research/erste_sekunde/first_live.py`, Auswertung: `research/erste_sekunde/first_eval.py`
- Fix im Bot: `bot/data/feed.py` ignoriert Trade-Meldungen anderer Kurvenarten, Tests in `tests/test_feed.py`
