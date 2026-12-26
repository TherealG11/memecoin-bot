#!/bin/bash
# Startet den Paper-Test "Rückfall bei grossen Coins" neu, falls er nicht läuft. Läuft 14 Tage ab Start.
cd "$(dirname "$0")/.."
pgrep -f "forward.comeback_forward" >/dev/null && { echo "läuft schon"; exit 0; }
mkdir -p forward/comeback_state
setsid nohup python3 -u -m forward.comeback_forward --state-dir forward/comeback_state --hours 336 >> forward/comeback_state/log.txt 2>&1 < /dev/null &
echo gestartet
