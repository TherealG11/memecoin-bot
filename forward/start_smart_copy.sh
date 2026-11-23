#!/bin/bash
# Startet den Live-Paper-Test neu, falls er nicht läuft. Endet automatisch am 30.11.2026 13:35 UTC.
cd "$(dirname "$0")/.."
END=1796045700
NOW=$(date +%s)
[ $NOW -ge $END ] && { echo "Testwoche vorbei"; exit 0; }
pgrep -f "forward.smart_copy_forward" >/dev/null && { echo "läuft schon"; exit 0; }
pip show websockets >/dev/null 2>&1 || pip install -q websockets
HOURS=$(python3 -c "print(($END-$NOW)/3600)")
setsid nohup python3 -u -m forward.smart_copy_forward --state-dir forward/smart_copy_state --hours $HOURS >> forward/smart_copy_state/log.txt 2>&1 < /dev/null &
echo "gestartet für $HOURS h"
