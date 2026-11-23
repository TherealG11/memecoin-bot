# Tracker wie dydt.ai, GMGN, Birdeye: Bringen sie dem Bot einen Vorteil? (23.11.2026)

## Kurz
- **dydt.ai gibt es.** Es ist ein Solana-Memecoin-Terminal: Live-Charts, KOL- und Smart-Money-Wallet-Tracking, neue Pump.fun-Coins, Ein-Klick-Kauf. Es hat sogar eine eigene Daten-API (Vorschau, "Free to start", Schlüssel nötig).
- **Der Kern dieser Tracker ist immer gleich:** Wallets, die früher viel Gewinn gemacht haben, werden "Smart Money" genannt. Kaufen sie, kommt ein Signal.
- **Ich habe genau dieses Signal mit unseren 1,18 Mio. Pump.fun-Trades nachgebaut und getestet.** Ergebnis: Die Smart-Wallets sind wirklich gut (73 von 90 machen auch später Gewinn, zusammen +5 800 SOL). **Aber wer ihnen 1–10 Sekunden später folgt, verliert im Schnitt etwa −5 % pro Trade nach Gebühren.**
- Grund: Diese Wallets sind schneller als wir. Sie verkaufen in den Anstieg hinein, und der Preis fällt direkt nach ihrem Verkauf. Wenn man zu ihrem Verkaufspreis raus könnte, wären es +10 bis +12 %. Schon 3 Sekunden später sind es −5 %.

## Was die Tracker anbieten
| Tracker | Was es bietet | Daten per Programm? |
|---|---|---|
| **dydt.ai** | Solana-Terminal, Signal-Tab, Traders, KOL/Smart Money, Pump.fun-Discovery | Ja: API `data.dydt.ai/v1` (26 HTTP-Endpunkte, 12 WebSocket-Streams, darunter "Smart Money" und "Wallet Analysis"). Schlüssel über dydt.ai/developers/keys, Preis "Free to start", noch in Vorschau. Von meinem Server aus nicht erreichbar (Netz gesperrt). |
| **GMGN** | Smart-Money- und KOL-Trades, Signale (z. B. "SmartDegenBuy", "KOLBuy"), Token-Sicherheit, Wallet-Statistik | Ja: offizielle CLI/API `gmgn-cli`, braucht `GMGN_API_KEY`. Stufen Free/Plus/Pro mit Ratenlimits. Die Website selbst blockt Bots (Cloudflare). |
| **Birdeye** | Top-Trader je Token, Gewinner/Verlierer-Trader, Kurse, OHLCV | Ja: API. Top Traders und Trader-Gewinner gibt es schon im kleinsten Paket, die Smart-Money-Liste ab "Starter". |
| Photon, BullX, Axiom | Vor allem Kauf-Terminals mit Wallet-Tracking | Keine offene Daten-API gefunden. Bringt für den Bot nichts Neues. |
| DexScreener | Charts, Trending, neue Paare | Kostenlose API, aber ohne Smart-Money-Daten. |

## Der Test (Skript: `research/tracker/smart_follow.py`, `deep.py`)
- Daten: 1 177 191 Pump.fun-Trades aus unseren Läufen (11.–12.11.).
- **Training** (11.11.): Gewinn jeder Wallet pro Coin. Smart Money = Top 50 bis 300 Wallets mit mindestens 3–10 Coins und 40–60 % Trefferquote (so wie die Tracker es machen).
- **Test** (12.11. und Nacht, nie vorher gesehen): Kauft eine Smart-Wallet (oder 2 oder 3 zusammen), kaufen wir 1, 3 oder 10 Sekunden später. Kosten: 0,8 % Gebühr plus 1 % Slippage pro Seite.

| Variante (100 Smart-Wallets) | Trades | Treffer | Ø netto pro Trade |
|---|---|---|---|
| 1 Wallet kauft, raus wenn sie verkauft (3 s später) | 5 477 | 30 % | **−5,2 %** |
| ohne die besten 1 % Trades | | | −8,3 % |
| 1 Wallet kauft, +15 % / −5 % | 5 477 | 36 % | −8,3 % |
| 1 Wallet kauft, +50 % / −20 % | 5 477 | 29 % | −9,2 % |
| 2 Wallets innerhalb 2 Min | 903 | 24 % | −3,2 % |
| 3 Wallets innerhalb 2 Min | 645 | 26 % | −3,2 % |
| nur grosse Käufe (≥ 1 SOL) | 621 | 24 % | −9,6 % |
| 10 s rein / 10 s raus | 5 135 | 28 % | −2,6 % (Median −15 %) |

- Keine einzige Variante ist nach Kosten im Plus. Andere Auswahlregeln für Smart Money (Top 50, Top 300, ≥ 10 Coins) geben dasselbe Bild.
- Von 51 kopierten Wallets wären nur 10 beim Kopieren im Plus, und das mit 5–11 Trades je Wallet. Das ist Zufall, keine Regel.
- Beide Hälften des Tests sind negativ (−6,2 % und −4,3 %).
- Nur der unrealistische Fall "wir verkaufen zum selben Preis wie die Wallet" ist positiv (+10 %). Das geht in der Praxis nicht.

## Was hilft und was nicht
**Hilft nicht:**
- Smart-Money- oder KOL-Signale von GMGN, dydt.ai, Birdeye und Co. einfach nachkaufen. Bis das Signal bei uns ist, ist der Vorteil weg. Das passt zu früher (AntPositions kopieren hat auch verloren, Sniping nach Block 1 auch).
- Mehrere Smart-Wallets zusammen als Bestätigung: weniger Verlust, aber immer noch Verlust.

**Könnte helfen (aber kein Gewinnrezept):**
- Token-Sicherheit von GMGN/dydt.ai (Dev-Historie, Holder-Konzentration) als **Filter gegen Rugs**. Das senkt Verluste, macht aber noch keinen Gewinn.
- Einen echten Vorwärtstest der fertigen Signal-Feeds (z. B. GMGN "SmartDegenBuy" oder dydt.ai Signale) ein paar Tage mitschreiben. Deren Wallet-Listen sind grösser als unsere. Dafür braucht es einen API-Schlüssel (kostenlos bei dydt.ai, GMGN Free).

**Vorbehalte:** Nur 2 Tage Daten, nur Pump.fun (vor dem Wechsel auf Raydium/PumpSwap), Preise aus einzelnen Trades. Die Tracker-Signale selbst konnte ich nicht direkt abrufen (kein Schlüssel, Netz gesperrt). Ich habe ihr Prinzip nachgebaut.

## Nachtrag: Gleichzeitig mit den Smart-Wallets kaufen (unter 1 Sekunde)
Skripte: `research/tracker/sametime.py`, `sametime2.py`. Gleiche 100 Smart-Wallets, gleicher Test-Tag.
"Nächster Trade" heisst: der erste Trade nach dem Kauf der Wallet, im Median 0,84 s später (das ist etwa der nächste Block).
Kosten: 1 bis 2,5 % pro Seite (1 % pump.fun-Gebühr plus Jito-Tip/Priority Fee plus Slippage).

| Einstieg | Ausstieg | Ø netto bei 1,5 %/Seite |
|---|---|---|
| exakt ihr Preis (unmöglich) | exakt ihr Verkaufspreis (unmöglich) | +31 % |
| nächster Trade (<1 s) | exakt ihr Verkaufspreis (unmöglich) | +13 % |
| nächster Trade (<1 s) | nächster Trade nach ihrem Verkauf | **−1,3 %** (Median −4 %) |
| nächster Trade | fix nach 2 / 5 / 10 s | −0,4 / −0,2 / −0,1 % |
| nächster Trade | fix nach 30 / 120 s | +2,5 / +3,5 %, aber ohne die 5 besten von 5 612 Trades −0,3 / −1,8 % |
| nächster Trade | +10/−5, +20/−10, +50/−25 | −7 bis −8 % |

- **Der Einstieg ist nicht das Problem, der Ausstieg ist es.** Die Wallets halten im Median nur 2,8 s (75 % unter 7 s). Ihr Gewinn steckt im Verkauf: Sie verkaufen als Erste in die Käufer hinein, danach fällt der Kurs. Wer erst nach ihrem Verkauf reagiert, verliert genau diesen Teil.
- Selbst im schnellsten realistischen Fall (rein und raus je im nächsten Block) liegt man bei etwa 0 bis −2 % pro Trade. Das kleine Plus bei 30–120 s Halten hängt an 5 Glückstreffern (+2 600 % bis +6 900 %), ohne sie ist es negativ. Das ist Lotterie, kein Vorteil.

**Was es technisch bräuchte:** Geyser-/gRPC-Stream (Helius LaserStream ab 499 $/Monat, Chainstack Yellowstone ab 49 $/Monat plus Basisplan, Triton nach Verbrauch), Server nahe bei den Validatoren, eigene Transaktionen direkt ans pump.fun-Programm mit Jito-Bundles und Tip (bei 0,1 SOL Einsatz frisst schon ein Tip von 0,001 SOL 1 % pro Seite). Danach wäre man im besten Fall bei ±0. Sinnvoll ist das nicht.
