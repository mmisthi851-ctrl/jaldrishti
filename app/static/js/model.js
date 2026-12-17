// "How the model decides" page.

Chart.defaults.font.family = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
Chart.defaults.font.size = 11.5;
Chart.defaults.color = "#5c7480";
Chart.defaults.animation = false;

const GRID = "#e6eef0";

function metric(k, v, s) {
  return `<div class="metric"><div class="k">${k}</div><div class="v">${v}</div><div class="tiny muted">${s || ""}</div></div>`;
}

async function load() {
  const [{ parameters }, card] = await Promise.all([api("/api/thresholds"), api("/api/model")]);
  const m = card.metrics;
  const labels = card.labels;

  document.getElementById("trainedAt").textContent = `trained ${new Date(m.trained_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}`;

  document.getElementById("metricGrid").innerHTML = [
    metric("Accuracy", (m.accuracy * 100).toFixed(2) + "%", `${m.test_rows} held-out samples`),
    metric("ROC-AUC", m.roc_auc.toFixed(4), "discrimination on the test split"),
    metric("Precision", (m.precision * 100).toFixed(1) + "%", "of 'unsafe' calls, how many were right"),
    metric("Recall", (m.recall * 100).toFixed(1) + "%", "share of unsafe samples caught"),
    metric("F1 score", m.f1.toFixed(4), "balance of precision and recall"),
    metric("5-fold CV ROC-AUC", `${m.cv_roc_auc_mean.toFixed(4)} ± ${m.cv_roc_auc_std.toFixed(4)}`, "stability across re-splits"),
  ].join("");

  const c = m.confusion;
  document.getElementById("evalNote").innerHTML =
    `<b>Confusion matrix</b> — true safe ${c.tn}, false alarm ${c.fp}, missed unsafe ${c.fn}, true unsafe ${c.tp}. ` +
    `The model was trained on ${fmt(m.train_rows)} synthetic samples and tested on ${fmt(m.test_rows)} it had never seen. ` +
    `Brier score ${m.brier.toFixed(3)} (probability calibration; lower is better).`;

  document.getElementById("limitsList").innerHTML = document.getElementById("limitsList").innerHTML;

  // ROC curve
  const roc = m.roc_curve;
  new Chart(document.getElementById("rocChart"), {
    type: "line",
    data: {
      datasets: [
        {
          label: `Model (AUC ${m.roc_auc.toFixed(3)})`,
          data: roc.fpr.map((x, i) => ({ x, y: roc.tpr[i] })),
          borderColor: "#0a7d8e", backgroundColor: "rgba(63,192,200,.18)",
          borderWidth: 2.4, pointRadius: 0, fill: true, tension: 0,
        },
        {
          label: "Chance",
          data: [{ x: 0, y: 0 }, { x: 1, y: 1 }],
          borderColor: "#b9cdd2", borderDash: [5, 5], borderWidth: 1.4, pointRadius: 0,
        },
      ],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, boxHeight: 10, usePointStyle: true } } },
      scales: {
        x: { type: "linear", min: 0, max: 1, title: { display: true, text: "False positive rate" }, grid: { color: GRID } },
        y: { min: 0, max: 1, title: { display: true, text: "True positive rate" }, grid: { color: GRID } },
      },
    },
  });

  // Feature importance
  const imp = m.feature_importance.map((r) => ({ label: labels[r.key] || r.key, v: r.importance }));
  new Chart(document.getElementById("impChart"), {
    type: "bar",
    data: {
      labels: imp.map((r) => r.label),
      datasets: [{
        data: imp.map((r) => +(r.v * 100).toFixed(1)),
        backgroundColor: imp.map((_, i) => (i < 3 ? "#0a7d8e" : "#8fc7ce")),
        borderRadius: 4, maxBarThickness: 16,
      }],
    },
    options: {
      indexAxis: "y", responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${c.parsed.x}% of splits` } } },
      scales: { x: { beginAtZero: true, grid: { color: GRID }, title: { display: true, text: "% importance" } }, y: { grid: { display: false } } },
    },
  });

  // Threshold table
  const tbody = document.querySelector("#thresholdTable tbody");
  tbody.innerHTML = parameters.map((p) => {
    const acc = p.direction === "range"
      ? `${p.acceptable_low} – ${p.acceptable_high}`
      : `≤ ${p.acceptable_high}`;
    const perm = p.permissible_high !== null
      ? `≤ ${p.permissible_high}`
      : (p.direction === "range" ? "no relaxation" : "no relaxation");
    return `<tr>
      <td>${p.label}${p.unit ? `<div class="tiny muted">${p.unit}</div>` : ""}</td>
      <td class="n small">${acc}</td>
      <td class="small muted">${perm}</td>
      <td class="tiny ${p.health_based ? "" : "muted"}">${p.health_based ? "Health-based" : "Aesthetic / operational"}</td>
    </tr>`;
  }).join("");

  document.getElementById("modelCard").innerHTML = `
    <p><b>Model.</b> ${m.model}. Implemented with scikit-learn; served by FastAPI from a joblib file. No GPU, no external API.</p>
    <p><b>Features.</b> ${m.features.map((f) => labels[f] || f).join(", ")}.</p>
    <p><b>Training data.</b> ${fmt(m.dataset_rows)} synthetic samples, ${(m.unsafe_rate * 100).toFixed(1)}% labelled unsafe under the threshold rule. Generated from eight source profiles (municipal supply, safe groundwater, arsenic belt, fluoride belt, saline coastal, agricultural nitrate, industrial borewell, surface pond) with correlated parameters.</p>
    <p><b>Evaluation.</b> 80/20 stratified split; accuracy ${(m.accuracy * 100).toFixed(2)}%, ROC-AUC ${m.roc_auc.toFixed(4)}, precision ${(m.precision * 100).toFixed(1)}%, recall ${(m.recall * 100).toFixed(1)}%, F1 ${m.f1.toFixed(4)}. Cross-validated ROC-AUC ${m.cv_roc_auc_mean.toFixed(4)} ± ${m.cv_roc_auc_std.toFixed(4)}.</p>
    <p style="margin-bottom:0;"><b>Explanation method.</b> Local ablation: for each of the 11 parameters, the value is replaced with a clean reference value (pH 7.2, turbidity 0.2 NTU, TDS 220 mg/L, arsenic 0.001 mg/L, coliform 0), the sample is re-scored, and the change in unsafe probability is attributed to that parameter. Positive contributions are shown, largest first.</p>`;
}

document.addEventListener("DOMContentLoaded", () => {
  load().catch((e) => toast(e.message, true));
});
