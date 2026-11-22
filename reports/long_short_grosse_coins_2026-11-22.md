# Test: Schnelles Long/Short-Trading auf grossen Coins und Memecoins (22.11.2026)

Frage von Amen: Profis haben Bots, die mit Long und Short Geld verdienen. Können wir das auch, mit Haltezeiten von Stunden bis wenigen Tagen, engen Stops und guter Gewinnmitnahme? Und auch mit Memecoins (Binance und On-Chain auf Solana und BNB, mit Holder-Check)?

Alles hier ist Simulation mit echten Kursdaten. Es wurde kein echtes Geld bewegt.

## Kurzfassung

1. **Ich habe 3.600 Regel-Varianten getestet.** Ohne Gebühren sind 44 % davon im Plus. Mit echten Gebühren und Slippage bleiben nur noch 5 bis 7 % im Plus. Die Gebühren fressen fast jeden Vorteil, je öfter gehandelt wird, desto schlimmer.
2. **Enge Stops machen es schlechter, nicht besser.** Mit 1 % Stop trifft nur noch jeder zwölfte Trade, der Rest wird vom normalen Hin und Her ausgestoppt. Jede Variante mit engem Stop und festem Gewinnziel ist im Minus.
3. **Die Short-Seite bringt bei grossen Coins nichts.** Nur Short: −5 bis −7 % pro Jahr in 2023 bis 2026. Was überhaupt verdient, ist die Long-Seite in Aufwärtsphasen.
4. **Der ehrlichste Test (Walk-Forward) ergibt bei grossen Coins +2,5 % pro Jahr** bei bis zu −76 % zwischenzeitlichem Verlust. Das ist kein Vorteil.
5. **Memecoins auf Binance sahen besser aus (+51 % pro Jahr im Walk-Forward)**, aber fast alles kam aus dem Memecoin-Boom 2024, mit −80 % Rückschlag. Ausserdem sind PEPE, WIF, BONK und Co. nur auf Binance, weil sie vorher stark gestiegen sind. Die Verlierer fehlen im Test.
6. **On-Chain-Memecoins (236 Solana, 81 BNB Chain): alle Regeln um null oder im Minus.** Der Holder-Check hilft nicht: Coins mit breiter Verteilung waren nicht besser als konzentrierte.
7. **Mit 200 ist realistisch:** Die beste einfache Regel (nur Long, Ausbruch über das 7-Tage-Hoch) hätte 2023 bis 2026 aus 200 rund 470 gemacht. Aber 2025 und 2026 war sie im Minus. Wenn alles gut läuft, sind das rund +20 % pro Jahr, also etwa 40 im Jahr, 3 pro Monat, 10 Rappen pro Tag. Hebel vervielfacht Gewinn und Verlust gleich.

## Daten und Annahmen

- 13 grosse Coins (BTC, ETH, SOL, BNB, XRP, DOGE, ADA, AVAX, LINK, LTC, DOT, TRX, BCH), Stundenkerzen von Binance seit Januar 2020.
- 6 Memecoins mit Binance-Perps (DOGE, PEPE, WIF, BONK, SHIB, FLOKI), Stundenkerzen seit Listing.
- Kosten grosse Coins: 0,05 % Gebühr (Taker) plus 0,03 % Slippage pro Seite. Bei Stops zusätzlich 0,05 %. Funding 0,01 % pro 8 Stunden für Longs (Shorts bekommen in der Rechnung nichts, das ist vorsichtig).
- Kosten Memecoins: 0,05 % plus 0,10 % Slippage pro Seite, bei Stops zusätzlich 0,2 %.
- Wird in derselben Stunde Stop und Ziel berührt, zählt der Stop (vorsichtig).
- Kapital gleich auf alle Coins verteilt, ohne Hebel.
- Lernzeit 2020 bis 2022, Prüfzeit 2023 bis 2026 (Memecoins: Prüfzeit ab Juli 2024).

Getestete Regel-Familien, je mit und ohne Trendfilter (Long nur über dem 50-Tage-Schnitt, Short nur darunter):

- Ausbruch über das Hoch oder unter das Tief der letzten 12 Stunden bis 14 Tage
- Trend: schneller gegen langsamen Durchschnitt, Long oder Short
- Mean Reversion: weit unter dem Schnitt kaufen, weit darüber shorten
- Momentum: Richtung der letzten 6 bis 168 Stunden, so lange halten
- Ausstiege: ohne Stop, Stop 1/2/3 %, Stop plus Ziel (1/2, 2/4, 3/6 %), nachgezogener Stop 2/3/5 %, Haltezeit offen, 2 Tage oder 7 Tage

## Ergebnis nach Regel-Familie (Prüfzeit, Median aller Varianten, pro Jahr)

| Familie | ohne Kosten | mit Kosten |
|---|---|---|
| Ausbruch (lange Fristen) | +15 % | 0 % |
| Ausbruch (mit engen Stops) | +7 % | −22 % |
| Mean Reversion | −8 % | −30 % |
| Momentum, kurz halten | +14 % | −107 % |
| Trend | +14 % | −34 % |

Die Richtung stimmt oft, aber der Vorteil pro Trade ist kleiner als die Kosten. Momentum mit kurzen Haltezeiten macht rund 700 Trades pro Coin und Jahr. Dabei gehen allein an Gebühren über 100 % des Kapitals pro Jahr weg.

## Enge Stops und Gewinnmitnahme

Gleiche Einstiegsregel (Ausbruch über das 7-Tage-Hoch, mit Trendfilter, max. 7 Tage halten), nur der Ausstieg wird geändert. Prüfzeit, pro Jahr:

| Ausstieg | Treffer grosse Coins | grosse Coins | Memecoins |
|---|---|---|---|
| ohne Stop | 50 % | **+23 %** | **+44 %** |
| Stop 1 % | 8 % | +3 % | −27 % |
| Stop 2 % | 16 % | +6 % | −11 % |
| Stop 3 % | 23 % | +10 % | +4 % |
| Stop 1 %, Ziel 2 % | 30 % | −27 % | −70 % |
| Stop 2 %, Ziel 4 % | 34 % | −11 % | −34 % |
| Stop 3 %, Ziel 6 % | 36 % | +5 % | 0 % |
| Stop 1 %, nachgezogen 2 % | 25 % | −16 % | −54 % |
| nur nachgezogen 5 % | 37 % | +8 % | −9 % |

Warum: Ein BTC bewegt sich in einer normalen Stunde schon 0,5 bis 1 %. Ein Stop von 1 % wird fast immer vom Rauschen ausgelöst, bevor der Trend kommt. Jedes Ausstoppen kostet Gebühren und Slippage. Ein festes Gewinnziel schneidet genau die seltenen grossen Gewinner ab, die das Ganze bezahlen. Bei Memecoins ist es noch extremer, weil sie stärker zappeln und die Slippage am Stop grösser ist.

## Long gegen Short (grosse Coins, Prüfzeit 2023 bis 2026)

| Regel | beide Seiten | nur Long | nur Short |
|---|---|---|---|
| Ausbruch 7-Tage-Hoch | +23 % | +25 % | −7 % |
| Ausbruch 14-Tage-Hoch | +16 % | +18 % | −5 % |
| Trend 3 Tage / 3 Wochen | +22 % | +29 % | −7 % |

Krypto fällt schnell und erholt sich schnell. Shorts werden oft mitten im Absturz eröffnet und vom Rückprall ausgestoppt. Bei Memecoins war Short leicht positiv (+8 bis +25 %), aber mit −55 bis −75 % Rückschlägen.

## Walk-Forward: der ehrliche Test

So würde es live laufen: Jedes Jahr nehme ich die Variante, die in den zwei Jahren davor am besten war, und lasse sie das nächste Jahr laufen.

| Jahr | gewählte Regel | Ergebnis |
|---|---|---|
| 2022 | Ausbruch 4 Tage | −3 % |
| 2023 | Ausbruch 14 Tage | +43 % |
| 2024 | Ausbruch 14 Tage | +14 % |
| 2025 | Ausbruch 14 Tage, max 2 Tage | −22 % |
| 2026 | Ausbruch 4 Tage, Stop 3 %, Ziel 6 % | −20 % |
| **gesamt** | | **+2,5 % pro Jahr, Rückschlag bis −76 %** |

Memecoins auf Binance: 2024 +118 %, 2025 +17 %, 2026 +13 %. Gesamt +51 % pro Jahr, aber Rückschlag bis −80 %. Das Plus kommt fast ganz aus dem Memecoin-Boom 2024 und aus Coins, die nur deshalb auf Binance gelistet wurden, weil sie gestiegen sind.

## Die beste einfache Regel in Zahlen (mit 200)

Nur Long, Ausbruch über das 7-Tage-Hoch, nur wenn der Kurs über dem 50-Tage-Schnitt ist, max. 7 Tage halten, kein enger Stop. 13 grosse Coins, Prüfzeit Januar 2023 bis November 2026:

- 200 werden zu rund 470
- 2023: +57 %, 2024: +54 %, **2025: −9 %, 2026: −5 %**
- 49 % der Monate im Plus, Durchschnitt +2,1 % pro Monat
- schlechtester Monat −9 %, bester +38 %
- grösster Rückschlag −36 %

Wichtig: Diese Regel habe ich aus vielen Varianten ausgewählt, das Ergebnis ist also eher zu schön. In den letzten zwei Jahren hat sie nichts verdient. Es ist im Kern dieselbe langsame Trendfolge wie in der früheren Untersuchung (BTC +20 % pro Jahr), nur auf mehr Coins.

## On-Chain-Memecoins mit Holder-Check

Daten: 236 Solana-Coins (älter als 7 Tage, mindestens 50.000 $ Liquidität, aus der früheren Untersuchung) und 81 neue BNB-Chain-Coins mit denselben Bedingungen. Je rund 40 Tage Stundenkurse (GeckoTerminal). Nur Long, 1 % Kosten pro Seite, Stop-Slippage 1 %.

Ergebnis pro Coin über die ganze Zeit (Median):

| Regel | Solana | BNB Chain |
|---|---|---|
| Einfach halten | −7 % | −16 % |
| Ausbruch 7-Tage-Hoch | −3 % | 0 % |
| Ausbruch 3-Tage-Hoch, Stop 15 % | −11 % | −9 % |
| Trend 24 h / 7 Tage | −32 % | −12 % |
| Rücksetzer kaufen | −6 % | −12 % |

Holder-Check: Für 116 Coins habe ich die Verteilung (Anteil der Top-10-Holder, Anzahl Holder) geholt. Bei Solana hat die Datenquelle stark gebremst, daher nur 35 Solana-Coins.

| Top-10-Anteil | Halten | Ausbruch 7 Tage | Rücksetzer kaufen |
|---|---|---|---|
| breit verteilt | −11 % | 0 % | −8 % |
| mittel | −18 % | −3 % | −9 % |
| konzentriert | −14 % | 0 % | −11 % |

Coins mit "gesunder" Verteilung (wenig Top-10 und viele Holder) waren nicht besser, eher etwas schlechter. Der Holder-Check schützt vor dem schlimmsten Rug, macht aber noch keinen Gewinn. Einschränkung: Die Holder-Zahlen sind von heute, nicht vom Zeitpunkt des Trades, und die Coin-Auswahl enthält nur Coins, die heute noch gehandelt werden. Beides macht das Ergebnis eher zu schön.

## Und die Profis?

Profi-Bots verdienen meistens nicht mit Kurs-Vorhersage auf Stundenbasis, sondern mit Dingen, die wir mit 200 nicht nachbauen können:

- **Market Making:** Sie stellen Kauf- und Verkaufsangebote und bekommen von der Börse Geld dafür (negative Gebühren). Wir zahlen 0,05 % pro Seite, sie bekommen etwas. Genau dieser Unterschied entscheidet in den Tests oben.
- **Geschwindigkeit:** Server direkt neben der Börse, Reaktion in Mikrosekunden.
- **Arbitrage und Funding:** Preisunterschiede zwischen Börsen und Funding-Zahlungen, mit grossem Kapital und kleinen Margen.

Ein Bot, der wie ein Mensch "Long oder Short für ein paar Stunden" handelt, zahlt die vollen Gebühren und hat keinen Informationsvorsprung. Darum ist es kein Mangel an Ideen, sondern das Gebührenproblem: 3.600 Varianten, und fast keine schafft es darüber.

## Empfehlung

- Kein neuer Paper-Test für schnelles Long/Short: Nichts hat den Walk-Forward-Test klar bestanden.
- Was am robustesten ist, läuft schon: der Vorwärtstest Trendfolge für BTC, ETH, SOL und BNB (`forward/trend_forward.py`). Langsam, nur Long, wenig Trades.
- Wenn Hebel, dann höchstens 1x bis 2x. Mit 3x wären die Rückschläge oben −100 % und mehr gewesen, also Liquidation.

## Daten und Skripte

`research/longshort/`: Daten holen (`fetch.py`, `fetchm.py`), Backtest-Motor (`eng.py`), Regeln (`rules.py`), alle Varianten (`grid.py`, Ergebnisse in `res_big.csv` und `res_meme.csv`), Detailauswertung (`deep.py`).
`research/onchain_holder/`: BNB-Chain-Coins und Holder-Daten holen, Backtest (`oc_bt.py`), Holder-Daten (`holders.jsonl`).

## Nachtrag: langsam, nur Long, höchstens 15 % Verlust

Amen: Es muss nicht schnell sein, aber höchstens 15 % Verlust. Ich habe langsame Regeln (Tage bis Wochen, nur Long, mit Trendfilter) so klein eingestellt, dass der grösste Rückschlag in der Lernzeit genau 15 % war. Den Rest des Geldes hält der Bot als USDT. Dann habe ich geprüft, was in der Prüfzeit passiert. Variante "nach Schwankung": Coins, die gerade stark schwanken, bekommen weniger Geld (Ziel 50 % Jahresschwankung pro Coin).

| Regel (grosse Coins) | investiert im Schnitt | pro Jahr 2023–2026 | grösster Rückschlag | aus 200 wurden | 2025 | 2026 |
|---|---|---|---|---|---|---|
| Ausbruch 7 Tage, nach Schwankung | bis 74 % | +13,5 % | −20 % | 327 | −3 % | −2 % |
| Trend 2 Tage / 2 Wochen, nach Schwankung | bis 64 % | +13,4 % | −19 % | 326 | −6 % | 0 % |
| Ausbruch 7 Tage, fest | 45 % | +11,3 % | −18 % | 303 | −4 % | −3 % |
| Trend 3 Tage / 3 Wochen, fest | 29 % | +8,2 % | −15 % | 272 | −6 % | −2 % |

| Regel (Binance-Memecoins) | pro Jahr ab Juli 2024 | grösster Rückschlag | aus 200 wurden |
|---|---|---|---|
| Ausbruch 7 Tage, nach Schwankung | +7,4 % | −13 % | 237 |
| Ausbruch 14 Tage, nach Schwankung | +6,6 % | −11 % | 233 |
| Trend 1 Tag / 1 Woche, nach Schwankung | +5,6 % | −12 % | 228 |

Was das heisst:

- Die 15-%-Grenze hält nur ungefähr. In der Prüfzeit waren die Rückschläge 15 bis 24 %, weil die Zukunft nie genau wie die Vergangenheit ist. Wer sicher unter 15 % bleiben will, nimmt etwa zwei Drittel dieser Grössen und hat dann auch nur zwei Drittel der Rendite.
- Mit 200 sind das bei grossen Coins etwa +16 bis +27 im Jahr, also rund 1.50 bis 2 pro Monat. Bei Memecoins weniger.
- Die zwei guten Jahre waren 2023 und 2024. 2025 und 2026 waren leicht im Minus. Es ist eine Wette darauf, dass wieder grosse Aufwärtstrends kommen.
- Memecoins bringen hier nicht mehr als grosse Coins, weil man sie wegen der starken Schwankung viel kleiner halten muss.

## Nachtrag 2: kleine Coins, die schnell steigen, Ziel +15 %, Stop −5 %

Amens Regel: kleine Coins kaufen, die gerade schnell steigen, mit Gewinnziel +15 % und Stop −5 %. Ich kaufe nach einem starken Sprung (z.B. +10 % in 1 Stunde oder +30 % in 24 Stunden) zum Stundenschluss. Verkauft wird bei +15 %, bei −5 % oder nach 24 bzw. 72 Stunden.

Wie oft muss das Ziel getroffen werden, damit es sich lohnt? Ohne Kosten reichen 25 %. Mit Kosten:

| Ort | Kosten pro Seite | nötige Trefferquote |
|---|---|---|
| Binance | 0,05 % Gebühr + 0,15 % Slippage, am Stop 0,3 % mehr | 28 % |
| On-Chain über GMGN, knapp gerechnet | 0,8 % GMGN + 0,25 % Pool-Gebühr + 0,2 % Slippage, am Stop 1 % mehr | 40 % |
| On-Chain über GMGN, realistisch | 0,8 % GMGN + 0,25 % Pool-Gebühr + 0,5 % Slippage, am Stop 2 % mehr | 46 % |

Die Netzwerkgebühr (Priority Fee 0,00001 SOL) ist praktisch null, wie Amen sagt. Teuer sind die 0,8 % GMGN pro Kauf und pro Verkauf und die Pool-Gebühr. Ein ganzer Trade kostet so 2,5 bis 3 %, schon bevor sich der Kurs bewegt.

**Binance, 44 kleine Coins und Memecoins (PEPE, BONK, WIF, NEIRO, TURBO, PNUT, MEME, ...), Stundenkurse seit 2023:**

| Einstieg | Trades | Ziel erreicht | Stop | Ergebnis pro Trade |
|---|---|---|---|---|
| +5 % in 1 h | 4.051 | 18 % | 61 % | −0,5 % |
| +10 % in 1 h | 636 | 23 % | 73 % | −0,8 % |
| +20 % in 1 h | 90 | 19 % | 80 % | −1,7 % |
| +10 % in 4 h | 2.779 | 19 % | 64 % | −0,5 % |
| +20 % in 4 h | 503 | 20 % | 78 % | −1,5 % |
| +30 % in 24 h | 1.088 | 23 % | 74 % | −0,7 % |
| Zufälliger Einstieg (Vergleich) | 6.600 | 12 % | 57 % | −0,8 % |

Jede Variante ist in fast jedem Jahr im Minus. Nach einem Sprung wird das Ziel etwas öfter erreicht als bei zufälligem Einstieg, aber der Stop wird noch öfter getroffen. Die 28 % werden nie erreicht.

**On-Chain, 236 Solana- und 81 BNB-Chain-Coins (rund 40 Tage), max. 24 h halten:**

| Einstieg | Trades | Ziel erreicht | ohne Kosten | GMGN knapp | GMGN realistisch | nur Coins mit gesunden Holdern |
|---|---|---|---|---|---|---|
| +10 % in 1 h | 1.220 | 19 % | −1,2 % | −4,4 % | −5,8 % | −5,6 % (96 Trades) |
| +20 % in 4 h | 939 | 18 % | −1,3 % | −4,5 % | −5,9 % | −5,6 % (74) |
| +30 % in 24 h | 1.420 | 22 % | −0,4 % | −3,6 % | −5,0 % | −4,0 % (127) |
| +50 % in 24 h | 859 | 22 % | −0,4 % | −3,7 % | −5,0 % | −4,4 % (74) |

Schon ohne Kosten bleibt nichts übrig. Mit den GMGN-Kosten verliert man 4 bis 6 % pro Trade. Bei 5 Trades am Tag mit je 40 $ sind das rund 10 $ Verlust pro Tag. Coins mit gesunden Holdern (wenig Top-10-Anteil, viele Holder) treffen das Ziel etwas öfter (bis 28 %), aber weit weg von den nötigen 40 bis 46 %.

Einschränkungen: Mit Stundenkerzen weiss ich nicht, ob innerhalb der Stunde zuerst das Ziel oder der Stop kam. Ich zähle dann den Stop, das ist vorsichtig. Auf Minutenebene könnte die Trefferquote ein paar Punkte höher sein, das reicht aber nicht für 40 %. GMGN selbst konnte ich nicht abfragen, die Seite sperrt Zugriffe von Servern. Die Kurse kommen von GeckoTerminal, das dieselben Pools zeigt.

## Nachtrag 3: Paper-Vorwärtstest grosse Coins

Für die grossen Coins läuft ab 23.11.2026 00:00 UTC ein Paper-Test der Regel "Ausbruch über das 7-Tage-Hoch, Grösse nach Schwankung" (`forward/breakout_forward.py`): 13 Coins, 200 $ Paper-Geld, Faktor 0,74, Verkauf nach 7 Tagen, 0,08 % Kosten pro Seite plus Funding. Das Skript rechnet bei jedem Start alles seit dem Start lückenlos nach:

```
python3 forward/breakout_forward.py --state-dir forward/breakout_state
```

Gegenprobe: Mit derselben Regel ab Januar 2023 nachgerechnet ergibt das Skript +129 $ auf 200 $ (ohne Zinseszins). Das passt zum Backtest.
