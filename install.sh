#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="/opt/vps-status"
CONFIG_DIR="/etc/vps-status"
STATE_DIR="/var/lib/vps-status"
PUBLIC_DIR="/var/lib/vps-status-public"
WEB_DIR="/var/www/vps-status"
APACHE_CONF="/etc/apache2/conf-available/vps-status.conf"

log() { printf '[VPS-Status] %s\n' "$*"; }
die() { printf '[VPS-Status] ERROR: %s\n' "$*" >&2; exit 1; }

[[ "$EUID" -eq 0 ]] || die "Run as root, for example: sudo bash install.sh"
[[ -f "$PROJECT_ROOT/collector/collector.py" ]] || die "Run this script from the VPS-Status repository directory."
[[ -f "$PROJECT_ROOT/web/index.html" ]] || die "Web files are missing."

. /etc/os-release
case "${ID:-}" in
  ubuntu|debian) ;;
  *) die "This preview installer supports Ubuntu and Debian only." ;;
esac

ARCH="$(uname -m)"
case "$ARCH" in
  aarch64|arm64|x86_64|amd64) ;;
  *) die "Unsupported architecture: $ARCH" ;;
esac

command -v apt-get >/dev/null 2>&1 || die "apt-get is required."
log "Installing required packages (Apache and Python 3)."
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y apache2 python3

if ! getent group www-data >/dev/null; then
  die "The www-data group is missing; this installer expects Debian/Ubuntu Apache."
fi

if ! getent group vps-status >/dev/null; then
  groupadd --system vps-status
fi
if ! id vps-status >/dev/null 2>&1; then
  useradd --system --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin --gid vps-status --groups www-data vps-status
else
  usermod --gid vps-status --append --groups www-data vps-status
fi

install -d -o root -g root -m 0755 "$APP_DIR"
install -d -o root -g vps-status -m 0750 "$CONFIG_DIR"
install -d -o vps-status -g vps-status -m 0700 "$STATE_DIR"
install -d -o vps-status -g www-data -m 2750 "$PUBLIC_DIR"
install -d -o root -g root -m 0755 "$WEB_DIR"

install -o root -g root -m 0644 "$PROJECT_ROOT/collector/collector.py" "$APP_DIR/collector.py"
install -o root -g root -m 0644 "$PROJECT_ROOT/web/index.html" "$WEB_DIR/index.html"
install -d -o root -g root -m 0755 "$WEB_DIR/assets"
install -o root -g root -m 0644 "$PROJECT_ROOT/web/assets/style.css" "$WEB_DIR/assets/style.css"
install -o root -g root -m 0644 "$PROJECT_ROOT/web/assets/app.js" "$WEB_DIR/assets/app.js"
install -d -o root -g root -m 0755 "$WEB_DIR/locales"
while IFS= read -r -d '' locale_file; do
  install -o root -g root -m 0644 "$locale_file" "$WEB_DIR/locales/"
done < <(find "$PROJECT_ROOT/web/locales" -maxdepth 1 -type f -name '*.json' -print0)

if [[ ! -f "$CONFIG_DIR/config.json" ]]; then
  NODE_ID="$(cat /proc/sys/kernel/random/uuid)"
  sed "s/change-me-to-a-unique-id/$NODE_ID/" "$PROJECT_ROOT/config/monitor.example.json" > "$CONFIG_DIR/config.json"
  chown root:vps-status "$CONFIG_DIR/config.json"
  chmod 0640 "$CONFIG_DIR/config.json"
else
  log "Existing configuration found; preserving it."
fi

install -o root -g root -m 0644 "$PROJECT_ROOT/systemd/vps-status-collector.service" /etc/systemd/system/vps-status-collector.service
install -o root -g root -m 0644 "$PROJECT_ROOT/systemd/vps-status-collector.timer" /etc/systemd/system/vps-status-collector.timer

if [[ -e "$APACHE_CONF" ]]; then
  die "$APACHE_CONF already exists. Review it manually; refusing to overwrite."
fi

install -o root -g root -m 0644 "$PROJECT_ROOT/apache/vps-status.conf" "$APACHE_CONF"
a2enconf vps-status >/dev/null
a2enmod headers >/dev/null

if ! apachectl configtest; then
  a2disconf vps-status >/dev/null || true
  rm -f "$APACHE_CONF"
  die "Apache configuration test failed. The VPS-Status Apache config was removed; existing sites were not reloaded."
fi

systemctl daemon-reload
systemctl enable --now vps-status-collector.timer
systemctl reload apache2

log "Installation completed."
log "Dashboard path: http://SERVER-IP/vps-status/"
log "Published snapshot: /vps-status/data/current.json"
log "No public control API was installed."
log "Review /etc/vps-status/config.json before exposing the dashboard to the Internet."
