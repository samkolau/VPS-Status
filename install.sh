#!/usr/bin/env bash
set -Eeuo pipefail

REQUESTED_WEB_SERVER="${VPS_STATUS_WEB_SERVER:-auto}"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --web-server)
      [[ $# -ge 2 ]] || { echo "Missing value for --web-server" >&2; exit 2; }
      REQUESTED_WEB_SERVER="$2"
      shift 2
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
  esac
done

log() { printf '[VPS-Status] %s\n' "$*"; }
die() { printf '[VPS-Status] ERROR: %s\n' "$*" >&2; exit 1; }

[[ "$EUID" -eq 0 ]] || die "Run as root, for example: curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | sudo bash"

case "$REQUESTED_WEB_SERVER" in
  auto|apache|nginx) ;;
  *) die "Web server must be auto, apache, or nginx." ;;
esac

SCRIPT_PATH="${BASH_SOURCE[0]:-}"
PROJECT_ROOT=""
if [[ -n "$SCRIPT_PATH" && "$SCRIPT_PATH" != "-" && -f "$SCRIPT_PATH" ]]; then
  PROJECT_ROOT="$(cd -- "$(dirname -- "$SCRIPT_PATH")" && pwd)"
fi
if [[ ! -f "$PROJECT_ROOT/collector/collector.py" || ! -f "$PROJECT_ROOT/web/index.html" ]]; then
  command -v apt-get >/dev/null 2>&1 || die "apt-get is required for one-command installation."
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y ca-certificates curl tar
  INSTALL_REF="${VPS_STATUS_REF:-main}"
  TMP_ROOT="$(mktemp -d)"
  trap 'rm -rf "$TMP_ROOT"' EXIT
  ARCHIVE="$TMP_ROOT/source.tar.gz"
  curl -fL --retry 3 "https://github.com/samkolau/VPS-Status/archive/refs/heads/$INSTALL_REF.tar.gz" -o "$ARCHIVE"
  tar -xzf "$ARCHIVE" -C "$TMP_ROOT"
  SOURCE_DIR="$(find "$TMP_ROOT" -mindepth 1 -maxdepth 1 -type d -name 'VPS-Status-*' -print -quit)"
  [[ -n "$SOURCE_DIR" ]] || die "Could not locate the downloaded source archive."
  bash "$SOURCE_DIR/install.sh" --web-server "$REQUESTED_WEB_SERVER"
  exit $?
fi

. /etc/os-release
case "${ID:-}" in
  ubuntu|debian) ;;
  *) die "Ubuntu and Debian are currently supported." ;;
esac

ARCH="$(uname -m)"
case "$ARCH" in
  aarch64|arm64|x86_64|amd64) ;;
  *) die "Unsupported architecture: $ARCH" ;;
esac

command -v apt-get >/dev/null 2>&1 || die "apt-get is required."

if [[ "$REQUESTED_WEB_SERVER" == "auto" ]]; then
  if systemctl is-active --quiet apache2; then
    WEB_SERVER="apache"
  elif systemctl is-active --quiet nginx; then
    WEB_SERVER="nginx"
  elif command -v apachectl >/dev/null 2>&1; then
    WEB_SERVER="apache"
  elif command -v nginx >/dev/null 2>&1; then
    WEB_SERVER="nginx"
  else
    WEB_SERVER="apache"
  fi
else
  WEB_SERVER="$REQUESTED_WEB_SERVER"
fi

export DEBIAN_FRONTEND=noninteractive
log "Selected web server: $WEB_SERVER"
if [[ "$WEB_SERVER" == "apache" ]]; then
  apt-get update
  apt-get install -y apache2 python3
else
  apt-get update
  apt-get install -y nginx python3
fi

getent group www-data >/dev/null || die "The www-data group is missing."
if ! getent group vps-status >/dev/null; then
  groupadd --system vps-status
fi
if ! id vps-status >/dev/null 2>&1; then
  useradd --system --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin --gid vps-status --groups www-data vps-status
else
  usermod --gid vps-status --append --groups www-data vps-status
fi

APP_DIR="/opt/vps-status"
CONFIG_DIR="/etc/vps-status"
STATE_DIR="/var/lib/vps-status"
PUBLIC_DIR="/var/lib/vps-status-public"
WEB_DIR="/var/www/vps-status"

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
install -o root -g root -m 0644 "$PROJECT_ROOT/web/assets/logo.svg" "$WEB_DIR/assets/logo.svg"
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
  log "Existing configuration found; preserving node identity and custom settings."
  python3 - "$CONFIG_DIR/config.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text(encoding="utf-8"))
data["refresh_interval_seconds"] = 3
tmp = path.with_suffix(".json.tmp")
tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
tmp.replace(path)
PY
  chown root:vps-status "$CONFIG_DIR/config.json"
  chmod 0640 "$CONFIG_DIR/config.json"
fi

install -o root -g root -m 0644 "$PROJECT_ROOT/systemd/vps-status-collector.service" /etc/systemd/system/vps-status-collector.service
install -o root -g root -m 0644 "$PROJECT_ROOT/systemd/vps-status-collector.timer" /etc/systemd/system/vps-status-collector.timer

if [[ "$WEB_SERVER" == "apache" ]]; then
  WEB_CONF="/etc/apache2/conf-available/vps-status.conf"
  ENABLED_CONF="/etc/apache2/conf-enabled/vps-status.conf"

  if [[ -e "$WEB_CONF" ]]; then
    grep -q "VPS-Status static dashboard" "$WEB_CONF" || die "$WEB_CONF exists but is not recognized as a VPS-Status configuration; refusing to overwrite it."
    cp -a "$WEB_CONF" "$WEB_CONF.bak.$(date +%Y%m%d%H%M%S)"
  fi

  # Older installations may have a regular copied file in conf-enabled.
  # Back it up and restore the standard a2enconf symlink so future upgrades
  # update the active configuration through conf-available.
  if [[ -e "$ENABLED_CONF" && ! -L "$ENABLED_CONF" ]]; then
    grep -q "VPS-Status static dashboard" "$ENABLED_CONF" || die "$ENABLED_CONF exists but is not recognized as a VPS-Status configuration; refusing to replace it."
    cp -a "$ENABLED_CONF" "$ENABLED_CONF.bak.$(date +%Y%m%d%H%M%S)"
    rm "$ENABLED_CONF"
  elif [[ -L "$ENABLED_CONF" ]]; then
    ENABLED_TARGET="$(readlink "$ENABLED_CONF")"
    [[ "$ENABLED_TARGET" == "../conf-available/vps-status.conf" ]] || die "$ENABLED_CONF is a symlink to an unexpected target ($ENABLED_TARGET); refusing to change it."
  fi

  install -o root -g root -m 0644 "$PROJECT_ROOT/apache/vps-status.conf" "$WEB_CONF"
  a2enconf vps-status >/dev/null
  a2enmod headers >/dev/null
  if ! apachectl configtest; then
    die "Apache configuration test failed. The previous configuration backup, if any, was preserved."
  fi
else
  WEB_CONF="/etc/nginx/conf.d/vps-status.conf"
  if [[ -e "$WEB_CONF" ]]; then
    grep -q "VPS-Status static dashboard" "$WEB_CONF" || die "$WEB_CONF exists but is not recognized as a VPS-Status configuration; refusing to overwrite it."
    cp -a "$WEB_CONF" "$WEB_CONF.bak.$(date +%Y%m%d%H%M%S)"
  fi
  # Disable only the untouched Debian/Ubuntu welcome-site symlink so this
  # standalone VPS-Status server can become the default for requests by IP.
  DEFAULT_SITE="/etc/nginx/sites-enabled/default"
  DEFAULT_TARGET="/etc/nginx/sites-available/default"
  if [[ -L "$DEFAULT_SITE" && -f "$DEFAULT_TARGET" ]] && grep -q 'index.nginx-debian.html' "$DEFAULT_TARGET" && grep -q 'root /var/www/html;' "$DEFAULT_TARGET"; then
    cp -a "$DEFAULT_SITE" "$DEFAULT_SITE.vps-status-backup.$(date +%Y%m%d%H%M%S)"
    rm "$DEFAULT_SITE"
    log "Disabled the stock Nginx welcome-site symlink; its source file was preserved."
  fi
  if grep -RqsE 'listen[[:space:]]+([^;]*[[:space:]])?80[[:space:]]+default_server' /etc/nginx/sites-enabled /etc/nginx/conf.d --exclude='vps-status.conf' 2>/dev/null; then
    die "Nginx already has another custom port-80 default_server. Choose Apache or review that virtual host before installing the standalone Nginx site."
  fi
  install -o root -g root -m 0644 "$PROJECT_ROOT/nginx/vps-status.conf" "$WEB_CONF"
  if ! nginx -t; then
    die "Nginx configuration test failed. The previous configuration backup, if any, was preserved."
  fi
fi

systemctl daemon-reload
systemctl enable --now vps-status-collector.timer
systemctl start vps-status-collector.service

if [[ "$WEB_SERVER" == "apache" ]]; then
  systemctl enable --now apache2
  systemctl reload apache2
else
  systemctl enable --now nginx
  systemctl reload nginx
fi

# Prefer the OCI instance metadata service; fall back to an external IPv4
# reflector for non-OCI hosts. Never print a guessed/private address as public.
PUBLIC_IP=""
if command -v curl >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
  OCI_VNICS="$(curl -fsS --connect-timeout 1 --max-time 2 -H "Authorization: Bearer Oracle" http://169.254.169.254/opc/v2/vnics/ 2>/dev/null || true)"
  if [[ -n "$OCI_VNICS" ]]; then
    PUBLIC_IP="$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(next((v.get("publicIp","") for v in d if v.get("publicIp")), ""))' <<< "$OCI_VNICS" 2>/dev/null || true)"
  fi
  if [[ -z "$PUBLIC_IP" ]]; then
    PUBLIC_IP="$(curl -4fsS --connect-timeout 2 --max-time 4 https://api.ipify.org 2>/dev/null || true)"
  fi
fi
if [[ "$PUBLIC_IP" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
  DASHBOARD_URL="http://$PUBLIC_IP/status/"
else
  DASHBOARD_URL="http://SERVER-IP/status/"
fi

log "Installation or upgrade completed."
log "Dashboard: $DASHBOARD_URL"
log "Live data: collector and browser refresh every 3 seconds."
log "Web server: $WEB_SERVER"
log "Directory listing is disabled; only the dashboard and current JSON snapshot are public."
log "No firewall rules, TLS certificates, existing virtual hosts, or unrelated services were changed."
log "Review /etc/vps-status/config.json if you want to change the display name or network interface."
