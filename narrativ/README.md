# Narrativ-Scanner

Findet bei einem viralen Thema (z. B. neuer KI-Sprachbot) den wahrscheinlich echten Coin unter den Kopien und prüft ihn gegen den Plan «früh rein, sauber raus». **Kauft und verkauft nie.**

- Datenquelle: PumpPortal (neue Coins und Trades live, kostenlos). X lässt sich ohne bezahlte API nicht zuverlässig lesen. Virale Posts erkennt der Scanner deshalb indirekt: viele Coins verschiedener Ersteller mit demselben Stichwort in 15 Min = Welle. Genauer: `--thema` mit Stichwort aus dem Post, optional `--autor @handle` und `--post <Link>`.
- Original-Auswahl: frühester Coin, eigener X-Link (nicht bei Kopien wiederverwendet), X-Account passt zum Post-Autor, verlinkt den Post.
- Prüfung: Alter, Anstieg, Marktwert, Dev, Top 10, Snipers, NoMint/Freeze (RPC), X-Link. Ein rotes Signal = NEIN. Der Scanner vergibt nie JA, weil Insiders/Bundler, X-Konto-Alter/Umbenennung und Warnungen von @zachxbt/@bubblemaps nicht automatisch prüfbar sind. Diese stehen als «Fehlende Daten».
- Handy: `NTFY_TOPIC=geheimer-name` (ntfy-App, Topic abonnieren) oder `TELEGRAM_TOKEN` + `TELEGRAM_CHAT_ID`.

```bash
pip install -r requirements.txt
NTFY_TOPIC=… python -m narrativ.scanner --thema "voice bot" --autor @name
python -m unittest tests.test_narrativ
```
Alarme landen zusätzlich in `narrativ/alarme.jsonl`. Top-10 enthält Dev und ist aus dem Feed geschätzt (nicht genau wie Axiom/GMGN). Metadaten kommen über IPFS-Gateways; ohne Zugriff meldet der Scanner «Socials fehlen».
- Mitteilungen: ntfy (NTFY_TOPIC). Anleitung: narrativ/ANLEITUNG.md

## Telegram-Tracker (Papier, eine Woche)
`python -m narrativ.telegram_tracker --kanal NAME` liest öffentliche Kanäle (t.me/s/NAME), erfasst genannte Pump.fun-Coins als Calls und misst Kurs nach 5 Min / 30 Min / 4 h / 24 h. `--bericht` zeigt pro Kanal 2x-Quote und Rug-Quote. «Bewährt» erst nach 7 Tagen, mindestens 20 bewerteten Calls, 2x-Quote ab 15 % und Rug-Quote höchstens 40 %. Kanalliste: `narrativ/kanaele.json`. Der Scanner stuft Coins zusätzlich als «Projekt» oder «Meme» ein (Projekt: Website oder GitHub plus Beschreibung); bei «Projekt» entfällt die 30-Min-Grenze, die Sicherheitschecks bleiben.

## Projekt-Radar (`python -m narrativ.radar`)
Mit `--originale` meldet er auch Memes, wenn sie der ERSTE Coin mit einem bestimmten X-Konto oder X-Post sind; spätere Coins mit demselben X-Link gelten als Kopie (NEIN). X-Konto-Alter und Follower liest er nicht (bezahlte API).

Fragt alle 2 Min GeckoTerminal (trending und neue Pools) ab, holt pro Coin Website, X-Handle, Beschreibung, Mint-/Freeze-Recht und Dev-Anteil. Meldet per ntfy Coins mit «Projekt»-Auftritt, höchstens 90 Min alt, ab 10K $ Marktwert, mit Urteil und roten Signalen. Mit `--auch-memes` auch ohne Projekt. Grenzen: Ein Coin taucht erst auf, wenn er bei GeckoTerminal als Pool existiert und im Trend oder neu ist (Pump.fun-Coins vor der Migration oft nicht). Ob das Produkt live ist, prüft ein Mensch. Workflow: «Projekt-Radar (von Hand starten)».

## Projekte früh (`python -m narrativ.projekte`)
Meldet neue Pump.fun-Coins mit einem echten Projekt so früh wie möglich, meistens vor der Migration. Anlass war TAPP (25.12.): Start 17:33, nie gemeldet, später 1,3 Mio. $.
- **Projekt:** eigene Domain, die etwas erklärt, und ein X-Konto, das zu Domain oder Namen passt. Links auf fremde Seiten zählen nicht.
- **Zeitpunkt:** sobald der Coin in den ersten 6 Minuten 12.500 $ MC erreicht und 12 Sekunden hält. Andere Marke: Repository-Variable `PROJEKT_MIN_MC`.
- **Kein Ausschlussgrund:** Halterzahl, Bundler, kleines X-Konto. Bundler stehen als HINWEIS in der Meldung.
- **Scam-Grenze (keine Meldung):** Dev hatte 8 % oder mehr, Dev und von ihm bezahlte Wallets halten zusammen 20 % oder mehr, 70 % oder mehr in den ersten 2 Sekunden gekauft, Dev hat schon mehr als 2 Coins gestartet, Kopie (gleiche Website wie ein grösserer Coin), Website tot oder leer, X-Konto existiert nicht.
- **Kosten:** Jupiter, X-Prüfung und Websites kostenlos, rund 11 Helius-Credits je geprüftem Coin.

Die gleiche Scam-Prüfung (`projekte.urteil`) gilt in `scanner.push()`, `profile.py` und `welle.py`: Schlägt dort nur der Bundler-Check an, wird ein echtes Projekt trotzdem gemeldet. Coins ohne eigenes Projekt (Memes) bleiben streng geprüft.
Gemessen an 24 Stunden (26.12.): rund 29 Meldungen am Tag, 14 von 28 migriert, 12 von 28 beim Verkauf an der Migration im Plus, Schnitt +17 % nach 6 % Kosten (Unsicherheit -18 bis +52 %), ohne die besten zwei Coins +2 %. Regeln und Zahlen stammen aus denselben 24 Stunden, ein unabhängiger Test fehlt noch.

## X-Prüfung (bezahlt, nur für gute Kandidaten)
`narrativ/xcheck.py` fragt die X-API nur für Coins ab, die alle anderen Filter schon bestanden haben (keine roten Signale). Geprüft werden Follower, Konto-Alter und ob das verlinkte Konto die CA selbst gepostet hat. Ohne Secret `X_BEARER_TOKEN` passiert nichts. Limits: `X_MAX_USD_DAY` (0,50 $) und `X_MAX_USD_MONTH` (10 $), der Zähler liegt in `narrativ/x_ausgaben.json`. In GitHub Actions gilt der Zähler nur pro Lauf. Der X-Radar läuft bis zu 5-mal am Tag und hat deshalb 0,10 $ pro Lauf, zusammen höchstens 0,50 $ am Tag (Handstarts kommen dazu). Kostenannahme: 0,01 $ pro Konto-Abfrage, 0,005 $ pro gelesenem Post.

## Wallet-Check (`holdercheck.wallet_check`)
Läuft bei jeder Holder-Prüfung und im strengen Tor vor den Helius-Checks. Eine kostenlose Jupiter-Abfrage liefert für die 100 grössten Wallets, wer sie wann zum ersten Mal finanziert hat. Keine Meldung, wenn mindestens 25 % der Wallets innerhalb von 1,5 Tagen finanziert wurden (Bot-Farm), wenn mindestens 40 Wallets sich Geldquellen teilen (Gruppen ab 3) oder solche Gruppen mindestens 25 % des Supplys halten. Börsen zählen auch als gemeinsame Quelle, einzelne saubere Coins können deshalb durchfallen. Antwortet Jupiter nicht, entscheiden die bisherigen Checks allein.

## Papier-Test frischer Launches (`papiertest.py`)
Prüft ohne Geld, ob es sich lohnt, frische Pump.fun-Launches vor der Migration zu kaufen und direkt danach zu verkaufen. Schreibt 30 passende Coins mit Kauf und Verkauf mit, dazu als Vergleich die Coins, die durch die Prüfung fallen. Die Regeln stehen oben in der Datei und bleiben während des Tests gleich. Ergebnis: `daten/papiertest/STATUS.md`. Läuft über `papiertest.yml`, braucht `HELIUS_API_KEY` (rund 450 Credits je geprüftem Coin, dazu 1 Credit alle 4 Sekunden für die Kurse).
