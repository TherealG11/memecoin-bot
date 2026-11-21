# Zwei neue Ideen getestet: Funding kassieren und neue Perps shorten (20.11.2026)

Alles hier ist Backtest mit historischen Binance-Daten. Es wurde kein echtes Geld bewegt.

## Kurzfassung

| Idee | Ergebnis |
|---|---|
| 1. Funding kassieren (Coin kaufen und gleichzeitig als Perp shorten) | **Hat 2023 und 2024 funktioniert, seit 2025 nicht mehr.** 2025 etwa +1 bis +3 % im Jahr, 2026 im Minus |
| 2. Neu gelistete Perps shorten, abgesichert mit BTC long | **Erste Strategie im Projekt, die in jedem Jahr im Plus ist.** Im Mittel +2,5 bis +4,5 % pro Trade nach Kosten. Aber: stark schwankend, 2026 schwächer, und nur ein Backtest |

## Daten

- Alle USDT-Perps auf Binance Futures seit Januar 2023, auch die inzwischen gelöschten (924 Coins). Tageskurse, Stundenkurse für die ersten 3 Monate jedes neuen Perps, und alle Funding-Zahlungen.
- Binance-Spotkurse für dieselbe Zeit.
- Weil gelöschte Coins mit drin sind, ist die Auswahl nicht geschönt.

## 1. Funding kassieren

**Idee:** Wenn viele Leute mit Hebel long sind, zahlen sie den Shorts alle paar Stunden eine Gebühr (Funding). Wer den Coin kauft und gleichzeitig gleich viel als Perp shortet, hat kein Kursrisiko und kassiert nur das Funding.

**Regel:** Jeden Tag die Coins mit dem höchsten Funding der letzten 7 Tage nehmen (mindestens 0,05 % pro Tag, mindestens 20 Mio. $ Tagesvolumen), raus, wenn es unter 0,01 % pro Tag fällt. Kosten 0,25 % pro Wechsel. Kapital: 1 $ Coin plus 0,50 $ Sicherheit für den Short.

| Jahr | Funding | Kosten | Ergebnis aufs Kapital |
|---|---|---|---|
| 2023 | +9 % | 1 % | **+5,5 %** |
| 2024 | +15 % | 0,6 % | **+9,6 %** |
| 2025 | +3 % | 0,5 % | **+1,4 %** |
| 2026 | +2 % | 0,6 % | **−1,7 %** |

Diese Zahlen gehen schon davon aus, dass man rechtzeitig aussteigt, wenn Binance einen Coin löscht. Wer das verpasst, verliert in einem einzigen Fall bis zu 140 % der Position (zum Beispiel A2Z im März 2026). Hohes Funding gibt es oft genau bei solchen Coins.

Nur BTC und ETH zu halten bringt 2025 etwa +5 % und 2026 etwa +2 % Funding auf den Coin, nach Kosten und Sicherheit also nur ein paar Prozent im Jahr.

**Fazit:** Funktioniert technisch, aber seit 2025 ist fast nichts mehr zu holen. Zu viele Profis machen das inzwischen. Nicht weiterverfolgen.

## 2. Neu gelistete Perps shorten

**Beobachtung:** Wenn Binance einen neuen Coin als Perp listet, fällt der Kurs danach meistens. Viele dieser Coins kommen mit viel Werbung und wenig Käufern, und frühe Besitzer (Team, Airdrop-Empfänger) verkaufen.

**Regel:**
- Short am Ende des ersten vollen Handelstags (00:00 UTC)
- Stop bei +50 % über dem Einstieg (geprüft mit Stundenkursen, Ausführung zum schlechteren Kurs plus 0,2 % Aufschlag)
- Sonst nach 14 Tagen raus
- Gleichzeitig gleich viel BTC long, damit ein allgemeiner Marktanstieg nicht schadet
- Kosten 0,1 % pro Seite und Seite (Gebühr plus Slippage), Funding eingerechnet

**Ergebnis (748 neue Perps, Februar 2023 bis Oktober 2026):**

| Jahr | Trades | Ergebnis pro Trade (Mittel) | Typischer Trade (Median) | Gewinner |
|---|---|---|---|---|
| 2023 | 95 | +2,7 % | +10 % | 66 % |
| 2024 | 131 | +2,2 % | +13 % | 61 % |
| 2025 | 239 | +5,3 % | +16 % | 62 % |
| 2026 | 283 | +2,7 % | +3 % | 57 % |
| **alle** | **748** | **+3,5 %** | **+7 %** | **61 %** |

Unsicherheitsband (Bootstrap) über alle Trades: +1,0 % bis +6,0 % pro Trade. Das ist das erste Mal in diesem Projekt, dass das Band komplett über null liegt.

**Ist das Zufall oder nachträglich passend gemacht?** Ich habe viele Varianten geprüft. Sie sind alle im Plus:

| Variante | Ergebnis pro Trade |
|---|---|
| Halten 7 Tage | +2,8 % |
| Halten 14 Tage | +3,5 % |
| Halten 30 Tage | +4,6 % |
| Stop +30 % statt +50 % | +2,5 % |
| Stop +100 % | +3,4 % |
| Kosten 0,3 % statt 0,1 % pro Seite | +2,7 % |
| Einstieg erst nach 3 Tagen | +2,3 % |
| Ohne BTC-Absicherung | +2,6 % |

**Vergleich:** Wer zur selben Zeit alte, längst gelistete Perps shortet, liegt 2023 und 2024 bei −2 bis −3 % pro Trade. Der Vorteil kommt also wirklich vom "neu gelistet", nicht nur davon, dass Altcoins allgemein gefallen sind.

### Die Schattenseiten

- **Starke Schwankungen.** Mit 5 % des Kapitals pro Trade wäre das Konto in 45 Monaten auf das 2,6-Fache gewachsen. Aber 19 der 45 Monate waren im Minus, der grösste Einbruch lag bei −27 %, und einzelne Monate lagen bei −14 % (August und September 2025, Juni 2026).
- **Einzelne Trades können heftig verlieren.** Wenn ein neuer Coin um 50 % hochschiesst, greift der Stop. Bei Sprüngen innerhalb einer Stunde wird es noch schlimmer, der schlechteste Trade lag bei −76 %.
- **2026 ist der Vorteil kleiner geworden** (typischer Trade +3 % statt +10 bis +16 % in den Vorjahren). Es kann sein, dass ihn inzwischen mehr Leute ausnutzen.
- **Kein schnelles Geld.** Es gibt rund 15 bis 20 neue Perps pro Monat. Bei 200 $ pro Trade und +3,5 % im Mittel sind das etwa 7 $ pro Trade, also rund 100 bis 140 $ im **Monat**, mit Monaten im Minus. +150 $ am Tag sind damit nicht realistisch.
- **Zugang:** Perps auf Binance sind für Privatkunden in Deutschland nicht ohne Weiteres verfügbar. Vor einem echten Einsatz müsste geklärt werden, wo das legal geht (zum Beispiel Hyperliquid oder eine in der EU zugelassene Börse). Ob das Muster dort genauso gilt, ist nicht getestet.
- Es ist ein Backtest. Bisher hat in diesem Projekt jede Idee im Live-Test schlechter abgeschnitten als im Backtest.

## Was ich empfehle

1. Idee 1 (Funding) verwerfen.
2. Idee 2 als **Vorwärtstest im Paper-Modus** laufen lassen, genau mit der Regel oben und ohne sie unterwegs zu ändern. Die Kursdaten von Binance sind öffentlich, das lässt sich wie beim Rücksetzer-Test jederzeit nachrechnen. Ein Urteil gibt es frühestens nach 3 Monaten (etwa 50 Trades).
3. Kein echtes Geld, bis der Vorwärtstest im Plus ist und geklärt ist, wo man legal shorten kann.

## Dateien

- Skripte: `research/perps/` (dl.py lädt die Daten, carry.py und carry2.py für Idee 1, listing.py bis listing_h.py für Idee 2)
