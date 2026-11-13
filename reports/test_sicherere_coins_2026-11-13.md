# Test: "sicherere" Coins statt Launch-Sniping (13.11.2026)

Frage von Amen: Kann der Bot nicht in sicherere Sachen gehen, zum Beispiel migrierte Coins, oder nur Launches kaufen, die authentisch sind?

Alles hier ist Auswertung und Simulation mit echten Marktdaten. Es wurde kein echtes Geld bewegt.

## Kurzfassung

1. **Migriert heisst nicht sicher.** Von 175 Coins, die in meinen Mitschnitten migriert sind, lagen eine Stunde später 64 % mehr als 80 % im Minus. Nach rund 17 Stunden waren es 91 %. Nur 3 % sind heute noch über ihrem Wert bei der Migration.
2. **68 % der Migrationen sind "Blitz-Migrationen"**: Der Coin wird in unter 60 Sekunden von wenigen Wallets bis zur Migration hochgekauft. Das ist inszeniert, nicht gewachsen.
3. **Reifere Coins vor der Migration kaufen** (bei 60 bis 200 SOL Market Cap) ist mit realistischer Verzögerung ebenfalls im Minus: −8 % bis −20 % pro Trade.
4. **"Authentisch" ist der richtige Gedanke, aber noch kein Gewinn.** Coins von Serien-Devs sind in jeder Gruppe klar schlechter (−18 % bis −37 % pro Trade). Die strengste Authentisch-Auswahl landet um die Null, bei nur rund 30 Trades. Das ist statistisch nicht von Zufall zu unterscheiden.
5. Ob eine Strategie "kurz nach der Migration kaufen, mit nachgezogenem Stop" Geld verdient, lässt sich mit Minutenkursen nicht entscheiden. Je nach Annahme, ob der Stop im Absturz noch ausgeführt wird, liegt das Ergebnis zwischen +18 % und −41 % pro Trade.

## 1. Reifere Coins auf der Bonding Curve

Daten: 6.147 Coins mit echtem Launch aus allen Mitschnitten. Einstieg, sobald der Coin die Schwelle zum ersten Mal überschreitet, 2 Sekunden Verzögerung, Ausstieg mit 30 % nachgezogenem Stop oder bei Migration, 10 % Kosten für Hin- und Rückweg.

| Einstieg bei | Trades | Gewinner | Ergebnis pro Trade | davon Erst-Dev | davon Serien-Dev |
|---|---|---|---|---|---|
| 60 SOL | 710 | 21,5 % | −15,1 % | −2,6 % | −25,0 % |
| 100 SOL | 402 | 21,1 % | −19,5 % | −14,5 % | −27,5 % |
| 150 SOL | 223 | 31,4 % | −7,9 % | −1,7 % | −17,6 % |
| 200 SOL | 197 | 29,9 % | −17,3 % | −4,6 % | −35,8 % |

Strengste Authentisch-Auswahl (Coin mindestens 60 Sekunden alt, Dev zum ersten Mal gesehen, Dev hat nicht verkauft, Dev-Anteil höchstens 8 %):

| Einstieg bei | Trades | Gewinner | Ergebnis pro Trade | Unsicherheitsband |
|---|---|---|---|---|
| 60 SOL | 65 | 29,2 % | −2,4 % | −26 % bis +26 % |
| 100 SOL | 32 | 31,2 % | +16,0 % | −21 % bis +52 % |
| 150 SOL | 29 | 51,7 % | +18,7 % | −5 % bis +45 % |
| 200 SOL | 31 | 32,3 % | −5,2 % | −22 % bis +13 % |

Die Auswahl hilft sichtbar, aber die Bänder reichen alle weit ins Minus. Mit 5 Sekunden Verzögerung statt 2 wird alles noch etwas schlechter.

Wichtig: Ohne Verzögerung sah diese Strategie zuerst deutlich positiv aus (bis +37 % pro Trade). Das war ein Rechenfehler der Simulation, weil sie im selben Moment kaufte wie die Bundle-Käufer im Launch-Block. In echt geht das nicht.

Einschränkung: "Erst-Dev" heisst nur, dass ich die Wallet im Mitschnitt noch nicht gesehen habe. Profis nehmen für jeden Launch eine frische Wallet.

## 2. Migrierte Coins

Daten: 256 Coins haben in meinen Mitschnitten das Migrations-Niveau erreicht (rund 400 SOL Market Cap). Für 175 davon gibt es einen PumpSwap-Pool mit Kursverlauf bei GeckoTerminal (Minutenkerzen). Die übrigen 81 sind vermutlich kurz vor dem Ziel gekippt oder dort nicht gelistet.

Kurs relativ zum Stand eine Minute nach der Migration:

| Zeit nach Migration | Median | Anteil im Plus | Anteil unter −80 % |
|---|---|---|---|
| 5 Minuten | +4,4 % | 54 % | 5 % |
| 15 Minuten | −5,2 % | 47 % | 29 % |
| 60 Minuten | −94,4 % | 26 % | 64 % |
| 4 Stunden | −97,9 % | 6 % | 89 % |
| rund 17 Stunden | −98,1 % | 5 % | 91 % |

Heutiger Wert: Median 1.522 $, 92 % liegen unter 10.000 $. Zum Vergleich: Bei der Migration ist ein Coin rund 64.000 $ wert.

Typischer Ablauf: Nach der Migration steigt der Kurs im Mittel noch rund 15 Minuten (Hoch im Median beim 1,76-Fachen), dann wird abverkauft.

### Strategie "1 bis 2 Minuten nach der Migration kaufen"

| Ausstieg | Annahme | Gewinner | Ergebnis pro Trade |
|---|---|---|---|
| Stop 30 % nachgezogen | Stop wird genau am Stop-Kurs ausgeführt | 41 % | +18,1 % |
| Stop 30 % nachgezogen | Stop wird erst zum Minutenschluss ausgeführt | 13 % | −41,3 % |
| Verkauf nach 3 Minuten | keine | 54 % | −4,7 % |
| Verkauf nach 5 Minuten | keine | 55 % | −9,4 % |
| Verkauf nach 10 Minuten | keine | 49 % | −12,4 % |

Die Wahrheit beim Stop liegt irgendwo dazwischen. Wenn ein grosser Halter in einer einzigen Transaktion abverkauft, bekommt man den schlechten Kurs. Das lässt sich nur mit sekundengenauen Daten klären, also mit Live-Paper-Trading nach der Migration.

Die organisch gewachsenen Coins (mehr als 5 Minuten bis zur Migration, 30 Stück) waren nach der Migration sogar schlechter als die Blitz-Migrationen: −17 % pro Trade selbst bei der günstigen Stop-Annahme. Bei ihnen wird die Migration zum Verkaufen genutzt.

### Lässt sich erkennen, welche überleben?

Mit meinen Merkmalen bisher nicht. 8 von 175 Coins sind heute noch über 30.000 $ wert. Sie verteilen sich quer über alle Gruppen (Blitz und langsam, wenige und viele Käufer, konzentriert und breit gestreut).

## 3. Was das bedeutet

- Auf pump.fun ist ein Coin nicht deshalb sicher, weil er schon gewachsen oder migriert ist. Die meisten Migrationen sind selbst Teil der Masche.
- Der einzige robuste Effekt in allen Tests: Serien-Devs meiden. Das ist im Bot schon eingebaut.
- Wirklich sicherer sind Coins, die schon Tage alt sind und echte Liquidität haben. Das Ergebnis dazu steht in Abschnitt 4.

## 4. Etablierte Coins (älter als 7 Tage, echte Liquidität)

Daten: 262 Solana-Coins mit mindestens 50.000 $ Liquidität, Stundenkurse über im Median 42 Tage (GeckoTerminal). Kosten 2 % pro Trade.

| Strategie | Trades | Gewinner | Ergebnis pro Trade |
|---|---|---|---|
| Ausbruch über 24-Stunden-Hoch mit Volumen, Stop 15 % nachgezogen | 1.249 | 16 % | −3,6 % |
| Ausbruch über 7-Tage-Hoch | 211 | 19 % | −4,1 % |
| Trendwechsel (24-Stunden-Schnitt kreuzt 7-Tage-Schnitt) | 698 | 9 % | −4,6 % |
| Rücksetzer −15 % in 4 Stunden kaufen, Ziel +10 %, Stop −15 % | 673 | 66 % | +0,1 % |
| Rücksetzer −25 % in 4 Stunden kaufen, Ziel +15 %, Stop −20 % | 249 | 77 % | +5,3 % |
| Zufälliger Einstieg zum Vergleich | 5.240 | 13 bis 17 % | −2,3 bis −3,1 % |

Der Rücksetzer-Kauf ist die erste Variante mit positivem Ergebnis. Bei genauerem Hinsehen bleibt davon wenig:

- Der grösste Teil des Gewinns kam aus einem einzigen Pool namens "BTC / USDC", einem gefälschten Bitcoin-Token mit unbrauchbaren Kursdaten. Nach dem Aussortieren solcher Pools (227 Coins bleiben) sind es noch **+2,3 % pro Trade** bei 128 Trades, mit einem Unsicherheitsband von −1,8 % bis +6,1 %.
- Ohne die drei besten Coins liegt das Ergebnis bei −0,3 %. Mit 4 % statt 2 % Kosten bei +0,3 %.
- Die Auswahl ist geschönt: Ich kenne nur Coins, die heute noch viel gehandelt werden. Coins, die nach einem Rücksetzer gestorben sind, fehlen. Das hilft genau dieser Strategie.

Fazit: Etablierte Coins sind klar weniger verlustreich als Launch-Trading, aber ein Gewinn ist nicht belegt. Der Rücksetzer-Kauf ist der einzige Kandidat, der nicht eindeutig im Minus ist.

### Vorwärtstest

Weil sich die geschönte Auswahl im Rückblick nicht beheben lässt, läuft die Rücksetzer-Regel seit dem 13.11.2026, 10:00 UTC als Vorwärtstest im Paper-Modus. Die Liste der 273 Coins wurde vorher festgelegt (`forward/universe.json`). Das Skript `forward/dip_forward.py` rechnet die Stundenkurse seit dem Start lückenlos nach. Es kann jederzeit gestartet werden und liefert immer den vollständigen Stand, weil die Kursquelle rund 40 Tage Stundenkurse zurückreicht. Der aktuelle Stand steht auf dem Branch `paper-state` in `STATUS.md`, alle Trades in `trades.csv`. Es wird kein echtes Geld bewegt.

Die erste Fassung hat stündlich Kurse abgefragt und war auf pünktliche Läufe angewiesen. GitHub hat den stündlichen Zeitplan aber nur einmal in acht Stunden ausgeführt, deshalb der Umbau auf Nachrechnen. Auch das Nachrechnen lief auf GitHub nicht durch: Die Kursquelle bremst die GitHub-Rechner so stark, dass der Lauf nach 30 Minuten abgebrochen wurde. Der automatische Workflow ist deshalb wieder abgeschaltet (Vorlage: `forward/workflow-beispiel.yml`), der Test wird von Hand gestartet.

Erster Stand nach rund 12 Stunden: 5 abgeschlossene Trades, alle am Stop mit −22 %, davon 4 auf demselben Coin im freien Fall. Das ist viel zu wenig für ein Urteil, zeigt aber genau das Risiko, das im Rückblick unsichtbar war: Coins, die sterben, werden beim Rücksetzer-Kauf mehrfach gekauft.

## Daten und Skripte

`research/sicherer/` im Repo: Auswertungsskripte, Liste der 256 Coins (`grads.json`) und der Pools (`pools.json`).
