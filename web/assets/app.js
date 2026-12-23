(() => {
  "use strict";

  const DATA_URL = "./data/current.json";
  const REFRESH_MS = 5000;
  const byId = (id) => document.getElementById(id);

  function formatBytes(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return "Unavailable";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let amount = Number(value), index = 0;
    while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index++; }
    return amount.toFixed(index === 0 ? 0 : 2) + " " + units[index];
  }

  function formatRate(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return "Warming up";
    return Number(value) < 1 ? (Number(value) * 1000).toFixed(0) + " Kbps" : Number(value).toFixed(2) + " Mbps";
  }

  function formatDuration(seconds) {
    if (seconds === null || seconds === undefined) return "Unavailable";
    let s = Math.max(0, Math.floor(seconds));
    const days = Math.floor(s / 86400); s %= 86400;
    const hours = Math.floor(s / 3600); s %= 3600;
    const minutes = Math.floor(s / 60);
    return days + "d " + hours + "h " + minutes + "m";
  }

  function setMeter(id, value) {
    const el = byId(id);
    const n = Number(value);
    el.style.width = Number.isFinite(n) ? Math.max(0, Math.min(100, n)) + "%" : "0%";
  }

  function setText(id, value) {
    byId(id).textContent = value === null || value === undefined || value === "" ? "Unavailable" : String(value);
  }

  function render(data) {
    const node = data.node || {};
    const cpu = data.cpu || {};
    const mem = data.memory || {};
    const fs = data.filesystem || {};
    const net = data.network || {};
    const rates = net.rates || {};
    const counters = net.counters || {};

    setText("node-name", node.display_name || "VPS");
    setText("node-meta", [node.hostname, node.architecture].filter(Boolean).join(" · ") || "Host identity hidden");
    setText("architecture", node.architecture);
    setText("kernel", node.kernel);
    setText("cores", cpu.logical_cores);
    setText("load", cpu.load_average && cpu.load_average.status === "ok"
      ? [cpu.load_average.one, cpu.load_average.five, cpu.load_average.fifteen].map(v => Number(v).toFixed(2)).join(" / ")
      : null);

    const cpuValue = cpu.usage && cpu.usage.value;
    setText("cpu-value", cpuValue === null || cpuValue === undefined ? "Warming up" : Number(cpuValue).toFixed(1) + "%");
    setText("cpu-detail", cpu.usage && cpu.usage.status === "ok" ? "Current total utilization" : "Waiting for next sample");
    setMeter("cpu-meter", cpuValue);

    const memPct = mem.total_bytes ? mem.used_bytes / mem.total_bytes * 100 : null;
    setText("memory-value", memPct === null ? null : memPct.toFixed(1) + "%");
    setText("memory-detail", mem.total_bytes ? formatBytes(mem.used_bytes) + " / " + formatBytes(mem.total_bytes) : null);
    setMeter("memory-meter", memPct);
    setText("swap", mem.swap_total_bytes !== undefined ? formatBytes(mem.swap_used_bytes) + " / " + formatBytes(mem.swap_total_bytes) : null);

    setText("disk-value", fs.usage_percent === undefined || fs.usage_percent === null ? null : Number(fs.usage_percent).toFixed(1) + "%");
    setText("disk-detail", fs.total_bytes ? formatBytes(fs.used_bytes) + " / " + formatBytes(fs.total_bytes) : null);
    setMeter("disk-meter", fs.usage_percent);
    setText("uptime-value", formatDuration(data.system && data.system.uptime_seconds));

    setText("network-interface", net.interface_label || "Primary interface");
    setText("rx-rate", formatRate(rates.rx_mbps));
    setText("tx-rate", formatRate(rates.tx_mbps));
    setText("rx-total", "Total " + formatBytes(counters.rx_bytes));
    setText("tx-total", "Total " + formatBytes(counters.tx_bytes));

    setText("updated-at", data.collected_at ? new Date(data.collected_at).toLocaleString() : null);
    const age = data.collected_at ? Math.max(0, Math.floor((Date.now() - new Date(data.collected_at).getTime()) / 1000)) : null;
    setText("data-age", age === null ? "Data age: unavailable" : "Data age: " + age + "s");
    byId("connection-dot").className = "dot good";
    setText("connection-status", "Live snapshot");
  }

  async function refresh() {
    try {
      const response = await fetch(DATA_URL + "?_=" + Date.now(), { cache: "no-store", credentials: "omit" });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      render(data);
    } catch (error) {
      byId("connection-dot").className = "dot bad";
      setText("connection-status", "Data unavailable");
    }
  }

  refresh();
  window.setInterval(refresh, REFRESH_MS);
})();
