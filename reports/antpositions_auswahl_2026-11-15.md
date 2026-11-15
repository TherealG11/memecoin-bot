# Welche Coins kauft AntPositions? (15.11.2026)

> **Korrektur vom selben Abend:** Die Gewinnzahlen von AntPositions stammen aus einer fehlerhaften Auswertung (SOL bei manchen Swaps doppelt gezählt). Aus den Kontoständen nachgerechnet hat er auf dieser Wallet in 300 Tagen **rund −641 SOL** verloren, und die 305 Coins dieser Studie liegen bei **−49 SOL** statt +79,6 SOL. Der Unterschied "Verkaufsanteil ab 65 %" bleibt sichtbar (−2,9 gegen −46,4 SOL), aber beide Gruppen sind im Minus. Die Vergleiche seiner Coins mit dem Durchschnitt (Abschnitt 2) und der Filtertest auf unseren Daten (Abschnitt 4) sind davon nicht betroffen.

Alles hier ist Auswertung und Paper-Rechnung. Es wurde kein echtes Geld bewegt.

## Kurzfassung

- Seine Coins sehen beim Kauf deutlich anders aus als der Durchschnitt: viel mehr Handel, viel mehr verschiedene Käufer, weniger Konzentration bei wenigen Wallets und weniger stark vorgepumpt.
- Seine Gewinner unterscheiden sich von seinen Verlierern nur wenig. Das einzige Merkmal, das über die Zeit stabil blieb: Bei den Gewinnern wurde vor seinem Kauf schon mehr verkauft (Verkaufsanteil 65 % oder mehr).
- Ein Filter, der "seine Art Coin" nachbaut, verliert auf unseren Daten weniger als ohne Filter, ist bei realistischen Kosten aber **immer noch im Minus**. Nur mit sehr optimistischen Annahmen kommt er auf ungefähr null bis +5 %.
- Seine Auswahl lässt sich mit diesen Merkmalen also nicht so nachbauen, dass es sich lohnt. Sein Vorteil liegt wahrscheinlich in Dingen, die wir nicht messen können (Ausführung, Gebühren, Timing auf Sekundenbruchteile, Informationen ausserhalb der Chain).

## 1. Daten

- Seine 320 jüngsten abgeschlossenen Coins auf der pump.fun-Kurve (Einstieg zwischen 40 und 395 SOL Market Cap), geladen über Helius. 305 davon waren auswertbar (29.06. bis 10.11.2026, zusammen +79,6 SOL, 37 % Gewinner).
- Für jeden Coin: alle Trades in den 5 Minuten vor seinem Kauf, Erstellungszeitpunkt, Ersteller und Dev-Anteil.
- Vergleichsgruppe: 2.668 Zeitpunkte aus unseren eigenen Mitschnitten, jeweils beim ersten Erreichen derselben Market-Cap-Stufen (60 bis 350 SOL).

Wichtige Einschränkung: Unsere Mitschnitte verpassen wegen des wackeligen Datenzugangs viele Trades. Absolute Zahlen (z. B. Anzahl Käufer) sind bei uns deshalb zu niedrig. Verhältnisse wie der Anteil der grössten Halter sind besser vergleichbar.

## 2. Seine Coins im Vergleich (Mediane)

| Merkmal beim Kauf | Seine Coins | Vergleichbare Coins |
|---|---|---|
| Trades in der letzten Minute | 199 | 44 |
| Verschiedene Käufer in 5 Minuten | 128 | 23 |
| Anteil der 5 grössten Käufer am Volumen | 22 % | 72 % |
| Grösster Einzelkauf (Anteil am Volumen) | 6 % | 24 % |
| Kursanstieg in den letzten 5 Minuten | ×1,46 | ×2,78 |
| Kursanstieg in der letzten Minute | ×1,04 | ×1,50 |
| Verkaufsanteil an den Trades | 67 % | 50 % |
| Alter des Coins | 44 s | 47 s |

Er kauft also Coins, die breit gehandelt werden und nicht von wenigen Wallets getragen sind, und er kauft eher nach einer Pause als mitten in einem steilen Anstieg.

## 3. Seine Gewinner gegen seine Verlierer (Mediane)

| Merkmal | Gewinner | Verlierer |
|---|---|---|
| Alter des Coins | 80 s | 38 s |
| Trades in der letzten Minute | 244 | 186 |
| Käufer in 5 Minuten | 164 | 116 |
| Verkaufsanteil | 72 % | 64 % |
| Kursanstieg in 5 Minuten | ×1,44 | ×1,50 |

Zeitprobe: Ich habe seine Coins in eine ältere und eine neuere Hälfte geteilt. In der älteren Hälfte trennten Aktivität, Alter und Verkaufsanteil Gewinner von Verlierern. In der neueren Hälfte hielt nur der Verkaufsanteil:

| Verkaufsanteil | Ältere Hälfte | Neuere Hälfte |
|---|---|---|
| 65 % oder mehr | +51,4 SOL | +50,1 SOL |
| unter 65 % | −21,8 SOL | −0,1 SOL |

Aktivität, Käuferzahl und Alter hielten in der neueren Hälfte nicht oder kehrten sich sogar um. Das spricht dafür, dass diese Unterschiede eher Zufall waren.

## 4. Filter auf unseren Daten

Einstieg 2 Sekunden nach dem Signal, Ausstieg mit seiner Regel (nach 10 s raus, wenn nicht +5 %, sonst Trailing-Stop) oder mit einem einfachen Trailing-Stop von 30 %. Stopp wird zum Stopp-Kurs gefüllt, Kosten 10 % pro Runde (Gebühren, Slippage, Priority Fee).

| Filter | Zeitpunkte | Seine Regel | Trailing 30 % |
|---|---|---|---|
| ohne Filter | 2.668 | −13,3 % | −15,9 % |
| "seine Art Coin" (≥60 Käufer, Top-5 ≤35 %, ≥80 Trades/min) | 292 | −12,2 % | −11,0 % |
| gelockert (≥30 Käufer, Top-5 ≤40 %, ≥40 Trades/min) | 467 | −8,9 % | −7,0 % |
| gelockert + Verkaufsanteil ≥65 % | – | −10,3 % | −13,4 % |
| gelockert + Alter ≥60 s | – | −7,5 % | −8,9 % |
| gelockert + Dev ohne frühere Coins | 308 | −6,4 % | −0,8 % |

Werte pro Trade im Durchschnitt.

Was die besten Zeilen bedeuten:

- Mit nur 4 % Kosten kommt "gelockert + Erst-Dev" auf −0,4 % (seine Regel) bzw. +5,2 % (Trailing). 4 % sind für Memecoins auf der Kurve aber eher zu optimistisch.
- Wird der Stopp realistischer zum Schlusskurs der Sekunde gefüllt statt exakt zum Stopp-Kurs, fällt derselbe Filter auf −11,9 % bzw. −14,2 %.
- Die Schwankungsbreite (Bootstrap) liegt für den besten Filter bei etwa −10 % bis +12 %. Das Ergebnis ist also nicht belastbar positiv.

## 5. Was daraus folgt

1. Der Filter "breit gehandelt, nicht konzentriert, Dev ohne Vorgeschichte" ist sinnvoll als **Schutzfilter**: Er halbiert ungefähr die Verluste. Ich würde ihn im Sniper als Standard einbauen.
2. Ein Gewinn entsteht daraus nicht. Es gibt weiterhin keine Einstellung für frühe Memecoins, die bei realistischen Kosten im Paper-Test im Plus ist.
3. Seine Ergebnisse hängen stark an Dingen, die wir nicht nachbauen können: sehr niedrige Ausführungskosten, Kauf in Sekundenbruchteilen und vermutlich Informationen ausserhalb der Chain (Telegram, X, Gruppen).

## Dateien

- Skripte und Merkmale: `research/antpositions/` (hfetch.py, fetch_ant.py, feats.py, base.py, filt.py, ant_feats.json)
- Rohdaten seiner Coins (11 MB) liegen nur in der Arbeitsumgebung und sind nicht im Repo.
