# Metric dictionary (preview)

All byte counters are stored as integer bytes. The browser formats units for display. Timestamps use UTC ISO-8601; presentation may use the viewer's locale or a configured timezone.

| Metric | Field | Unit | Source | Availability |
|---|---|---|---|---|
| CPU utilization | cpu.usage.value | percent | /proc/stat deltas | After two successful samples |
| CPU cores | cpu.logical_cores | count | Python OS interface | Usually available |
| Load average | cpu.load_average | load | /proc/loadavg | Linux |
| Memory total/used/available | memory.*_bytes | bytes | /proc/meminfo | Linux |
| Swap total/used/free | memory.swap_*_bytes | bytes | /proc/meminfo | Linux |
| Root filesystem total/used/available | filesystem.*_bytes | bytes | statvfs | Root mount |
| Filesystem usage | filesystem.usage_percent | percent | statvfs | Root mount |
| RX/TX cumulative bytes | network.counters.*_bytes | bytes | sysfs interface counters | Detected/configured interface |
| RX/TX rates | network.rates.* | Mbps and bytes/s | Counter deltas | After two samples |
| RX/TX errors and drops | network.counters.* | count | sysfs interface counters | Kernel interface statistics |
| Uptime | system.uptime_seconds | seconds | /proc/uptime | Linux |

## Important interpretation rules

- Host NIC RX/TX is not automatically equal to cloud billing usage.
- Do not add Docker bridge, veth, and physical interface counters together; that can double-count the same traffic.
- A counter decrease indicates a reset, interface recreation, or wrap; the rate for that interval is unavailable.
- CPU utilization is unavailable during the first sample.
- Missing values are null and have a status; they are not zero.
- The initial version measures the root filesystem only. It does not yet enumerate every mount point.
- Temperature, disk IO, per-core CPU, Docker, historical rollups, and cloud billing metrics are not implemented in this preview.
