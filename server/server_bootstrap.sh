#!/usr/bin/env bash
# One-time wiring of PDFSearch on the UniMelb research VM; needs sudo. Run after the first deploy:
#   ssh -t attaylo@172.26.148.156 "sudo bash ~/pdfsearch/server/server_bootstrap.sh"
# Installs python3-venv, Tesseract and htpasswd; creates the Apache config that proxies
# https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/ to gunicorn and puts it behind a password
# (the index holds the full text of the collection, so the page must not be open to the world).
# Re-running is safe; use "--password" to change the password without touching anything else.
set -euo pipefail
SLUG="pdfsearch"
OWNER="${SUDO_USER:-attaylo}"
APP_DIR="$(getent passwd "$OWNER" | cut -d: -f6)/$SLUG"   # the account's real home, wherever it is
PORT=$(python3 -c "import json;print(json.load(open('$APP_DIR/config/config.json')).get('port',8095))")
CONF="/etc/apache2/conf-available/$SLUG.conf"
HTPASSWD="/etc/apache2/$SLUG.htpasswd"

if [ "$(id -u)" -ne 0 ]; then echo "Run with sudo."; exit 1; fi

if [ "${1:-}" != "--password" ]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get install -y -q python3-venv tesseract-ocr tesseract-ocr-eng apache2-utils >/dev/null
    echo "Installed python3-venv, tesseract-ocr, apache2-utils."

    # The port must not belong to another project (Aristides is 8090; QGIS, PostgreSQL and VNC have theirs).
    # (remote_setup.sh has normally started PDFSearch's own gunicorn on the port by now; that is fine.)
    if [ ! -f "$CONF" ] && ss -ltnp | awk -v p=":$PORT" '$4 ~ p"$"' | grep -q . \
       && ! ss -ltnp | awk -v p=":$PORT" '$4 ~ p"$"' | grep -q gunicorn; then
        echo "Port $PORT is already in use by something that is not PDFSearch. Change \"port\" in"
        echo "$APP_DIR/config/config.json, re-run remote_setup.sh, then this script."
        exit 1
    fi
    if grep -hs "127.0.0.1:$PORT" /etc/apache2/conf-available/*.conf | grep -v "/$SLUG" | grep -q .; then
        echo "Another Apache config already proxies to port $PORT; pick a different port."; exit 1
    fi

    cat > "$CONF" <<EOF
# PDFSearch: https://ataylor.apps.cloud.unimelb.edu.au/$SLUG/ -> gunicorn (systemd --user, $OWNER)
ProxyPass        /$SLUG http://127.0.0.1:$PORT/$SLUG
ProxyPassReverse /$SLUG http://127.0.0.1:$PORT/$SLUG
<Location /$SLUG>
    AuthType Basic
    AuthName "PDFSearch"
    AuthUserFile $HTPASSWD
    Require valid-user
</Location>
EOF
    a2enmod proxy proxy_http auth_basic authn_file authz_user >/dev/null
    a2enconf "$SLUG" >/dev/null
fi

if [ ! -f "$HTPASSWD" ] || [ "${1:-}" = "--password" ]; then
    echo "Choose the user name and password the browser will ask for at /$SLUG/."
    read -r -p "User name [$OWNER]: " U; U="${U:-$OWNER}"
    htpasswd -c "$HTPASSWD" "$U"
    chown root:www-data "$HTPASSWD"; chmod 640 "$HTPASSWD"
fi

apache2ctl configtest
systemctl reload apache2
echo "Apache proxies /$SLUG -> 127.0.0.1:$PORT with a password. Try https://ataylor.apps.cloud.unimelb.edu.au/$SLUG/"
