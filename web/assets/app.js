(() => {
  "use strict";

  const DATA_URL = "./data/current.json";
  const LOCALE_URL = "./locales/";
  const REFRESH_MS = 5000;
  const LANGUAGE_KEY = "vps-status-language";
  const SUPPORTED_LANGUAGES = ["zh-CN", "en"];
  const byId = (id) => document.getElementById(id);
  let language = "zh-CN";
  let messages = {};
  let fallbackMessages = {};

  async function loadMessages(locale) {
    const response = await fetch(LOCALE_URL + locale + ".json", { cache: "no-cache", credentials: "omit" });
    if (!response.ok) throw new Error("Locale HTTP " + response.status);
    return response.json();
  }

  function t(key, values = {}) {
    let value = messages[key] ?? fallbackMessages[key] ?? key;
    return String(value).replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
  }

  function applyTranslations() {
    document.documentElement.lang = language;
    document.querySelectorAll("[data-i18n]").forEach((element) => {
      const key = element.getAttribute("data-i18n");
      element.textContent = t(key);
    });
    byId("language-select").value = language;
    byId("language-select").setAttribute("aria-label", t("language"));
    document.title = t("pageTitle");
  }

  async function setLanguage(requested, persist = true) {
    const locale = SUPPORTED_LANGUAGES.includes(requested) ? requested : "zh-CN";
    try {
      if (!Object.keys(fallbackMessages).length) fallbackMessages = await loadMessages("en");
      messages = locale === "en" ? fallbackMessages : await loadMessages(locale);
      language = locale;
    } catch (error) {
      if (locale !== "en") {
        try {
          messages = fallbackMessages = await loadMessages("en");
          language = "en";
        } catch (_) {
          messages = {};
          language = "zh-CN";
        }
      }
    }
    if (persist) {
      try { window.localStorage.setItem(LANGUAGE_KEY, language); } catch (_) { /* Storage may be disabled. */ }
    }
    applyTranslations();
    if (window.lastSnapshot) render(window.lastSnapshot);
  }

  function formatBytes(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return t("unavailable");
    const units = ["B", "KB", "MB", "GB", "TB"];
    let amount = Number(value), index = 0;
    while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index++; }
    return new Intl.NumberFormat(language, { maximumFractionDigits: index === 0 ? 0 : 2 }).format(amount) + " " + units[index];
  }

  function formatRate(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return t("warmingUp");
    return Number(value) < 1
      ? new Intl.NumberFormat(language, { maximumFractionDigits: 0 }).format(Number(value) * 1000) + " Kbps"
      : new Intl.NumberFormat(language, { maximumFractionDigits: 2 }).format(Number(value)) + " Mbps";
  }

  function formatDuration(seconds) {
    if (seconds === null || seconds === undefined) return t("unavailable");
    let s = Math.max(0, Math.floor(seconds));
    const days = Math.floor(s / 86400); s %= 86400;
    const hours = Math.floor(s / 3600); s %= 3600;
    const minutes = Math.floor(s / 60);
    return t("duration", { days, hours, minutes });
  }

  function setMeter(id, value) {
    const el = byId(id);
    const n = Number(value);
    el.style.width = Number.isFinite(n) ? Math.max(0, Math.min(100, n)) + "%" : "0%";
  }

  function setText(id, value) {
    byId(id).textContent = value === null || value === undefined || value === "" ? t("unavailable") : String(value);
  }

  function render(data) {
    window.lastSnapshot = data;
    const node = data.node || {};
    const cpu = data.cpu || {};
    const mem = data.memory || {};
    const fs = data.filesystem || {};
    const net = data.network || {};
    const rates = net.rates || {};
    const counters = net.counters || {};

    setText("node-name", node.display_name || "VPS");
    setText("node-meta", [node.hostname, node.architecture].filter(Boolean).join(" · ") || t("identityHidden"));
    setText("architecture", node.architecture);
    setText("kernel", node.kernel);
    setText("cores", cpu.logical_cores);
    setText("load", cpu.load_average && cpu.load_average.status === "ok"
      ? [cpu.load_average.one, cpu.load_average.five, cpu.load_average.fifteen].map(v => Number(v).toFixed(2)).join(" / ")
      : null);

    const cpuValue = cpu.usage && cpu.usage.value;
    setText("cpu-value", cpuValue === null || cpuValue === undefined ? t("warmingUp") : Number(cpuValue).toFixed(1) + "%");
    setText("cpu-detail", cpu.usage && cpu.usage.status === "ok" ? t("currentUtilization") : t("waitingForSample"));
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

    setText("network-interface", net.interface_label || t("primaryInterface"));
    setText("rx-rate", formatRate(rates.rx_mbps));
    setText("tx-rate", formatRate(rates.tx_mbps));
    setText("rx-total", t("totalValue", { value: formatBytes(counters.rx_bytes) }));
    setText("tx-total", t("totalValue", { value: formatBytes(counters.tx_bytes) }));

    setText("updated-at", data.collected_at ? new Date(data.collected_at).toLocaleString(language) : null);
    const age = data.collected_at ? Math.max(0, Math.floor((Date.now() - new Date(data.collected_at).getTime()) / 1000)) : null;
    setText("data-age", age === null ? t("dataAgeUnavailable") : t("dataAge", { seconds: age }));
    byId("connection-dot").className = "dot good";
    setText("connection-status", t("liveSnapshot"));
  }

  async function refresh() {
    try {
      const response = await fetch(DATA_URL + "?_=" + Date.now(), { cache: "no-store", credentials: "omit" });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      render(data);
    } catch (error) {
      byId("connection-dot").className = "dot bad";
      setText("connection-status", t("dataUnavailable"));
    }
  }

  async function init() {
    let savedLanguage = "zh-CN";
    try {
      const stored = window.localStorage.getItem(LANGUAGE_KEY);
      if (stored && SUPPORTED_LANGUAGES.includes(stored)) savedLanguage = stored;
    } catch (_) { /* Storage may be disabled. */ }
    await setLanguage(savedLanguage, false);
    byId("language-select").addEventListener("change", (event) => setLanguage(event.target.value));
    await refresh();
    window.setInterval(refresh, REFRESH_MS);
  }

  init();
})();