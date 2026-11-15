# beny: Was ist seine Strategie, und lässt sie sich nachbauen? (15.11.2026)

Alles hier ist Auswertung und Paper-Rechnung. Es wurde kein echtes Geld bewegt.

## Kurzfassung

- **Seine echten Zahlen sind viel kleiner als gedacht.** Direkt aus den Kontoständen seiner Wallet gerechnet hat beny in 62 Tagen **+274 SOL** gemacht, nicht +1.942 SOL. Seit Ende Oktober ist er im Minus (November bisher −40 SOL).
- Die früheren Zahlen waren falsch, weil unsere Wallet-Auswertung bei vielen Swaps den SOL-Betrag doppelt gezählt hat. Das betrifft auch AntPositions und OGAntD (siehe Abschnitt 5). Der Fehler ist behoben.
- **Seine Strategie:** Er kauft in plötzliche Kurssprünge. Im Mittel ist der Coin in den 3 Sekunden vor seinem Kauf schon um 46 % gestiegen, mit etwa 10 Käufen in diesen 3 Sekunden. Nach 2 bis 8 Sekunden verkauft er wieder.
- **Auf unseren Daten nachgebaut** bringt diese Regel vor Kosten +1 bis +4 % pro Trade. Nach realistischen Kosten von 4 bis 6 % ist sie bei null oder im Minus. Der Vorteil steckt fast ganz in der ersten halben Sekunde, und die erreichen wir nicht.

## 1. Seine echten Zahlen (14.09. bis 15.11.2026)

Quelle: alle 20.543 erfolgreichen Transaktionen seiner Wallet, Gewinn direkt aus den SOL- und Token-Kontoständen vor und nach jeder Transaktion (inklusive aller Gebühren und Tips).

| Kennzahl | Wert |
|---|---|
| Abgeschlossene Runden | 6.898 |
| Ergebnis | **+274 SOL** |
| Gewinner | 43 % |
| Einsatz | fast immer 3 SOL |
| Haltedauer (Median) | 6 Sekunden (Hälfte zwischen 2 und 16 s) |
| Market Cap beim Kauf (Median) | 209 SOL |

| Zeitraum | Ergebnis |
|---|---|
| Mitte September bis Ende Oktober (6 Wochen) | +344 SOL |
| letzte 3 Wochen | −72 SOL |

Er handelt auf zehn verschiedenen Börsen. Gewinn macht er fast nur auf der pump.fun-Kurve (+160 SOL in 1.603 Runden), auf Meteora-Launchpads (+112 SOL) und auf Raydium v4 (+69 SOL). Auf den anderen Börsen liegt er bei null oder im Minus. Seine Aktivität geht stark zurück: Am 13.11. waren es noch 85 Transaktionen, am 14.11. nur noch 12.

**Seine Kosten:** Bei 216 Runden auf der pump.fun-Kurve aus den letzten drei Wochen lag er vor Kosten bei +2,3 % pro Trade und nach Kosten bei −5,3 %. Gebühren und Priority-Tips kosten ihn also rund **7,6 % pro Runde**. Das ist der Preis dafür, so schnell zu sein.

## 2. Wann er kauft

Für 227 seiner letzten Coins auf der pump.fun-Kurve habe ich alle Trades kurz vor und nach seinem Kauf geladen (Mediane):

| Merkmal | Wert |
|---|---|
| Kursanstieg in den 3 Sekunden davor | +46 % |
| Kursanstieg in den 10 Sekunden davor | +61 % |
| Käufe in den 3 Sekunden davor | 10 |
| Abstand zum letzten Trade | unter 1 Sekunde |
| Market Cap | 102 SOL |
| Alter des Coins | 12 Minuten |

Er ist also kein Sniper beim Launch. Er wartet auf Coins, die schon ein paar Minuten alt sind, und springt in dem Moment auf, in dem plötzlich viele Käufe gleichzeitig kommen. In 3 von 4 Fällen war der Kurs in den 3 Sekunden davor um mindestens 20 % gestiegen.

## 3. Wann er verkauft

Kursverlauf nach seinem Kauf (Median):

| Sekunden danach | 1 | 2 | 4 | 8 | 16 | 60 |
|---|---|---|---|---|---|---|
| alle Coins | 0 % | −1 % | −1 % | −5 % | −11 % | −19 % |
| seine Gewinner | +6 % | +7 % | +7 % | +6 % | +2 % | +3 % |
| seine Verlierer | −2 % | −5 % | −8 % | −12 % | −17 % | −24 % |

Der Sprung ist meistens nach wenigen Sekunden vorbei. Er verkauft nach etwa 5 Sekunden, egal ob Gewinn oder Verlust. Bei den Gewinnern kamen nach seinem Kauf noch viele weitere Käufer nach (19 statt 6). Er setzt also darauf, dass nach ihm noch andere Bots aufspringen.

## 4. Seine Regel auf unseren Daten

Regel: Kauf, wenn der Kurs in 3 Sekunden um mindestens 40 % steigt und es dabei mindestens 6 Käufe gibt (Market Cap 40 bis 395 SOL). Einstieg mit Verzögerung, Verkauf nach fester Zeit. Getestet auf allen Mitschnitten (1.846 Signale).

| Verzögerung | Haltedauer | vor Kosten | nach 4 % Kosten | nach 6 % Kosten |
|---|---|---|---|---|
| 0 s (Preis im Signalmoment) | 4 s | +8,1 % | – | – |
| 0,5 s | 4 s | +1,6 % | – | – |
| 1 s | 4 s | +1,3 % | −2,7 % | −4,7 % |
| 1 s | 8 s | +3,7 % | −0,3 % | −2,3 % |
| 2 s | 8 s | +3,2 % | −0,8 % | – |

Was das heisst:

- Vor Kosten ist die Regel leicht im Plus, und zwar in beiden Hälften unserer Daten (+3,4 % und +4,0 % bei 1 s Verzögerung und 8 s Haltedauer). Das ist das bisher beste Ergebnis aller Regeln für frühe Memecoins.
- Nach Kosten bleibt nichts übrig. 4 % pro Runde sind für pump.fun schon knapp gerechnet (rund 2,5 % Gebühren plus Priority Fee und Slippage). beny selbst zahlt sogar 7,6 %.
- Der Grossteil des Vorteils liegt in der ersten halben Sekunde (+8,1 % gegen +1,6 %). Unser Bot sieht einen Trade frühestens etwa eine Sekunde später und kommt dann noch einen Block später in die Chain.
- Der Durchschnitt hängt an wenigen grossen Sprüngen. Der Median-Trade verliert auch vor Kosten (−1 % bis −4 %).
- Ihm direkt hinterherzukaufen (0,4 bis 2 Sekunden nach ihm, Verkauf kurz nach ihm) ergibt auf seinen eigenen Coins schon vor Kosten −1 % bis −2 %.

## 5. Korrektur der früheren Wallet-Zahlen

Die Wallet-Auswertung (`bot/analysis/wallet_analyzer.py`) hat bei Swaps über ein kurzlebiges WSOL-Konto den SOL-Betrag zweimal gezählt: einmal als Kontoänderung und einmal als WSOL-Überweisung. Geprüft an 100 Transaktionen von beny: Die alte Auswertung lag fast immer genau beim Doppelten. Mit dem Fix stimmen alle mit den echten Kontoständen überein.

Neu aus den Kontoständen gerechnet:

| Trader | bisher | richtig | Zeitraum |
|---|---|---|---|
| beny | +1.942 SOL | **+274 SOL** | 62 Tage, seit Ende Oktober im Minus |
| AntPositions | +1.067 SOL | **−641 SOL** | 300 Tage, jeder Monat im Minus |
| OGAntD | +6.572 SOL | **+2.902 SOL** | 110 Tage, Oktober +155, November bisher −89 |

AntPositions hat in dieser Zeit rund 550 SOL von anderen Wallets eingezahlt bekommen. Das passt dazu, dass er mit dem Trading Geld verloren hat. Seine Leaderboard-Gewinne kommen also nicht von dieser Solana-Wallet, oder sie stammen aus Zeiten vor unserem Zeitraum. Bei OGAntD kommen ausserdem sehr viele Tokens von anderen Wallets herein. Seine Zahl ist deshalb nur eine Näherung.

Auch die Zahlen im Bericht `neue_trader_2026-11-15.md` (zum Beispiel rayan) kommen aus der alten Auswertung und sind wahrscheinlich zu hoch.

## 6. Was daraus folgt

1. Keiner der untersuchten Trader ist auf seiner Solana-Wallet über die letzten Wochen zuverlässig im Plus. Die Vorbilder taugen weniger als gedacht.
2. benys Regel ("in den Sprung kaufen, nach Sekunden raus") lässt sich nachbauen. Sie lohnt sich aber nur für jemanden, der in derselben Sekunde drin ist und dafür hohe Tips zahlt. Selbst beny verliert damit seit drei Wochen.
3. Wenn man sie weiterverfolgen will, dann nur als Live-Paper-Test mit 8 Sekunden Haltedauer. Dafür braucht es aber einen schnellen, stabilen Datenzugang (zum Beispiel einen Helius-Websocket auf einer Maschine, die durchläuft). Der jetzige kostenlose Zugang verliert zu viele Trades.

## Dateien

- Skripte: `research/beny/` (fetch_all.py, fetch_addr.py, rt.py, fetch_ctx.py, ana_ctx.py, spike.py, follow.py)
- Rohdaten (Transaktionen, rund 100 MB) liegen nur in der Arbeitsumgebung.
