# Wallet-Auswertung mit Helius (13.11.2026)

> **Korrektur vom 15.11.2026:** Die Gewinnzahlen in diesem Bericht sind zu hoch. Die Auswertung hat bei Swaps über ein kurzlebiges WSOL-Konto den SOL-Betrag doppelt gezählt. Direkt aus den Kontoständen nachgerechnet ergibt sich: **AntPositions −641 SOL** in 300 Tagen (jeder Monat im Minus, statt +1.067 SOL) und **OGAntD +2.902 SOL** in 110 Tagen (statt +6.572 SOL, Oktober +155, November bisher −89). Der Fehler ist im Code behoben. Details in `beny_strategie_2026-11-15.md`.

Quelle: Helius, jeweils die letzten 20.000 Transaktionen der Solana-Wallet. Gewinn und Verlust sind aus den SOL-Flüssen der Wallet berechnet. Trades gegen Stablecoins fehlen, und Coins, die vor dem Zeitraum gekauft wurden, können das Ergebnis verzerren. Die Zahlen sind also eine gute Näherung, kein Kontoauszug.

| | OGAntD | AntPositions |
|---|---|---|
| Zeitraum | 103 Tage | 287 Tage |
| Käufe und Verkäufe | 3.112 | 14.944 |
| Gehandelte Coins | 660 | 4.185 |
| Trefferquote | 44 % | 36 % |
| Realisiertes Ergebnis | +6.572 SOL | +1.067 SOL |
| Ergebnis ohne die 5 besten Coins | +2.481 SOL | +578 SOL |
| Einsatz pro Coin (Median) | 30 SOL | 6 SOL |
| Market Cap beim Einstieg (Median) | 286.000 $ | 44.000 $ |
| Haltedauer (Median) | 92 Minuten | 12 Sekunden |
| Ergebnis pro Coin (Median) | −8 % | −6 % |

## OGAntD

Handelt mit viel Kapital Coins, die schon gross sind (meist 100.000 $ bis 1 Mio. $ Market Cap), und hält sie im Mittel anderthalb Stunden. Weniger als die Hälfte der Trades gewinnt, der typische Trade verliert 8 %. Der Gewinn kommt aus wenigen grossen Treffern.

Verlauf: August +2.338 SOL, September +4.346 SOL, Oktober −28 SOL, November bisher −84 SOL. Der Vorteil war also in den letzten sechs Wochen nicht mehr da.

Zwei Auffälligkeiten:

- Fast der ganze Gewinn kommt aus Positionen, die er länger als eine Stunde hält (+6.843 SOL bei 344 Coins, davon nur 37 % Gewinner).
- Bei 23 Coins hat er mehr Stücke verkauft, als er über Käufe bekommen hat. Diese Stücke kamen von anderswo, zum Beispiel von eigenen anderen Wallets. Diese 23 Coins machen +2.721 SOL aus, also rund 40 % seines Gewinns. Dieser Teil lässt sich nicht nachhandeln.

## AntPositions

Kauft Coins bei rund 44.000 $ Market Cap und verkauft im Mittel nach 12 Sekunden, 90 % der Trades sind nach 4 Minuten zu. Nur 36 % gewinnen, der typische Trade verliert 6 %. Über 11 Monate war fast jeder Monat im Plus.

Woher der Gewinn kommt, zeigt die Aufteilung nach Haltedauer:

| Haltedauer | Coins | Gewinner | Ergebnis |
|---|---|---|---|
| unter 10 Sekunden | 1.706 | 28 % | −732 SOL |
| 10 bis 60 Sekunden | 1.478 | 34 % | −297 SOL |
| 1 bis 10 Minuten | 677 | 52 % | +888 SOL |
| 10 bis 60 Minuten | 123 | 57 % | +746 SOL |
| über 1 Stunde | 140 | 51 % | +463 SOL |

Er kauft also, und wenn der Coin nicht sofort weiterläuft, verkauft er nach Sekunden mit rund 8 % Verlust. Das passiert bei drei von vier Coins. Die übrigen hält er Minuten und verdient dort mehr, als die vielen kleinen Verluste kosten. Meine erste Vermutung, dass er in Käufe von Copy-Bots hinein verkauft, stimmt damit nicht: Die schnellen Verkäufe sind seine Verluste, nicht seine Gewinne. Gekaufte und verkaufte Stückzahlen stimmen bei ihm überein, er handelt also normal.

## theo

Nicht auswertbar auf diesem Weg. Die letzten 20.000 Transaktionen rund um seine Wallet decken nur einen einzigen Tag ab und enthalten nur 19 eigene Trades. Der Rest sind fremde Bots, die seine Adresse in ihren Transaktionen mitführen. Für seine echte Historie müsste ich mehrere Hunderttausend Transaktionen durchgehen.

## Einordnung

- OGAntD und AntPositions sind echte Trader mit positivem Ergebnis über Monate. Das unterscheidet sie von motioncat, der seine eigenen Coins erstellt und abverkauft.
- Beide verlieren bei der Mehrzahl ihrer Trades und leben von wenigen grossen Gewinnern. Das lässt sich mit kleinem Einsatz schwer nachmachen, weil man die Verlustserien dazwischen aushalten muss.
- Das Muster von AntPositions (schnell raus, wenn es nicht läuft, Gewinner laufen lassen) ist das Gegenteil von dem, was unser Sniper bisher macht. Das lässt sich mit unseren Mitschnitten testen.

Rohdaten: `215nhcAH_*.json` (OGAntD), `81yQpWq1_*.json` (AntPositions), `Bi4rd5FH_*.json` (theo).

## Nachtrag 15.11.2026: Regel von AntPositions nachgerechnet

Seine Ergebnisse nach Einstiegsniveau (aus seinen eigenen Trades, 287 Tage):

| Market Cap beim Einstieg | Coins | Gewinner | Ergebnis |
|---|---|---|---|
| unter 60 SOL | 324 | 26 % | −11 SOL |
| 60 bis 150 SOL | 872 | 34 % | +84 SOL |
| 150 bis 300 SOL | 931 | 32 % | +140 SOL |
| 300 bis 400 SOL (kurz vor der Migration) | 315 | 45 % | +474 SOL |
| 400 bis 1.000 SOL (frisch migriert) | 640 | 36 % | −265 SOL |
| über 1.000 SOL | 1.040 | 41 % | +647 SOL |

Sein bester Bereich ist also der Kauf kurz vor der Migration. Während unserer Mitschnitte war er fast nicht aktiv (2 Coins), deshalb lassen sich seine Trades nicht eins zu eins mit unseren Daten vergleichen. Getestet habe ich stattdessen seine Regel auf allen Coins unserer Mitschnitte: Kauf beim ersten Erreichen der Schwelle (2 Sekunden Verzögerung), raus nach 10 Sekunden, wenn der Coin nicht mindestens 5 % gestiegen ist, sonst Gewinner mit 30 % nachgezogenem Stop laufen lassen, bei Migration weiter mit den Kursen nach der Migration.

| Einstieg | Coins | Ergebnis pro Trade, 10 % Kosten | mit 4 % Kosten | wenn der Stop erst zum Minutenschluss greift |
|---|---|---|---|---|
| 150 SOL | 220 | −17 % | −11 % | −19 % |
| 300 SOL | 99 | −12 % | −6 % | −17 % |
| 340 SOL | 77 | −5 % | +1 % | −11 % |
| 370 SOL | 50 | −6 % | 0 % | −19 % |

Ergebnis: Auch auf seinem Niveau ist die Regel bei realistischen Kosten im Minus. Kurz vor der Migration wird es besser und liegt nur mit sehr niedrigen Kosten und günstiger Ausführung um null. Sein Gewinn kommt also nicht aus der Regel allein, sondern aus der Auswahl der Coins, die wir nicht kennen, und vermutlich aus niedrigeren Kosten und schnellerer Ausführung.

Skript: `research/sicherer/an_antpositions.py`.
