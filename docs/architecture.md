# Architecture

## Design principles

1. **Agent first, cloud optional.** Every node collects its own OS metrics without requiring OCI credentials or cloud APIs.
2. **Portable.** Python standard library and Linux kernel interfaces support both aarch64 and x86_64.
3. **Read-only web tier.** Apache serves static assets and a sanitized JSON snapshot. There is no web application backend or command endpoint.
4. **Separate trust domains.** Collector state/config/logs are private. Apache can read only the published public snapshot.
5. **No implicit fleet trust.** Each node has a stable node ID and independent configuration. Central aggregation is a future opt-in feature.

## Data flow

Linux /proc and /sys
  -> local collector (systemd timer)
  -> validate and sanitize
  -> atomic JSON snapshot
  -> Apache static file serving
  -> browser dashboard (polls every 5 seconds)

The collector does not listen on a TCP or UDP port. Browser refreshes do not trigger collection.

## Initial metrics

| Metric | Source | Notes |
|---|---|---|
| CPU utilization | /proc/stat | Delta between successive samples; first sample is unavailable |
| Load average | /proc/loadavg | 1, 5, 15 minute values |
| Memory and swap | /proc/meminfo | Uses MemAvailable when present |
| Filesystem | Python os.statvfs | Root filesystem in first preview |
| Network counters | /sys/class/net/*/statistics | Default-route interface is detected unless configured |
| Network rate | Counter delta | Counter reset/interface change is handled as unavailable for that interval |
| Uptime | /proc/uptime | Seconds |
| Kernel/architecture | platform | Informational |

Network counters are host-interface counters. They are not automatically equivalent to cloud-provider billable egress. Docker bridge/veth counters must not be added to physical NIC totals.

## Public JSON

The published snapshot contains only approved display fields. It does not include IP addresses, usernames, process lists, command lines, environment variables, mount source paths, credentials, or cloud metadata.

Every snapshot includes:
- schema version
- node ID and display name (operator-configured)
- collection timestamp in UTC
- collector status and per-section availability
- metric values and units

Missing or unsupported values are null with a status, never silently converted to zero.

## Storage

The preview writes a current snapshot and a private state file. Long-term SQLite history, daily/monthly rollups, retention, and vnStat integration are future work. The state file is private and must not be placed under the Apache document root.

## Cloud integrations

OCI is an optional provider module. Each OCI account should use its own read-only identity and credentials. A node must remain fully functional if cloud credentials are absent or cloud APIs are unavailable. Account-wide usage/cost metrics must be labelled separately from per-instance NIC counters.

## Future multi-node model

Each agent remains autonomous. A future central dashboard may retrieve signed or authenticated, sanitized snapshots from each node. It must not provide remote shell, service control, file upload, or arbitrary URL-fetch functionality. Cross-account OCI integrations must use separate credentials and explicit account labels.
