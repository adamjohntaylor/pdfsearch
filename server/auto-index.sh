#!/usr/bin/env bash
# Unattended incremental index update on the VM, run by the systemd --user timer pdfsearch-index.timer
# (counterpart of tools\auto-index.bat). Output is appended to auto-index.log beside the index, rotated
# at about 1 MB as on Windows. The index lock makes it safe to coincide with an update started from
# the web page: whichever starts second reports "another index run is in progress" and stops.
set -u
cd "$(dirname "$0")/.."
LOGDIR=$(dirname "$(python3 -c "import json,os;print(os.path.expanduser(json.load(open('config/config.json'))['db']))")")
mkdir -p "$LOGDIR"
LOG="$LOGDIR/auto-index.log"
if [ -f "$LOG" ] && [ "$(stat -c %s "$LOG")" -gt 1000000 ]; then
    mv -f "$LOG" "$LOGDIR/auto-index.previous.log"
fi
echo "==== $(date '+%a %d %b %Y %H:%M:%S')" >> "$LOG"
exec .venv/bin/python app/indexer.py >> "$LOG" 2>&1
