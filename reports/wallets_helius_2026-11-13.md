# Wallet-Auswertung mit Helius (13.11.2026)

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

## AntPositions

Kauft Coins bei rund 44.000 $ Market Cap und verkauft im Mittel nach 12 Sekunden, 90 % der Trades sind nach 4 Minuten zu. Nur 36 % gewinnen, der typische Trade verliert 6 %. Über 11 Monate war fast jeder Monat im Plus.

Offene Frage: Woher bei 12 Sekunden Haltedauer der Gewinn kommt. Eine mögliche Erklärung ist, dass viele Copy-Bots seine Käufe nachkaufen und er in diese Käufe hinein verkauft. Das ist eine Vermutung, noch nicht geprüft.

## theo

Nicht auswertbar auf diesem Weg. Die letzten 20.000 Transaktionen rund um seine Wallet decken nur einen einzigen Tag ab und enthalten nur 19 eigene Trades. Der Rest sind fremde Bots, die seine Adresse in ihren Transaktionen mitführen. Für seine echte Historie müsste ich mehrere Hunderttausend Transaktionen durchgehen.

## Einordnung

- OGAntD und AntPositions sind echte Trader mit positivem Ergebnis über Monate. Das unterscheidet sie von motioncat, der seine eigenen Coins erstellt und abverkauft.
- Beide verlieren bei der Mehrzahl ihrer Trades und leben von wenigen grossen Gewinnern. Das lässt sich mit kleinem Einsatz schwer nachmachen, weil man die Verlustserien dazwischen aushalten muss.
- Beide haben viele Follower. Wie viel von ihrem Gewinn daher kommt, dass andere ihnen nachkaufen, ist offen.

Rohdaten: `215nhcAH_*.json` (OGAntD), `81yQpWq1_*.json` (AntPositions), `Bi4rd5FH_*.json` (theo).
