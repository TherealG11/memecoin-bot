# Drei Varianten getestet (17.11.2026)

Alles hier ist Backtest und Paper-Test. Es wurde kein echtes Geld bewegt.

## Kurzfassung

| Variante | Ergebnis |
|---|---|
| 1. Trendfolge bei grossen Coins (BTC, ETH, SOL, BNB und weitere) | **Einzige Variante mit Vorteil.** Seit 2022 besser als einfach halten, mit etwa halb so tiefen Einbrüchen |
| 2. benys Sprung-Regel live auf pump.fun | **Verwerfen.** 875 Signale in 2 Stunden, schon vor Kosten bei null oder im Minus |
| 3. Längere Trends bei Memecoins | Bei an Binance gelisteten Memecoins besser als Halten, aber mit Einbrüchen von 50 bis 70 %. Bei Solana-Memecoins nicht aussagekräftig |

## 1. Trendfolge bei grossen Coins

**Regel:** Ein Coin wird gehalten, solange sein Kurs über dem Durchschnitt der letzten N Tage liegt. Sonst wird verkauft und das Geld liegt in USDT. Eine Variante davon ist der Ausbruch: kaufen bei einem neuen 20-Tage-Hoch, verkaufen bei einem neuen 10-Tage-Tief. Geprüft wird einmal am Tag. Kosten von 0,15 % pro Kauf oder Verkauf sind eingerechnet.

**Daten:** Binance-Tageskurse seit 2017 für BTC, ETH, SOL, BNB, XRP, ADA, DOGE, AVAX, LINK, TRX, LTC und DOT. Damit die Regeln nicht nachträglich passend gemacht sind, zeige ich zwei getrennte Zeiträume: 2018 bis 2021 und 2022 bis heute.

### Nur BTC, 2022 bis heute (pro Jahr, grösster Einbruch)

| Regel | Rendite pro Jahr | grösster Einbruch |
|---|---|---|
| Einfach halten | +6,5 % | −67 % |
| über 50-Tage-Durchschnitt | +19,9 % | −51 % |
| über 100-Tage-Durchschnitt | +20,1 % | −37 % |
| über 200-Tage-Durchschnitt | +24,9 % | −32 % |
| Ausbruch 20/10 Tage | +15,4 % | −45 % |

### BTC, ETH, SOL und BNB zu gleichen Teilen, 2022 bis heute

| Regel | Rendite pro Jahr | grösster Einbruch |
|---|---|---|
| Einfach halten | −0,6 % | −75 % |
| über 50-Tage-Durchschnitt | +28,2 % | −40 % |
| über 200-Tage-Durchschnitt | +14,5 % | −34 % |
| Ausbruch 20/10 Tage | +22,1 % | −33 % |

Mit allen 12 Coins ist der Vorteil kleiner: je nach Regel −6 bis +12 % pro Jahr gegen −9 % beim Halten.

### Pro Jahr (BTC, Regel 100-Tage-Durchschnitt)

| | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|
| Halten | −72 % | +94 % | +302 % | +60 % | −64 % | +156 % | +121 % | −6 % | −26 % |
| Regel | −45 % | +133 % | +166 % | +77 % | −21 % | +81 % | +63 % | +4 % | +1 % |

**So funktioniert es:** Die Regel verdient nicht mehr in guten Jahren, sie verliert weniger in schlechten. In starken Bullenjahren (2020, 2023, 2024) bringt Halten deutlich mehr. In Crash-Jahren (2018, 2022, 2026) spart die Regel einen grossen Teil des Verlusts.

**Vorbehalte:**

- Auch mit der Regel gab es Einbrüche von 30 bis 50 %.
- Die 12 Coins sind die, die heute noch gross sind. Coins, die seit 2017 verschwunden sind, fehlen. Das macht vor allem "Halten" über viele Coins zu gut.
- Welche Durchschnittslänge am besten ist, schwankt von Zeitraum zu Zeitraum. Man sollte sich nicht auf die beste Zahl verlassen.
- Die Kosten sind klein (0,15 %), weil die Regel nur ein paar Mal im Jahr handelt. Das ist der grosse Unterschied zu den Memecoin-Strategien mit 4 bis 8 % Kosten pro Trade.

## 2. benys Sprung-Regel live (Paper)

Zwei Stunden live mit dem stabilen Helius-Datenstrom, ohne einen einzigen Verbindungsabbruch: 383.686 Trades, 875 Signale in 809 Coins.

| Verzögerung | Haltedauer | vor Kosten | nach 4 % Kosten |
|---|---|---|---|
| 0,5 s | 4 s | −1,7 % | −5,7 % |
| 0,5 s | 8 s | −3,3 % | −7,3 % |
| 1 s | 4 s | +0,1 % | −3,9 % |
| 1 s | 8 s | −3,6 % | −7,6 % |

Im Backtest lag die Regel vor Kosten bei +1 bis +4 %. Live liegt sie bei null oder darunter, und der typische Trade verliert 4 bis 8 %. Damit ist die Regel erledigt.

## 3. Längere Trends bei Memecoins

**An Binance gelistete Memecoins** (DOGE, SHIB, PEPE, FLOKI, BONK, WIF), gleiche Regeln und Kosten wie bei Variante 1, seit 2024:

| Regel | Rendite pro Jahr | grösster Einbruch |
|---|---|---|
| Einfach halten | −10 % | −91 % |
| über 50-Tage-Durchschnitt | +41 % | −58 % |
| Ausbruch 20/10 Tage | +67 % | −48 % |
| über 200-Tage-Durchschnitt | +10 % | −69 % |

Die Regel ist auch hier besser als Halten. Die Einbrüche sind aber so tief, dass das für echtes Geld nur mit sehr kleinem Anteil infrage käme. Dazu kommen nur knapp 3 Jahre Daten.

**Gewachsene Solana-Memecoins** (159 Coins, Tageskurse der letzten 6 Monate, 1 % Kosten pro Seite): Halten liegt im Portfolio bei +71 %, die Regeln bei +13 bis +37 %. Der typische Einzelcoin verliert aber bei jeder Variante (Median −1 bis −22 %). Die Coins wurden heute ausgewählt, weil sie noch existieren. Dadurch ist "Halten" stark geschönt. Über diesen Test lässt sich nichts Belastbares sagen.

## Was ich empfehle

Variante 1 ist die erste Strategie in diesem Projekt, die über einen getrennten Prüfzeitraum einen Vorteil zeigt. Für den Paper-Test braucht es keinen eigenen Rechner, weil sich das Ergebnis jederzeit aus den Tageskursen nachrechnen lässt. Mein Vorschlag:

1. Ab sofort ein Paper-Test für BTC, ETH, SOL und BNB, mit drei festen Regeln nebeneinander (50- und 200-Tage-Durchschnitt, Ausbruch 20/10) und "Halten" als Vergleich. Nachgerechnet wird einmal pro Woche.
2. Erwartung realistisch halten: Ziel ist, Crashs abzufedern, nicht in Wochen viel Geld zu verdienen. Ein Urteil gibt es erst nach Monaten.

## Dateien

- Skripte: `research/trend/` (fetch_bn.py, bt.py, years.py, meme.py, fetch_dex.py, dex.py) und `research/beny/spike_live.py`
