# motioncat (@timeworn_svm) – On-Chain-Analyse, Stichprobe 12.11.2026

> **Korrektur vom 13.11.2026:** Die Deutung "Same-Block-Sniping" weiter unten ist überholt. Die Beobachtung der Nacht zeigt, dass motioncat der **Ersteller** der Coins ist, die er handelt (14 von 14 beobachteten Coins). Sein "Kauf" ist der Dev-Kauf beim Erstellen (15,17 % des Angebots für rund 4,94 SOL), danach verkauft er in 3 bis 14 Sekunden an Auto-Kauf-Bots. Der Vorteil ist also nicht Geschwindigkeit, sondern dass er der Dev ist. Details: `bericht_nacht2_2026-11-13.md`. Die Zahlen in der Tabelle bleiben gültig, nur die Abschnitte "Was das bedeutet" und "Konsequenz" sind falsch gedeutet.

Quelle: öffentlicher Solana-RPC, letzte 1.000 Transaktionen der Wallet `timeworn2X1EwMLSzeVhdVTbVSzSCKuibKd2kQ2Lsyn` (≈ 9 Stunden). Rohdaten: `timeworn_summary.json`, `timeworn_tokens.json`.

| Kennzahl | Wert |
|---|---|
| Transaktionen | 1.000, davon **382 fehlgeschlagen** (38 %) – typisch für Sniper, die um den ersten Platz kämpfen |
| Erfolgreiche Swaps | 312 auf 49 Tokens |
| Abgeschlossene Trades | 48, **38 Gewinner (79 %)** |
| Realisierter Gewinn | **+51,1 SOL** in 9 h (≈ 8.000 $); ohne die 5 besten Trades +28,5 SOL |
| Einsatz pro Trade | fast immer **5,0 SOL**, selten 9,4 / 18,8 / 28,2 SOL |
| Einstiegs-Market-Cap | **33,0 SOL bei 38 von 40 Launch-Trades** = exakt der Startpreis von pump.fun nach seinem eigenen 5-SOL-Kauf → er ist der **erste Käufer im Launch-Block** |
| Haltedauer | Median **6 Sekunden**, 90 % unter 70 s; 40 von 48 Trades in unter 10 s geschlossen |
| Ausstieg | typischerweise **5 Teilverkäufe** pro Token (gestaffelt in die nachkommenden Käufer hinein) |
| Gewinn pro Treffer | Median +38 % (+1 bis +5 SOL), Verluste −2,5 bis −8,3 SOL (Dev-Rugs/kein Nachkauf) |

## Was das bedeutet
motioncat betreibt **Same-Block-Sniping**: Sein Bot sieht die Token-Erstellung, bevor sie bestätigt ist (eigener Node / Jito-Bundle / Geyser-Stream), kauft im selben Block als Erster und verkauft in den nächsten 2–7 Sekunden an alle, die danach einsteigen (andere Sniper, Copy-Bots, GMGN-Nutzer). Der Chart spielt dabei keine Rolle, das Prinzip ist Geschwindigkeit.

Sein Vorteil ist **Latenz + Kapital + Gebühren**, nicht Analyse:
- 38 % seiner Transaktionen scheitern (Gebühren trotzdem fällig)
- Einsatz 5 SOL pro Versuch, mehrere Versuche parallel
- Infrastruktur: dedizierter RPC/Validator-Zugang, Jito-Tips, vermutlich mehrere Hundert $ pro Monat

## Konsequenz für unseren Bot
- Unser bisheriger Ansatz (40 s beobachten, dann kaufen) ist genau das Gegenteil – wir kaufen die Coins, die motioncat gerade verkauft. Das erklärt den Nacht-Verlust.
- **Copy-Trading von motioncat ist unmöglich**: bis wir seinen Kauf sehen, hat er schon verkauft.
- Nachbauen geht nur als Same-Block-Sniper mit echter Infrastruktur (Geyser/Jito, bezahlter RPC, Priority-Fees) und Kapital für parallele 1–5-SOL-Versuche. Das ist ein Wettrüsten gegen hunderte gleiche Bots, mit hohem Fehlversuchs-Anteil.
- Alternative Nische: Coins **nach** der Sniper-Welle handeln (30 s – 5 min), mit Dev-Historie und Smart-Money-Signalen als Filter. Langsamer, weniger Konkurrenz, aber in der Nacht noch nicht profitabel.
