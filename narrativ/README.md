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

## X-Prüfung (bezahlt, nur für gute Kandidaten)
`narrativ/xcheck.py` fragt die X-API nur für Coins ab, die alle anderen Filter schon bestanden haben (keine roten Signale). Geprüft werden Follower, Konto-Alter und ob das verlinkte Konto die CA selbst gepostet hat. Ohne Secret `X_BEARER_TOKEN` passiert nichts. Limits: `X_MAX_USD_DAY` (0,50 $) und `X_MAX_USD_MONTH` (10 $), der Zähler liegt in `narrativ/x_ausgaben.json`. In GitHub Actions gilt der Zähler nur pro Lauf (das Limit pro Tag/Lauf schützt dann). Kostenannahme: 0,01 $ pro Konto-Abfrage, 0,005 $ pro gelesenem Post.

## Paper-Konto (`papierkonto/`)
Liest die Radar-Meldungen aus dem ntfy-Topic nur mit (Radar unverändert), kauft jede virtuell (50 $, 3 % Gebühr/Slippage pro Seite) und simuliert sechs Ausstiegs-Varianten auf demselben Kursverlauf (DexScreener, Minutentakt). Auswertung pro Meldungsart, GUT/UNSICHER, Cluster, Kategorie, Original, Phase (Bonding Curve oder migriert), Marktwert und Coin-Alter beim Kauf: `BERICHT.md` auf dem Branch `paper-konto`. Workflow «Paper-Konto», 14 Tage ab erstem Lauf. Lokal testen: `NTFY_TOPIC=… python -m papierkonto.run --state-dir /tmp/pk --dauer 5`.
