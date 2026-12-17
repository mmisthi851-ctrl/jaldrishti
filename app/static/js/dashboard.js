// Aggregate dashboard.

const TEAL = "#0a7d8e";
const AQUA = "#3fc0c8";
const DANGER = "#b02c2c";
const GRID = "#e6eef0";

Chart.defaults.font.family = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
Chart.defaults.font.size = 11.5;
Chart.defaults.color = "#5c7480";
Chart.defaults.animation = false;

function axis(title) {
  return {
    grid: { color: GRID, drawBorder: false },
    ticks: { color: "#5c7480" },
    border: { display: false },
    title: title ? { display: true, text: title, color: "#5c7480", font: { size: 11 } } : undefined,
  };
}

function render(s) {
  document.getElementById("kTotal").textContent = fmt(s.total);
  document.getElementById("kWeek").textContent = `${fmt(s.samples_week)} in the last 7 days`;
  document.getElementById("kUnsafe").textContent = `${s.unsafe_pct}%`;
  document.getElementById("kUnsafeS").textContent = `${fmt(s.unsafe)} samples flagged unsafe`;
  document.getElementById("kRisk").textContent = s.avg_risk;
  document.getElementById("kReports").textContent = fmt(s.reports.total);
  document.getElementById("kReportsS").textContent = `${s.reports.unsafe} unsafe · ${s.reports.symptoms.length} distinct symptoms`;
  document.getElementById("batchCount").textContent = fmt(s.batches.count);
  document.getElementById("batchRows").textContent = `${fmt(s.batches.rows)} samples scored in batch runs`;

  const src = s.sources || {};
  document.getElementById("sourceText").textContent =
    `${fmt(s.total)} screenings: ${fmt(src.single || 0)} single analyses, ${fmt(src.batch || 0)} from batch rows, ` +
    `${fmt(src.report || 0)} from community reports, ${fmt(src.demo || 0)} simulated history rows.`;

  const symptoms = (s.reports.symptoms || []).slice(0, 7);
  document.getElementById("symptomList").innerHTML = symptoms.length
    ? symptoms.map(([name, n]) => `<div class="row" style="justify-content:space-between;border-bottom:1px solid #eef4f5;padding:6px 0;">
        <span>${name}</span><b>${n}</b></div>`).join("")
    : '<p class="muted">No symptoms recorded yet.</p>';

  // ---- trend
  const trend = s.trend || [];
  new Chart(document.getElementById("trendChart"), {
    data: {
      labels: trend.map((t) => new Date(t.day + "T00:00:00Z").toLocaleDateString("en-IN", { day: "numeric", month: "short" })),
      datasets: [
        {
          type: "bar", label: "Samples screened",
          data: trend.map((t) => t.count),
          backgroundColor: "rgba(63,192,200,.55)", borderRadius: 4, maxBarThickness: 22,
          yAxisID: "y",
        },
        {
          type: "line", label: "Average risk",
          data: trend.map((t) => t.avg_risk),
          borderColor: DANGER, backgroundColor: DANGER, borderWidth: 2,
          pointRadius: 2, tension: 0.35, yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 10, boxHeight: 10, usePointStyle: true } },
        tooltip: { backgroundColor: "#0c2630", padding: 10 },
      },
      scales: {
        x: { ...axis(), grid: { display: false } },
        y: { ...axis("samples"), beginAtZero: true, position: "left" },
        y1: { ...axis("risk"), min: 0, max: 100, position: "right", grid: { display: false } },
      },
    },
  });

  // ---- risk bands
  const bands = s.risk_bands || {};
  const order = ["Low", "Moderate", "High", "Critical"];
  const colors = ["#157f4d", "#a97600", "#b7561f", "#b02c2c"];
  new Chart(document.getElementById("bandChart"), {
    type: "doughnut",
    data: {
      labels: order,
      datasets: [{
        data: order.map((b) => bands[b] || 0),
        backgroundColor: colors, borderColor: "#fff", borderWidth: 3, hoverOffset: 4,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false, cutout: "62%",
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 10, boxHeight: 10, usePointStyle: true, padding: 14 } },
        tooltip: { backgroundColor: "#0c2630", padding: 10 },
      },
    },
  });

  // ---- drivers
  const drivers = (s.top_drivers || []).map((d) => ({
    label: s.labels[d.key] || d.key, count: d.count,
  }));
  new Chart(document.getElementById("driverChart"), {
    type: "bar",
    data: {
      labels: drivers.map((d) => d.label),
      datasets: [{ label: "Samples", data: drivers.map((d) => d.count), backgroundColor: TEAL, borderRadius: 4, maxBarThickness: 18 }],
    },
    options: {
      indexAxis: "y", responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { backgroundColor: "#0c2630", padding: 10 } },
      scales: { x: { ...axis("samples"), beginAtZero: true }, y: { ...axis(), grid: { display: false } } },
    },
  });

  // ---- states
  const states = (s.by_state || []).slice(0, 9);
  new Chart(document.getElementById("stateChart"), {
    type: "bar",
    data: {
      labels: states.map((r) => r.state),
      datasets: [{
        label: "% unsafe", data: states.map((r) => r.unsafe_pct),
        backgroundColor: states.map((r) => (r.unsafe_pct >= 60 ? DANGER : r.unsafe_pct >= 35 ? "#c98700" : AQUA)),
        borderRadius: 4, maxBarThickness: 20,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0c2630", padding: 10,
          callbacks: { label: (c) => `${c.parsed.y}% unsafe · ${states[c.dataIndex].count} samples` },
        },
      },
      scales: {
        x: { ...axis(), grid: { display: false }, ticks: { maxRotation: 42, minRotation: 0, autoSkip: false, font: { size: 10.5 } } },
        y: { ...axis("% unsafe"), beginAtZero: true, max: 100 },
      },
    },
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  try {
    const s = await api("/api/stats");
    render(s);
  } catch (e) {
    toast(e.message, true);
  }
});
