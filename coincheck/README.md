# Coin-Check (öffentliche Website)

Solana-CA einfügen, klares Urteil bekommen (Deutsch/Englisch), Link teilen. Kauft und verkauft nie.

**Was andere Checker nicht machen:** Sie prüfen einen Coin für sich (Mint, Freeze, Top-Holder). Coin-Check vergleicht ihn mit allen gleichnamigen Coins (Kopie-Wellen wie PSC, Compute Inu, AUTON), liest die Akte der Dev-Wallet (frühere Launches, Gewinn mit diesem Coin) und führt eine öffentliche Trefferliste: jedes Urteil wird nach 24 h nachgeprüft.

| Prüfung | Rot, wenn … | Quelle |
|---|---|---|
| Kopie oder Original | ein anderer gleichnamiger Coin klar führt (Radar-Regel: X-Link, mehr als 2x Vorsprung, Liquidität >= 10 % MC) oder ein früherer Coin denselben X-Link nutzt | DexScreener-Suche |
| Fake-Liquidität | Liquidität unter 5 % der Market Cap; gelb bei Fake-Nebenpool (z. B. 12 $ Liquidität, 28K MC) | DexScreener |
| Dev-Akte | >= 3 frühere Launches, davon >= 80 % tot (Serien-Launcher); Dev hat alles verkauft mit >= 1 SOL Gewinn; Dev hält >= 10 % | Helius `getTransactionsForAddress` |
| Funding-Cluster | >= 3 Top-Holder (oder 2 mit >= 8 %) haben ihr erstes SOL von derselben Wallet | Helius |
| Holder | Top 10 >= 45 %, ein Wallet >= 15 %, gebündelte gleiche Beträge (`narrativ.holdercheck`) | Solana-RPC |
| Vertrag | Mint-Recht, Freeze-Recht, Token-2022 Permanent Delegate, Transfer-Gebühr >= 5 % | Solana-RPC |

Urteil: ein rotes Signal = **Finger weg**. Zwei gelbe = **Vorsicht**. Sonst **Keine Warnsignale gefunden** (nie «sicher»).

## Starten

```bash
pip install -r coincheck/requirements.txt
HELIUS_API_KEY=... uvicorn coincheck.app:app --port 8000      # http://localhost:8000
python -m coincheck.pruefung <CA>                              # eine Prüfung als JSON
python -m unittest tests.test_coincheck
```

Ohne `HELIUS_API_KEY` (Gratis-Stufe reicht) fallen Dev-Akte und Funding-Cluster weg. Eine Prüfung braucht etwa 20–40 Helius-Abfragen.

## Öffentlich stellen (gratis)

- **Render.com Free** oder **Fly.io**: `Dockerfile` liegt bei. Umgebungsvariable `HELIUS_API_KEY` setzen.
- Die Trefferliste liegt in `COINCHECK_DATEN` (Standard `coincheck/daten/urteile.jsonl`). Auf Gratis-Servern ohne festen Speicher geht sie beim Neustart verloren: dafür später eine kleine Gratis-Datenbank (z. B. Turso/Supabase) anschliessen.
- Schutz: höchstens 10 Prüfungen pro Minute und IP, Ergebnis 3 Min gemerkt.

## Grenzen

- Kopie-Suche über DexScreener: höchstens ca. 30 Paare pro Suchwort, Coins ohne Handelspaar fehlen.
- Dev-Akte liest die letzten 400 Transaktionen der Dev-Wallet; Devs mit frischen Wallets pro Coin fallen so nicht auf (dafür hilft der Funding-Cluster).
- Erstellungs-Erkennung ist auf Pump.fun ausgelegt; andere Plattformen werden grob erkannt.
