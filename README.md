# VPS-Status

A lightweight, read-only VPS monitoring agent and static dashboard for Linux servers.

## Goals

- One codebase for ARM64 (aarch64) and AMD64 (x86_64).
- Independent host monitoring; no cloud-provider dependency.
- Optional cloud-provider integrations (OCI first).
- Static Apache dashboard; no PHP, Nginx, public control API, or Docker socket exposed to the web server.
- Multiple VPS can run the same agent independently. A future central view can aggregate sanitized data from multiple agents.
- Extensible dashboard localization, with Simplified Chinese as the default and English available.

## Current status

**0.1.0 — foundation / development preview**

The initial version focuses on local host metrics:
- CPU utilization and load averages
- Memory and swap
- Root filesystem usage
- Network RX/TX counters and calculated rates
- Uptime, kernel, architecture, hostname
- Atomic JSON publishing
- Chinese/English dashboard language switching with locale JSON files

Docker, long-term traffic accounting, alerts, OCI account-wide inventory/costs, and multi-node aggregation are planned modules and are not yet implemented.

## Dashboard languages

The dashboard defaults to Simplified Chinese (`zh-CN`) and can be switched to English (`en`) from the language selector. The selection is saved in browser local storage when available.

Translations live in `web/locales/`. See [web/locales/README.md](web/locales/README.md) to add another BCP 47 locale. Missing translation keys fall back to English.

## Supported platforms

- Ubuntu 24.04 LTS (primary target)
- Debian 12/13 (planned validation)
- Linux ARM64 and AMD64

The collector uses Python's standard library. No architecture-specific binary is required.

## Security model

The dashboard is static. It cannot run commands, restart services, modify configuration, or control containers. The collector does not expose a listening network port. The Apache account receives read-only access to a sanitized public JSON directory; it must never receive access to collector state, credentials, logs, or Docker's socket.

Do not expose private IPs, public IPs, usernames, process command lines, container environment variables, proxy credentials, or cloud API secrets in public data.

## Repository layout

- `collector/` — local metric collection
- `config/` — example configuration
- `systemd/` — service and timer units
- `web/` — static dashboard and locale files
- `docs/` — architecture and security notes
- `install.sh` — installer (review before running)

## Development

Run the collector manually on a Linux test host:

```bash
python3 collector/collector.py --config config/monitor.example.json --output ./data/current.json --state ./data/state.json
```

Open `web/index.html` through a local HTTP server and configure its data URL if needed. Browsers may block local file access to JSON when opening the HTML directly.

Run tests with:

```bash
python -m unittest discover -s tests -v
node --check web/assets/app.js
```

## Installation

An initial Ubuntu/Debian installer is available as a development preview. Review `install.sh` and `docs/installation.md` before running it. Do not use this preview on production VPS instances until it has passed testing on both ARM64 and AMD64.

## License

MIT. See [LICENSE](LICENSE).
