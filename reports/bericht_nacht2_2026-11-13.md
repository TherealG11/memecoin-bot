# Bericht Nacht 2 (12. auf 13.11.2026)

Alles hier ist Paper-Trading und Beobachtung. Es wurde kein echtes Geld bewegt.

## 1. Wichtigste Erkenntnis: motioncat ist der Ersteller seiner Coins

Gestern habe ich geschrieben, motioncat sei ein "Same-Block-Sniper", dessen Vorteil Geschwindigkeit ist. **Das war falsch gedeutet.** Die Daten der Nacht zeigen etwas anderes.

| Beobachtung | Wert |
|---|---|
| Coins, die motioncat in der Nacht gehandelt hat | 14 |
| Davon von seiner eigenen Wallet erstellt | **14 von 14** |
| Sein "Kauf" | identisch mit dem Dev-Kauf beim Erstellen: 151,66 Mio. Tokens (15,17 % des Angebots) für rund 4,94 SOL |
| Verkauf | 4 bis 6 Teilverkäufe innerhalb von 3 bis 14 Sekunden |
| Abgeschlossene Runden | 10, alle im Plus, zusammen **+20,60 SOL** |
| Kurs danach | jeder Coin endet bei rund 28 SOL Market Cap, also wieder beim Startpreis |
| Andere Käufer pro Coin | 2 bis 225 |

Er erstellt also Wegwerf-Coins, kauft im selben Moment 15 % davon und verkauft sie Sekunden später an Bots, die automatisch jeden neuen Launch kaufen. Der "Einstieg bei exakt 33,0 SOL" aus der Analyse von gestern passt genau dazu: Das ist der Preis direkt nach seinem eigenen Dev-Kauf.

Was ich nicht sicher weiss: Ob das für alle seine Trades gilt. Belegt sind die 14 Coins dieser Nacht. Die 38 % fehlgeschlagenen Transaktionen aus der Stichprobe von gestern kann ich mit diesem Muster noch nicht vollständig erklären.

**hubz** sieht nach demselben Muster aus (45 von 45 Trades im Plus, Einstieg immer 32 bis 33 SOL, Haltedauer exakt 12 Sekunden). In der Nacht habe ich aber keinen einzigen Trade von hubz erfasst, das bleibt also eine Vermutung.

### Was das für das Ziel bedeutet

Die Gewinne von motioncat kommen nicht aus besserem Trading, sondern daraus, dass er der Dev ist und andere Käufer als Ausstieg benutzt. Das kann man nicht "nachhandeln", und einen Bot, der Coins erstellt, um sie auf Käufer abzuladen, baue ich nicht. Nützlich ist die Erkenntnis trotzdem: als Filter, damit unser Bot nicht selbst der Käufer ist, an den solche Devs verkaufen.

## 2. Die anderen Wallets in der Nacht

| Wallet | Abgeschlossene Trades | Gewinner | Ergebnis |
|---|---|---|---|
| theo | 3 | 0 | −2,32 SOL (Käufe um 3 SOL, gehalten 35 bis 555 s) |
| beny | 1 | 0 | −2,93 SOL |
| hubz | 0 | – | keine Trades erfasst |

Das sind sehr wenige Trades und sagen über die langfristige Leistung nichts aus. Sie zeigen nur, dass auch diese Wallets in einem zufälligen Zeitfenster verlieren.

## 3. Wer startet die Coins überhaupt?

Aus 10.103 echten Launches in allen Mitschnitten:

- 3.497 verschiedene Ersteller
- 709 davon haben mindestens zwei Coins gestartet, zusammen **7.315 Launches (72 %)**
- die aktivsten Serien-Devs kommen auf 200 bis 360 Coins
- häufige Dev-Anteile wie 0 %, 0,21 %, 0,35 %, 3,42 % und 15,17 % wiederholen sich wie Schablonen

Der mittlere Kursverlauf ab 40 Sekunden nach dem Launch ist in jeder Gruppe negativ (−2 % bis −20 %). Nur 15 bis 40 % der Coins erreichen danach noch +25 %.

## 4. Neuer Filter im Bot und Backtest

Neu eingebaut:

- **Serien-Dev-Filter:** Coins von Erstellern, die im Beobachtungszeitraum schon einen Coin gestartet haben, werden nicht gekauft (`max_creator_prior_launches`).
- **Blacklist:** bekannte Dump-Devs werden nie gekauft (`blacklist_creators`, motioncat steht drin).

Backtest über alle Mitschnitte (1,19 Mio. Ereignisse), Einsatz 0,05 SOL pro Trade:

| Variante | Trades | Gewinner | Ergebnis |
|---|---|---|---|
| ohne Dev-Filter | 23 | 21,7 % | −0,0952 SOL |
| mit Serien-Dev-Filter und Blacklist | 21 | 23,8 % | −0,0873 SOL |
| mit Filter, aber lockerer Einstieg (8 Käufer, 15 s) | 98 | 18,4 % | −0,2869 SOL |

Der Filter hat 6.539 Launches als Serien-Dev aussortiert. Das Ergebnis wird etwas besser, **bleibt aber negativ**. Bei 21 Trades ist der Unterschied auch statistisch nicht belastbar. Es gibt bis jetzt keine Einstellung, die im Paper-Trading Gewinn macht.

## 4a. Live-Paper-Ergebnis der Nacht

Neben dem Backtest lief der Sniper auch live im Paper-Modus mit (vier Läufe seit gestern Abend, noch ohne den neuen Dev-Filter):

| Lauf | Trades | Gewinner | Ergebnis |
|---|---|---|---|
| Abend 1 | 1 | 0 | −0,0235 SOL |
| Abend 2 | 9 | 0 | −0,1031 SOL |
| 03:01 bis 04:58 Uhr | 2 | 0 | −0,0276 SOL |
| 04:58 bis 06:25 Uhr | 2 | 0 | −0,0288 SOL |
| **Summe** | **14** | **0** | **−0,1830 SOL** |

Häufigste Ablehnungsgründe: Dev unbekannt (Launch nur aus Trades rekonstruiert, 4.782 Mal in den zwei Morgenläufen), zu wenig Käufer (5.537), Dev hat verkauft (601), Dev hält zu viel (310), Market Cap zu hoch (288).

Dass rund drei Viertel der Launches am Morgen nur aus Trades rekonstruiert werden konnten, zeigt, wie lückenhaft der kostenlose Datenzugang ist.

## 5. Einschränkungen der Daten

- Lücke von 22:49 bis 03:01 Uhr: nach der Nutzungspause wurde die Cloud-Maschine abgeräumt, die Aufzeichnung lief erst ab 03:01 Uhr wieder durchgehend bis 06:25 Uhr.
- Der kostenlose Solana-Zugang hat die Verbindung 107 bis 324 Mal pro zwei Stunden getrennt, dabei gehen Trades verloren.
- Der Serien-Dev-Filter kennt nur Launches, die der Bot selbst gesehen hat. Eine echte Dev-Historie braucht einen besseren Datenzugang.

## 6. Wie es sinnvoll weitergeht

1. Dev-Historie pro Ersteller aus der Chain laden (wie viele Coins, wie schnell verkauft) und daraus eine automatische Blacklist bauen.
2. Länger und lückenlos im Paper-Modus sammeln, damit Ergebnisse belastbar werden.
3. Erst wenn eine Einstellung über mehrere Tage im Paper-Modus im Plus ist, über kleine echte Beträge reden.

Dafür brauche ich:

- einen kostenlosen **Helius-API-Key** (stabilerer Datenstrom, echte Trade-Historie von theo)
- eine **Maschine, die durchläuft** (eigener Rechner oder kleiner Server), weil diese Cloud-Umgebung nur läuft, solange ich aktiv arbeite
