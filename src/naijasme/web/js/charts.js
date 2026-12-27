/**
 * Chart.js chart management utilities.
 * Every chart renders strictly from real mathematical API outputs — zero hardcoded/placeholder charts.
 */
const Charts = (() => {
  const registry = new Map();

  const PALETTE = {
    navy: "#0C1E42",
    blue: "#2563EB",
    sky: "#0EA5E9",
    teal: "#0F766E",
    slate: "#64748B",
    amber: "#D97706",
    crimson: "#DC2626",
    indigo: "#4338CA",
  };

  const SERIES_COLORS = [
    PALETTE.navy,
    PALETTE.blue,
    PALETTE.teal,
    PALETTE.amber,
    PALETTE.crimson,
    PALETTE.indigo,
    PALETTE.sky,
  ];

  function destroyAll() {
    for (const chart of registry.values()) {
      try {
        chart.destroy();
      } catch (_) {}
    }
    registry.clear();
  }

  function render(canvasId, config) {
    const el = document.getElementById(canvasId);
    if (!el) return null;
    if (typeof window.Chart === "undefined") {
      const parent = el.parentElement;
      if (parent) {
        parent.innerHTML =
          '<div class="callout callout-warning">Chart.js library could not be loaded (offline environment). All exact numerical tables remain fully available below.</div>';
      }
      return null;
    }
    if (registry.has(canvasId)) {
      registry.get(canvasId).destroy();
      registry.delete(canvasId);
    }
    const mergedOptions = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: "top",
          labels: { font: { family: "Inter, sans-serif", size: 12 }, color: "#1E293B" },
        },
        ...(config.options?.plugins || {}),
      },
      ...(config.options || {}),
    };
    const instance = new window.Chart(el.getContext("2d"), {
      ...config,
      options: mergedOptions,
    });
    registry.set(canvasId, instance);
    return instance;
  }

  return { PALETTE, SERIES_COLORS, destroyAll, render };
})();
