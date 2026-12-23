# Installation and upgrade

VPS-Status supports Ubuntu and Debian on ARM64 and AMD64. The installer configures the collector, automatic refresh, and one web server. No manual Apache or Nginx configuration is normally required.

## One-command installation

Run as root, or use sudo:

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | sudo bash
```

The installer automatically selects the web server:
- Uses an active Apache installation when available.
- Otherwise uses an active Nginx installation when available.
- If neither is installed, installs Apache by default.

To explicitly choose a web server:

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | sudo env VPS_STATUS_WEB_SERVER=apache bash
```

Replace `apache` with `nginx` to select Nginx.

## Access the dashboard

Open:

```text
http://SERVER-IP/status/
```

The dashboard and collector both refresh every 3 seconds. The collector runs as a short-lived systemd service, scheduled by a systemd timer. It writes the published JSON directly to the web-readable data directory; no shell loop, copy command, cron job, or manually started terminal is needed.

The web server publishes only the static dashboard and the current JSON snapshot. Directory listing is disabled. The collector state and configuration remain outside the public web directory.

On Apache, VPS-Status security response headers (including its Content Security Policy) are scoped to the `/status/` URL space. They do not apply globally to other websites, applications, or reverse proxies hosted by the same Apache instance.

## Upgrade

Run the same one-command installer again. It updates the collector, dashboard, web-server configuration, and systemd units while preserving the existing node ID, display name, network interface, and other custom settings. The collection interval is updated to 3 seconds.

The installer backs up an existing VPS-Status web-server configuration before replacing it. It refuses to overwrite an unrelated configuration file. On Nginx, a pre-existing custom default server may need to be reviewed if it conflicts with the standalone VPS-Status server.

## Configuration

The main configuration is:

```text
/etc/vps-status/config.json
```

Change `display_name` to set the dashboard name. The collector does not publish the hostname by default. `network_interface` defaults to automatic detection of the IPv4 default-route interface.

## Verification

```bash
systemctl status vps-status-collector.timer --no-pager
systemctl status vps-status-collector.service --no-pager
journalctl -u vps-status-collector.service -n 30 --no-pager
stat /var/lib/vps-status-public/current.json
```

## Network and HTTPS notes

The installer does not change cloud security lists, provider firewalls, or host firewall rules. TCP port 80 must already be reachable for HTTP access. HTTPS requires a domain name and certificate and is not configured automatically by this installer.

## Removal

An automated removal command is not included yet. Do not delete files blindly; stop and disable the timer, then review the web-server configuration and data directories before removing them.
