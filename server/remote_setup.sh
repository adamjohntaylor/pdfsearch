#!/usr/bin/env bash
# PDFSearch on the UniMelb research VM: (re)install after every deploy. Idempotent; run as attaylo.
#   bash ~/pdfsearch/server/remote_setup.sh
# Creates the venv, installs the requirements plus gunicorn, writes config/config.json from
# server/config.server.json if there is none yet (paths there are "~/..." = this account's home) (so later edits on the VM survive a deploy),
# installs the systemd --user service (gunicorn under /pdfsearch) and the 2-hourly index timer,
# then checks the service answers. Apache wiring and Tesseract need sudo once: server_bootstrap.sh.
set -euo pipefail
SLUG="pdfsearch"
APP_DIR="$HOME/$SLUG"
SERVICE="$SLUG.service"
cd "$APP_DIR"
chmod -R u+rwX "$APP_DIR"        # files copied from Windows can arrive read-only
rm -rf app/__pycache__

# --- configuration ----------------------------------------------------------
if [ ! -f config/config.json ]; then
    cp server/config.server.json config/config.json
    echo "Wrote config/config.json from server/config.server.json (edit it there, not in the repository)."
elif grep -q '"/home/attaylo/' config/config.json && [ "$HOME" != /home/attaylo ]; then
    # The first template (8 Nov 2026) guessed the home folder; mend a config written from it.
    sed -i 's#"/home/attaylo/#"~/#g' config/config.json
    echo "Rewrote /home/attaylo/... paths in config/config.json as ~/... (the home folder is $HOME)."
fi
PORT=$(python3 -c "import json;print(json.load(open('config/config.json')).get('port',8095))")
DB=$(python3 -c "import json,os;print(os.path.expanduser(json.load(open('config/config.json'))['db']))")
ROOTS=$(python3 -c "import json,os;print(' '.join(os.path.expanduser(r) for r in json.load(open('config/config.json'))['roots']))")
mkdir -p "$(dirname "$DB")" || { echo "Cannot create $(dirname "$DB"); check \"db\" in config/config.json."; exit 1; }
for r in $ROOTS; do mkdir -p "$r" || { echo "Cannot create $r; check \"roots\" in config/config.json."; exit 1; }; done

# --- Python environment -------------------------------------------------------
if [ ! -x .venv/bin/pip ]; then
    rm -rf .venv
    python3 -m venv .venv || { echo "python3-venv is missing: run server_bootstrap.sh with sudo first."; exit 1; }
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r tools/PDFSearch-requirements.txt gunicorn
command -v tesseract >/dev/null 2>&1 || echo "NOTE: tesseract is not installed; OCR will be skipped until server_bootstrap.sh has run."

# --- systemd --user units ------------------------------------------------------
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/$SERVICE" <<EOF
[Unit]
Description=PDFSearch web server
After=network.target

[Service]
WorkingDirectory=$APP_DIR/app
Environment=SCRIPT_NAME=/$SLUG
Environment=PYTHONUNBUFFERED=1
ExecStart=$APP_DIR/.venv/bin/gunicorn --workers 1 --threads 4 --timeout 300 --bind 127.0.0.1:$PORT app:app
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF
# One gunicorn worker: the index job runs in a thread of the serving process and /status reports on
# it, exactly as on Windows; more workers would each hold their own INDEX_STATE. The threads keep
# pages answering while a job runs.

cat > "$HOME/.config/systemd/user/$SLUG-index.service" <<EOF
[Unit]
Description=PDFSearch unattended index update

[Service]
Type=oneshot
WorkingDirectory=$APP_DIR
ExecStart=/usr/bin/env bash $APP_DIR/server/auto-index.sh
EOF

cat > "$HOME/.config/systemd/user/$SLUG-index.timer" <<EOF
[Unit]
Description=PDFSearch index update, half past every hour

[Timer]
# Half past every hour (an unchanged collection costs a few seconds): the Windows mirror
# (install-sync-task.bat) runs on the hour every two hours, so whatever the VM's time zone each
# mirror is indexed within half an hour.
OnCalendar=*-*-* *:30:00
OnBootSec=10min
Persistent=true

[Install]
WantedBy=timers.target
EOF

systemctl --user daemon-reload
systemctl --user enable "$SERVICE" "$SLUG-index.timer" >/dev/null 2>&1 || true
systemctl --user restart "$SERVICE"
systemctl --user start "$SLUG-index.timer"
loginctl enable-linger "$USER" 2>/dev/null || echo "NOTE: enable-linger failed; the service would stop at logout."

# --- health check ---------------------------------------------------------------
for _ in 1 2 3 4 5 6 7 8 9 10; do
    if curl -sf "http://127.0.0.1:$PORT/$SLUG/help" >/dev/null; then
        echo "PDFSearch RUNNING on 127.0.0.1:$PORT (prefix /$SLUG); index: $DB; roots: $ROOTS"
        systemctl --user list-timers "$SLUG-index.timer" --no-pager | sed -n 2p
        exit 0
    fi
    sleep 1
done
echo "The service did not respond. Check: systemctl --user status $SERVICE ; journalctl --user -u $SERVICE -n 50"
exit 1
