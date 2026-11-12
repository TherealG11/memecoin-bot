# Memecoin-Bot (Solana, Launch-Fokus)

Zwei Strategien im Kern, abgeleitet aus den GMGN-Profilen:

| Strategie | Vorbild | Idee |
|---|---|---|
| `sniper` | motioncat | Direkt nach dem Launch (Market Cap ~$3–7K) 15 s zuschauen, Rugs/Bundles/Dev-Wale filtern, kleiner Einsatz, gestaffelt raus (+25 / +50 / +100 %), Stop −20 %, max. 30 Min. |
| `momentum` | theo | Nur Coins, die schon gelaufen sind (Market Cap in Millionen) und starken Netto-Kaufdruck haben; Einstieg in 4 Tranchen, Ausstieg bei +5 / +10 / +15 %, Stop −8 %. |

| `copy` | die verfolgten Wallets | Kauft, wenn eine Vorbild-Wallet kauft, verkauft anteilig, wenn sie verkauft (Adressen in `config.yaml` → `strategies.copy.wallets`). Standardmäßig aus. |

Alle Strategien laufen parallel in derselben Engine mit gemeinsamen Risiko-Limits. Die **Kapital-Gewichtung** (`allocation`) gibt Strategien, die in den letzten Trades Gewinn gemacht haben, mehr Einsatz (bis 2×) und drosselt Verlierer (bis ¼), nie über `max_position_sol`.

Spätere Module (eigene Strategien, gleiche Engine): BNB-Chain, große Coins, Krypto-ETFs über einen Broker.

## Installation
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml
```

## Ablauf (bitte in dieser Reihenfolge)
1. **Trader analysieren** – kostenlosen API-Key auf helius.dev holen:
   `HELIUS_API_KEY=… python main.py analyze <WALLET_MOTIONCAT> <WALLET_THEO>`
   → Bericht in `reports/` mit Einstiegs-Market-Cap, Einsatz, Haltedauer, Trefferquote, PnL **ohne** die Top-5-Trades und Parameter-Vorschlägen.
2. **Paper-Trading** (kein echtes Geld): `python main.py paper`
   Läuft mit echten Live-Daten (Launches über PumpPortal, alle Trades direkt von der Solana-Blockchain, beides kostenlos), zeichnet alles in `data/events.jsonl` auf, Trades in `data/journal.jsonl`. Jede Minute eine Statuszeile, Ctrl+C beenden → Bericht.
   Der öffentliche Solana-RPC trennt die Verbindung alle paar Minuten (der Bot verbindet sich sofort neu, verliert dabei aber einzelne Trades). Besser: kostenlosen Helius-Key holen und `SOLANA_WS_URL=wss://mainnet.helius-rpc.com/?api-key=…` setzen.
   Parameter-Sweep über aufgezeichnete Daten: `python sweep.py data/events.jsonl`
3. **Backtest** mit den aufgezeichneten Daten und anderen Parametern:
   `python main.py backtest data/events.jsonl`
4. **Live** erst, wenn Paper über mehrere Wochen nach Kosten im Plus ist – und nur mit kleinem Betrag in einer **separaten** Wallet:
   ```bash
   export BOT_WALLET_SECRET=…        # nur lokal, NIE in Chats/Dateien/Git
   export SOLANA_RPC_URL=…           # z. B. Helius-RPC
   export CONFIRM_LIVE=yes
   # in config.yaml: mode: live
   python main.py live
   ```

## Risiko-Limits (config.yaml → `risk`)
Einsatz pro Trade, max. offene Positionen, **max. Tagesverlust (Kill-Switch)**, max. Trades/Tag, Pause nach Verlustserie. Verkäufe werden nie blockiert.

## Ehrlich
- Paper-Ergebnisse sind optimistisch (keine verlorenen Transaktionen, keine Frontrunner). Gebühren und 3 % Slippage pro Seite sind eingerechnet.
- Die meisten neuen Memecoins gehen auf 0. Erfolg der Vorbilder ≠ Erfolg dieses Bots.
- Der Live-Modus ist noch nicht mit echtem Geld getestet.

## Tests
`python -m unittest discover -s tests -t .`
