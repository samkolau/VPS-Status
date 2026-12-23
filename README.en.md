[简体中文](README.md) | **English**

# VPS-Status

A lightweight, read-only VPS monitoring agent and static dashboard for Linux servers.

## Goals

- One codebase for ARM64 (aarch64) and AMD64 (x86_64).
- Independent host monitoring; no cloud-provider dependency.
- Optional cloud-provider integrations (OCI first).
- Static Apache or Nginx dashboard; no PHP, public control API, or Docker socket exposed to the web server.
- Multiple VPS can run the same agent independently. A future central view can aggregate sanitized data from multiple agents.
- Extensible dashboard localization, with Simplified Chinese as the default and English available.

## Current status

**0.2.0 — automatic live dashboard installer (release candidate)**

The current release candidate provides:
- CPU utilization and load averages
- Memory and swap
- Root filesystem usage
- Network RX/TX counters and calculated rates
- Uptime, kernel, architecture, and optional hostname
- Atomic JSON publishing
- Chinese/English dashboard language switching
- Three-second collector scheduling and three-second browser refresh
- One-command Ubuntu/Debian installer with automatic Apache/Nginx detection
- Directory listing disabled and a read-only static web surface

Docker monitoring, long-term traffic accounting, alerts, OCI account-wide inventory/costs, and multi-node aggregation are planned modules and are not yet implemented.

## Dashboard languages

The dashboard defaults to Simplified Chinese (`zh-CN`) and can be switched to English (`en`). The selection is saved in browser local storage when available.

Translations live in `web/locales/`. See [web/locales/README.md](web/locales/README.md) to add another BCP 47 locale. Missing translation keys fall back to English.

## Supported platforms

- Ubuntu 24.04 LTS (primary target)
- Debian 12/13
- Linux ARM64 and AMD64

The collector uses Python's standard library. No architecture-specific binary is required.

## Security model

The dashboard is static and read-only. It cannot run commands, restart services, modify configuration, or control containers. The collector does not expose a listening network port. The web-server account receives read-only access to a sanitized public JSON directory; it must never receive access to collector state, credentials, logs, or Docker's socket. On Apache, VPS-Status security response headers (including its CSP) are scoped to `/status/` and do not affect other sites or reverse proxies on the same server.

Do not expose private IPs, public IPs, usernames, process command lines, container environment variables, proxy credentials, or cloud API secrets in public data.

## Installation

One-command installation on Ubuntu/Debian:

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | sudo bash
```

The installer uses an existing Apache or Nginx service when detected and installs Apache by default if neither exists. The dashboard is available at `http://SERVER-IP/status/`. Collector and browser refresh are both set to three seconds. See [installation and upgrade](docs/installation.md) for web-server selection, configuration, and limitations.

## Development

Run the collector manually on a Linux test host:

```bash
python3 collector/collector.py --config config/monitor.example.json --output ./data/current.json --state ./data/state.json
```

Run tests with:

```bash
python -m unittest discover -s tests -v
node --check web/assets/app.js
bash -n install.sh
```

## License

MIT. See [LICENSE](LICENSE).
