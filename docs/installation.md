# Installation preview

This installer is an initial development preview for Ubuntu and Debian on ARM64 and AMD64. Test it on a disposable VPS before production use.

## Install

Clone the repository and run the installer from its root:

```bash
git clone https://github.com/samkolau/VPS-Status.git
cd VPS-Status
sudo bash install.sh
```

The installer:
- installs Apache and Python 3 using apt if needed;
- creates a dedicated `vps-status` system account;
- installs the collector, static files, example configuration, and systemd units;
- configures a static-only Apache path at `/vps-status/`;
- enables a five-second systemd timer.

It does not configure HTTPS, change firewall rules, open ports, or modify existing Apache virtual hosts. Configure HTTPS separately before public exposure.

## Configuration

Review:

```
/etc/vps-status/config.json
```

Set a unique `node_id` and a useful `display_name`. The collector does not publish hostname by default. The current preview detects the default IPv4 route interface automatically; set `network_interface` explicitly if needed.

## Verification

```bash
systemctl status vps-status-collector.timer --no-pager
systemctl status vps-status-collector.service --no-pager
journalctl -u vps-status-collector.service -n 30 --no-pager
ls -l /var/lib/vps-status-public/current.json
```

Open:

```
http://SERVER-IP/vps-status/
```

Use HTTPS before making the page publicly accessible.

## Removal

A dedicated removal script will be added after the installer has been validated. Until then, do not delete directories manually if you have modified the configuration. Stop and disable the timer first, then review the installed files and Apache configuration before removing them.

## Upgrade

This preview installer intentionally refuses to overwrite an existing Apache configuration. Back up local changes and review release notes before upgrading. Automated in-place upgrades are not yet implemented.
