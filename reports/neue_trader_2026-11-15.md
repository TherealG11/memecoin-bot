# Neue Trader gesucht und geprüft (15.11.2026)

Gesucht im Internet (Leaderboards von uwuu.ai, Kolscan-Artikel, Bubblemaps-Berichte), dann jede Wallet mit Helius nachgerechnet, mit denselben Kennzahlen wie in `wallets_helius_2026-11-13.md`. "Vertrauenswürdig" heisst hier: echter Trader (erstellt keine eigenen Coins, keine Nebenwallets, die in seine Käufe verkaufen), über Monate im Plus, on-chain nachprüfbar.

Wichtig zur Methode: Bei vielen bekannten Wallets sind die meisten Transaktionen gar nicht ihre eigenen, sondern Copy-Bots und Spam, die die Adresse mitführen. Die letzten 20.000 Transaktionen decken dann nur einen Tag ab. Für diese Wallets (decu, trunoest, cented, cupsey, orangie, theo) habe ich deshalb Stichproben gezogen: 3 Zeitfenster pro Monat von Juni bis November, und nur Transaktionen gezählt, die die Wallet selbst unterschrieben hat. Juni und Juli sind damit gut abgedeckt, ab August ist der Spam so dicht, dass kaum eigene Trades in den Stichproben landen. Für August bis November sagen diese Zahlen also wenig.

## Korrektur (15.11.2026, abends)

Der Analyzer hat bei Swaps über ein temporäres WSOL-Konto den SOL-Betrag doppelt gezählt. Das betraf DEX-Trades nach der Migration, nicht pump.fun-Trades. Die Zahlen unten sind neu gerechnet, auf zwei Arten:

- **Realisiert:** Gewinn auf abgeschlossenen Coins, jetzt aus den echten Kontoständen (Saldo vorher/nachher) statt aus den Überweisungen.
- **Geldfluss:** einfach die Summe aller SOL-Bewegungen der Wallet in ihren Trades, inklusive offener Positionen, Gebühren und Kontomiete. Das ist die strengere Zahl. Tausch in USDC zählt nicht als Verlust.

Die Stichproben-Wallets (decu, trunoest, Cented, theo) waren schon vorher aus den Kontoständen gerechnet und kaum betroffen. Bei beny und rayan waren die alten Zahlen deutlich zu hoch.

## Rangliste

| # | Trader | Zeitraum | Realisiert | Geldfluss | Treffer | Einsatz (Median) | Haltedauer (Median) | Urteil |
|---|---|---|---|---|---|---|---|---|
| 1 | AntPositions (bekannt) | 287 Tage | wird im Bot-Thread neu gerechnet | | 36 % | 6 SOL | 12 s | bisher am längsten belegt |
| 2 | trunoest @trunoest | Stichprobe Jun–Nov | +402 SOL | +436 | 47 % | 2 SOL | 30 s | wahrscheinlich echt, nur Jun/Jul belegt |
| 3 | decu @notdecu | Stichprobe Jun–Nov | +379 SOL | +431 | 53 % | 2,6 SOL | 48 s | wahrscheinlich echt, nur Jun/Jul belegt |
| 4 | Cented @Cented7 | Stichprobe Jun–Nov | +571 SOL | +611 | 56 % | 4,5 SOL | 36 s | im Plus, aber Gerüchte über Launch-Beteiligung |
| 5 | beny @Benytradez (bekannt) | 60 Tage | +653 SOL | +275 | 44 % | 3 SOL | 6 s | echt, aber klein und zu schnell zum Nachmachen |
| 6 | rayan @traderayann | 80 Tage | +3.046 SOL | +976 | 31 % | 9 SOL | 25 min | unsicher, Nebenwallets |
| – | theo (bekannt) | Stichprobe Jun–Nov | +314 SOL | +302 | 39 % | 3,9 SOL | 36 s | Juni/Juli im Plus |

**trunoest, decu, Cented, theo:** Scalper auf ganz frischen pump.fun-Coins (Einstieg bei 8.000 bis 15.000 $ Market Cap, raus nach unter einer Minute, 2 bis 5 SOL pro Trade). Pro Monat aus den Stichproben: trunoest Juni +224 / Juli +196, decu +225 / +197, Cented +267 / +311, theo +106 / +197 SOL. Ab August ist der Spam um ihre Wallets so dicht, dass ich es nicht sauber messen kann. Bei Cented gibt es Diskussionen, ob seine Treffer aus Beteiligung an Launches kommen. Belegt ist das nicht.

**beny:** Geldfluss September +129, Oktober +170, November bisher −24 SOL. Das passt zur Nachrechnung im Bot-Thread (rund +274 SOL). Realisiert ist es mehr (+653), weil dort offene Positionen und Gebühren für Kontomiete nicht mitzählen. Er erstellt keine Coins, ist aber nach etwa 6 Sekunden wieder raus. Ein Copy-Bot kommt da immer zu spät.

**rayan:** Realisiert +3.046 SOL (August +1.857, September +1.626, Oktober −482, November +46), im Geldfluss aber nur +976. Der Unterschied kommt daher, dass er grosse Summen SOL und Coins zwischen eigenen Wallets hin und her schiebt (im September 2.400 SOL raus, im Oktober 1.600 SOL rein). Ein Teil seiner Verkäufe läuft über Stücke aus anderen Wallets. Aus einer einzelnen Wallet lässt sich sein echtes Ergebnis deshalb nicht verlässlich bestimmen.

## Nicht vertrauenswürdig

| Trader | Grund |
|---|---|
| Cupsey | Bubblemaps (9./10.11.2026): rund 30 verbundene Wallets, die Coins verkaufen, nachdem seine öffentliche Wallet kauft und die Follower nachziehen; ca. 1,74 Mio. $ seit Mai. Seine eigene Wallet war im Juni/Juli zwar im Plus (+444 SOL), aber das Gesamtsystem lebt von den Copy-Tradern. |
| Pain @PainCrypt0 | erstellt eigene pump.fun-Coins (22 in 131 Tagen). Der Gewinn kommt fast ganz aus Juli (+7.638 SOL), seitdem jeden Monat im Minus, ohne Top 5 −4.418 SOL. |
| Cooker @CookerFlips | 97 eigene Coins in 3 Wochen erstellt, realisiert −1.040 SOL. Das ist ein Dev, kein Trader. |
| Ansem @blknoiz06 | Bekannter KOL. 12 Monate realisiert −246 SOL, ohne Top 5 −2.844 SOL. |
| SKX | 7 Monate nur +294 SOL, ohne Top 5 im Minus. Das Leaderboard (+6,9 Mio. $) kommt aus einem einzigen Monat. |
| ozark | seit August jeden Monat im Minus (−501 SOL). |
| LJC | Wenige grosse Trades auf grosse Coins, in 54 Tagen −77 SOL. |
| Orangie | Zu wenige eigene Trades in den Stichproben, ohne Top 5 im Minus. |

## Abgleich mit Amens Leaderboard-Screenshot

- **OGAntD −3,79 Mio. $ dort, bei uns +6.572 SOL:** Unsere Zahl ist nur realisiert, nur Solana und nur 103 Tage (August bis November). Das Leaderboard zählt laut den Symbolen mehrere Chains zusammen (auch seine BNB/EVM-Wallet), über die ganze Lebenszeit und vermutlich mit offenen Positionen. Da seine Solana-Seite seit Oktober nicht mehr gewinnt und 40 % seines Gewinns aus Stücken von anderen Wallets kommt, passt das Bild zusammen: grosse Verluste anderswo oder früher. Für uns bleibt er unzuverlässig.
- **Beny +1,48 Mio. $:** passt nicht zu unseren korrigierten Zahlen (+275 bis +653 SOL in 60 Tagen, also rund 45.000 bis 100.000 $). Das Leaderboard zählt vermutlich seine ganze Lebenszeit und andere Chains mit.
- **AntPositions +4,39 Mio. $:** deutlich mehr als unsere +1.067 SOL. Er handelt auch auf drei EVM-Wallets, die wir nicht ausgewertet haben.
- **leecroise +1,25 Mio. $:** nicht geprüft. Seine Wallet ist eine EVM-Adresse, und aus dieser Cloud-Umgebung sind die Blockchain-Explorer für BNB/Ethereum gesperrt (Etherscan, BscScan, Blockscout liefern 403). Dafür braucht es einen freien Etherscan-API-Key und die Freigabe von `api.etherscan.io` in den Netzwerk-Einstellungen.

## Fazit

Nach der Korrektur sind trunoest und decu die saubersten neuen Kandidaten: beide Messarten stimmen überein, jeweils rund +200 SOL pro Monat im Juni und Juli, keine eigenen Coins. Sie sind aber nur für zwei Monate belegt. beny ist viel kleiner als gedacht, und rayan lässt sich wegen seiner Nebenwallets nicht sauber messen.

Rohdaten: `reports/*_summary.json` (neue Dateien vom 15.11., beny und rayan korrigiert), Skripte in `research/wallets/` (`fix.py` und `flow.py` für die Korrektur).
