# Paper-Trading-Bericht, Nacht 11.→12.11.2026 (19:45–06:28 Uhr)

Modus: Paper (Spielgeld), Strategie Sniper (Momentum fand keinen passenden Coin), 2 SOL Startkapital je Segment, 0,05 SOL Einsatz pro Trade.

## Gesamt (6 Segmente, ca. 10,5 Stunden)
| | |
|---|---|
| Launches gesehen | 4 447 |
| Trades auf der Chain verarbeitet | 431 975 |
| Bot-Trades abgeschlossen | 42 (4 am Segmentende offen) |
| Gewinner | 5 (12 %) |
| Ergebnis | **−0,34 SOL** (≈ −55 $), ca. −17 % des Einsatzkapitals |
| Ø Gewinn / Ø Verlust | +0,017 SOL / −0,012 SOL |
| Bester / schlechtester Trade | +0,053 SOL (SEPIA, 3 Take-Profits) / −0,029 SOL |

## Warum verloren wurde (Ausstiegsgründe)
| Grund | Anzahl |
|---|---|
| Dev hat verkauft (Rug) | 23 |
| Stop-Loss −20 % | 11 |
| Zeitlimit 30 Min (Coin stand still) | 5 |
| Trailing-Stop nach Gewinn | 3 |
| Alle 3 Take-Profits | 1 |

→ 55 % der Trades waren Launches, bei denen der Entwickler kurz nach unserem Einstieg verkauft hat.

## Was abgelehnt wurde (4 361 von 4 447 Launches)
zu wenig Käufer 3 497 · Dev hält zu viel 365 · Dev schon verkauft 219 · Market Cap zu hoch 194 · Wal/Bundle 63 · Verkaufsdruck 23

## Parameter-Sweep über alle Daten (18 Varianten)
Keine Variante ist klar profitabel. Beste: 40 s beobachten, min. 20 Käufer, Einstieg ≤ 80 SOL → +0,015 SOL bei 9 Trades (56 % Gewinner). Aggressive Varianten (8 Käufer) verlieren durchweg −0,13 bis −0,19 SOL.

## Schlussfolgerung
1. Blindes Launch-Sniping nach Chart-Mustern allein verliert in dieser Nacht Geld. Der Markt besteht zu einem großen Teil aus Dev-Rugs.
2. Was fehlt, ist Information, die motioncat & Co. offenbar haben: **wer** kauft (bekannte Gewinner-Wallets, Dev-Historie), nicht nur **wie viel**.
3. Nächste Schritte in dieser Reihenfolge: (a) Dev-Wallet-Historie prüfen (hat der Dev schon mal gerugged?), (b) Smart-Money-Signal: Einstieg nur, wenn eine bekannte Gewinner-Wallet kauft (Copy-Trading ist fertig, braucht die Adressen), (c) Sniper-Parameter auf „40 s / 20 Käufer“ setzen und weiter Daten sammeln.
