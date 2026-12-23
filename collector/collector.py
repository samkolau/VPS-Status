#!/usr/bin/env python3
"""VPS-Status local Linux metrics collector (standard library only)."""

from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1


def read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def detect_default_interface() -> str | None:
    """Read the IPv4 default route without invoking shell commands."""
    try:
        for line in read_text("/proc/net/route").splitlines()[1:]:
            fields = line.split()
            if len(fields) > 3 and fields[1] == "00000000":
                flags = int(fields[3], 16)
                if flags & 0x1:
                    return fields[0]
    except (OSError, ValueError):
        pass
    return None


def read_net_counters(interface: str) -> dict[str, int]:
    base = Path("/sys/class/net") / interface / "statistics"
    return {
        "rx_bytes": int((base / "rx_bytes").read_text().strip()),
        "tx_bytes": int((base / "tx_bytes").read_text().strip()),
        "rx_packets": int((base / "rx_packets").read_text().strip()),
        "tx_packets": int((base / "tx_packets").read_text().strip()),
        "rx_errors": int((base / "rx_errors").read_text().strip()),
        "tx_errors": int((base / "tx_errors").read_text().strip()),
        "rx_dropped": int((base / "rx_dropped").read_text().strip()),
        "tx_dropped": int((base / "tx_dropped").read_text().strip()),
    }


def read_cpu_totals() -> dict[str, int]:
    line = read_text("/proc/stat").splitlines()[0]
    values = [int(value) for value in line.split()[1:]]
    # Count the first eight CPU fields only. guest/guest_nice are already
    # included in user/nice and must not be counted a second time.
    values = (values + [0] * 8)[:8]
    return {
        "total": sum(values),
        "idle": values[3] + values[4],
    }


def cpu_usage(previous: dict[str, Any] | None, current: dict[str, int]) -> dict[str, Any]:
    if not previous:
        return {"value": None, "unit": "%", "status": "warming_up"}
    delta_total = current["total"] - int(previous.get("total", current["total"]))
    delta_idle = current["idle"] - int(previous.get("idle", current["idle"]))
    if delta_total <= 0 or delta_idle < 0 or delta_idle > delta_total:
        return {"value": None, "unit": "%", "status": "counter_reset"}
    value = round((1.0 - delta_idle / delta_total) * 100.0, 2)
    return {"value": max(0.0, min(100.0, value)), "unit": "%", "status": "ok"}


def read_memory() -> dict[str, Any]:
    values: dict[str, int] = {}
    for line in read_text("/proc/meminfo").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            try:
                values[parts[0].rstrip(":")] = int(parts[1]) * 1024
            except ValueError:
                continue
    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    if total is None or available is None:
        return {"status": "unavailable", "total_bytes": None, "used_bytes": None, "available_bytes": None}
    swap_total = values.get("SwapTotal", 0)
    swap_free = values.get("SwapFree", 0)
    return {
        "status": "ok",
        "total_bytes": total,
        "used_bytes": max(0, total - available),
        "available_bytes": available,
        "cached_bytes": values.get("Cached"),
        "buffers_bytes": values.get("Buffers"),
        "swap_total_bytes": swap_total,
        "swap_used_bytes": max(0, swap_total - swap_free),
        "swap_free_bytes": swap_free,
    }


def read_filesystem(path: str) -> dict[str, Any]:
    try:
        stat = os.statvfs(path)
        total = stat.f_blocks * stat.f_frsize
        free = stat.f_bavail * stat.f_frsize
        used = max(0, total - stat.f_bfree * stat.f_frsize)
        inode_total = stat.f_files
        inode_free = stat.f_favail
        return {
            "status": "ok",
            "path_label": "root",
            "total_bytes": total,
            "used_bytes": used,
            "available_bytes": free,
            "usage_percent": round(used / total * 100, 2) if total else None,
            "inode_total": inode_total,
            "inode_used": max(0, inode_total - inode_free),
            "inode_usage_percent": round((inode_total - inode_free) / inode_total * 100, 2) if inode_total else None,
        }
    except OSError:
        return {"status": "unavailable", "total_bytes": None, "used_bytes": None, "available_bytes": None}


def read_network(interface: str, current: dict[str, int], previous: dict[str, Any] | None, elapsed: float) -> dict[str, Any]:
    result: dict[str, Any] = {"status": "ok", "interface_label": "primary", "counters": current, "rates": None}
    if previous and previous.get("interface") == interface and elapsed > 0:
        old = previous.get("network") or {}
        rx_delta = current["rx_bytes"] - int(old.get("rx_bytes", current["rx_bytes"]))
        tx_delta = current["tx_bytes"] - int(old.get("tx_bytes", current["tx_bytes"]))
        if rx_delta >= 0 and tx_delta >= 0:
            result["rates"] = {
                "rx_bytes_per_second": round(rx_delta / elapsed, 2),
                "tx_bytes_per_second": round(tx_delta / elapsed, 2),
                "rx_mbps": round(rx_delta * 8 / elapsed / 1_000_000, 3),
                "tx_mbps": round(tx_delta * 8 / elapsed / 1_000_000, 3),
                "status": "ok",
            }
        else:
            result["rates"] = {"status": "counter_reset", "rx_mbps": None, "tx_mbps": None}
    else:
        result["rates"] = {"status": "warming_up", "rx_mbps": None, "tx_mbps": None}
    return result



def update_monthly_traffic(
    state: dict[str, Any],
    interface: str | None,
    current: dict[str, int] | None,
    local_now: datetime | None = None,
) -> dict[str, Any]:
    """Accumulate RX/TX bytes for the current month in the host's local timezone."""
    now = local_now or datetime.now().astimezone()
    month_key = now.strftime("%Y-%m")
    previous = state.get("monthly_traffic")
    if not isinstance(previous, dict) or previous.get("month") != month_key:
        previous = {}
        rx_total = 0
        tx_total = 0
        previous_interface = None
        previous_counters = None
    else:
        rx_total = max(0, int(previous.get("rx_bytes", 0)))
        tx_total = max(0, int(previous.get("tx_bytes", 0)))
        previous_interface = previous.get("interface")
        previous_counters = previous.get("last_counters")

    last_counters = previous_counters
    stored_interface = previous_interface
    if interface and current:
        if stored_interface == interface and isinstance(last_counters, dict):
            rx_delta = current["rx_bytes"] - int(last_counters.get("rx_bytes", current["rx_bytes"]))
            tx_delta = current["tx_bytes"] - int(last_counters.get("tx_bytes", current["tx_bytes"]))
            # A reset affects only the current interval; never subtract from
            # the already accumulated monthly totals.
            if rx_delta >= 0:
                rx_total += rx_delta
            if tx_delta >= 0:
                tx_total += tx_delta
        # A new/changed interface or first run establishes a baseline only.
        last_counters = {"rx_bytes": current["rx_bytes"], "tx_bytes": current["tx_bytes"]}
        stored_interface = interface

    return {
        "month": month_key,
        "interface": stored_interface,
        "rx_bytes": rx_total,
        "tx_bytes": tx_total,
        "last_counters": last_counters,
    }


def atomic_json_write(path: Path, payload: dict[str, Any], mode: int = 0o640) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".vps-status-", suffix=".tmp", dir=str(path.parent))
    try:
        os.chmod(temp_name, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def collect(config: dict[str, Any], state: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    now = time.time()
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    interface = config.get("network_interface", "auto")
    if interface == "auto":
        interface = detect_default_interface()

    current_cpu = read_cpu_totals()
    elapsed = now - float(state.get("collected_epoch", now))
    cpu = cpu_usage(state.get("cpu"), current_cpu)

    try:
        load_values = [float(x) for x in read_text("/proc/loadavg").split()[:3]]
        load = {"status": "ok", "one": load_values[0], "five": load_values[1], "fifteen": load_values[2]}
    except (OSError, ValueError, IndexError):
        load = {"status": "unavailable", "one": None, "five": None, "fifteen": None}

    try:
        uptime = float(read_text("/proc/uptime").split()[0])
    except (OSError, ValueError, IndexError):
        uptime = None

    if interface:
        try:
            counters = read_net_counters(interface)
            network = read_network(interface, counters, state, elapsed)
        except (OSError, ValueError):
            network = {"status": "unavailable", "interface_label": "primary", "counters": None, "rates": None}
            counters = None
    else:
        network = {"status": "unavailable", "interface_label": "primary", "counters": None, "rates": None}
        counters = None

    monthly_traffic = update_monthly_traffic(state, interface, counters)
    if counters is not None:
        network["counters"] = dict(counters)
        network["counters"]["rx_bytes"] = monthly_traffic["rx_bytes"]
        network["counters"]["tx_bytes"] = monthly_traffic["tx_bytes"]
    else:
        network["counters"] = {
            "rx_bytes": monthly_traffic["rx_bytes"],
            "tx_bytes": monthly_traffic["tx_bytes"],
        }

    node_id = str(config.get("node_id") or "unconfigured")
    display_name = str(config.get("display_name") or "VPS")
    public_identity = bool(config.get("publish_public_identity", False))

    snapshot = {
        "schema_version": SCHEMA_VERSION,
        "node": {
            "id": node_id,
            "display_name": display_name,
            "hostname": socket.gethostname() if public_identity else None,
            "architecture": platform.machine(),
            "kernel": platform.release(),
        },
        "collected_at": timestamp,
        "collector": {"status": "ok", "version": "0.1.0"},
        "cpu": {"usage": cpu, "logical_cores": os.cpu_count(), "load_average": load},
        "memory": read_memory(),
        "filesystem": read_filesystem(str(config.get("filesystem_path", "/"))),
        "network": network,
        "system": {"uptime_seconds": round(uptime, 1) if uptime is not None else None},
    }

    new_state = {
        "collected_epoch": now,
        "cpu": current_cpu,
        "interface": interface,
        "network": counters,
        "monthly_traffic": monthly_traffic,
    }
    return snapshot, new_state


def load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else default
    except (OSError, json.JSONDecodeError):
        return default


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect read-only VPS metrics")
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--state", required=True)
    args = parser.parse_args()

    config_path = Path(args.config)
    output_path = Path(args.output)
    state_path = Path(args.state)
    config = load_json(config_path, {})
    if not config:
        print("Configuration is missing, invalid, or empty.", file=sys.stderr)
        return 2

    state = load_json(state_path, {})
    try:
        snapshot, new_state = collect(config, state)
        atomic_json_write(output_path, snapshot)
        atomic_json_write(state_path, new_state)
    except Exception as exc:  # Keep errors concise; do not dump config or environment.
        print(f"Collection failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
