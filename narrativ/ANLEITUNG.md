# Anleitung: Scanner mit Handy-Mitteilungen (ntfy)

## 1. Handy einrichten (5 Minuten)
1. App **ntfy** installieren (iPhone: App Store, Android: Play Store oder F-Droid).
2. In der App auf **+** tippen, ein Thema (Topic) eingeben, das niemand erraten kann, z. B. `amen-coins-7f3k2q9x`. Wer den Namen kennt, kann mitlesen, also nicht teilen. Abonnieren.
3. Mitteilungen der App erlauben (iPhone: Einstellungen > Mitteilungen > ntfy).
4. Test: im Browser `https://ntfy.sh/DEIN-TOPIC` öffnen oder auf dem Rechner `curl -d "Test" ntfy.sh/DEIN-TOPIC`. Es muss aufs Handy kommen.

## 2. Variante A: GitHub Actions (kein Server, sofort startklar, zeitlich begrenzt)
1. GitHub > Repo > Settings > Secrets and variables > Actions > **New repository secret**: Name `NTFY_TOPIC`, Wert dein Topic.
2. Repo > **Actions** > «Narrativ-Scanner (von Hand starten)» > **Run workflow**. Stichwort aus dem Post eintragen (oder leer lassen), Laufzeit z. B. 120 Minuten.
3. Es läuft am besten, wenn du es startest, **sobald ein Post viral geht**. Beende einen Lauf unter Actions > Cancel.
Grenzen: Läuft nur, wenn du es startest. Maximal ca. 5,5 Stunden pro Lauf. Private Repos haben rund 2000 Gratis-Minuten im Monat (ca. 33 Stunden).

## 3. Variante B: kleiner Server, läuft rund um die Uhr (ca. 4 bis 5 € im Monat)
Der Scanner braucht fast nichts (1 CPU, 512 MB reichen). Option: Hetzner Cloud CX22 (ca. 4 €/Monat) oder ein Oracle-Cloud «Always Free» (gratis, aber oft ausgebucht). Auf dem Server (Ubuntu):
```bash
sudo apt update && sudo apt install -y python3-venv git
git clone https://github.com/therealg11/memecoin-bot && cd memecoin-bot
python3 -m venv .venv && .venv/bin/pip install websockets httpx
NTFY_TOPIC=DEIN-TOPIC nohup .venv/bin/python -u -m narrativ.scanner > scanner.log 2>&1 &
```
Für Neustart nach Absturz: `narrativ/scanner.service` (systemd) verwenden.
Ein Thema aus einem aktuellen Post: Prozess beenden und mit `--thema "..."` neu starten.

## Meldung lesen
Jede Meldung enthält Original-Kandidat mit CA, Urteil, rote Signale, fehlende Daten. Immer NEIN bei einem roten Signal. Das JA gibst du selbst nach dem Check von Bundlern, X-Konto und @zachxbt/@bubblemaps. Danach Tagebuch-Eintrag.

## Telegram-Test mit GitHub Actions (kein Server)
1. Secret `NTFY_TOPIC` anlegen (siehe oben) und ntfy-App mit demselben Topic abonnieren.
2. GitHub, Repo, Actions, «Telegram-Tracker (von Hand starten)», Run workflow, Laufzeit 330.
3. Jeder Call kommt als «TEST, Kanal unbewährt» aufs Handy. Den Stand (Quoten pro Kanal) siehst du im Branch `tg-state`, Datei `BERICHT.txt`. Starte danach einfach wieder, der Stand wächst über mehrere Läufe weiter.
Zwischen den Läufen (ca. 30 Minuten Pause) werden Calls nicht erfasst. Rund 330 Minuten pro Lauf, ca. 6 Läufe pro Monat Gratis-Minuten bei 2000 Minuten.
