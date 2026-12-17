// Batch CSV analysis.

let selectedFile = null;

function setFile(file) {
  selectedFile = file;
  const label = document.getElementById("fileLabel");
  const btn = document.getElementById("runBtn");
  if (!file) {
    label.textContent = "No file selected";
    btn.disabled = true;
    return;
  }
  label.innerHTML = `<b>${file.name}</b> · ${(file.size / 1024).toFixed(1)} KB`;
  btn.disabled = false;
}

const LABELS = Object.fromEntries(PARAMS.map(([k, label]) => [k, label]));

function labelFor(key) {
  return LABELS[key] || key;
}

function pillFor(verdict, risk) {
  if (verdict === "safe") return '<span class="badge safe">Safe</span>';
  return `<span class="badge ${risk >= 75 ? "critical" : "high"}">Unsafe</span>`;
}

function render(data) {
  const s = data.summary;
  document.getElementById("results").classList.remove("hide");
  document.getElementById("batchFile").textContent = `· ${data.filename}`;
  document.getElementById("downloadLink").href = data.download;

  const topFail = s.failing.length ? `${s.failing[0].label}` : "None";
  document.getElementById("summaryGrid").innerHTML = `
    <div class="cell"><div class="k">Samples</div><div class="v">${s.total}</div><div class="tiny muted">scored in one run</div></div>
    <div class="cell"><div class="k">Unsafe</div><div class="v" style="color:var(--critical)">${s.unsafe}</div><div class="tiny muted">${s.unsafe_pct}% of the batch</div></div>
    <div class="cell"><div class="k">Average risk</div><div class="v">${s.avg_risk}</div><div class="tiny muted">out of 100</div></div>
    <div class="cell"><div class="k">Most common failure</div><div class="v" style="font-size:1.15rem">${topFail}</div><div class="tiny muted">${s.failing.length ? `${s.failing[0].pct}% of samples` : "no failures"}</div></div>`;

  const tbody = document.querySelector("#resultTable tbody");
  tbody.innerHTML = data.rows.map((r, i) => `
    <tr>
      <td class="muted">${i + 1}</td>
      <td class="mono small">${r.sample_id || `sample-${i + 1}`}</td>
      <td class="small">${r.location || "—"}</td>
      <td>${pillFor(r.verdict, r.risk)}</td>
      <td><b>${r.risk}</b></td>
      <td class="small">${r.failing.length ? r.failing.map(labelFor).join(", ") : '<span class="muted">none</span>'}</td>
      <td class="small">${r.values.ph}</td>
      <td class="small">${r.values.tds}</td>
      <td class="small">${r.values.nitrate}</td>
      <td class="small">${r.values.arsenic}</td>
    </tr>`).join("");
  document.getElementById("tableNote").textContent = `${s.total} rows · ${s.unsafe} unsafe`;
  document.getElementById("results").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function run() {
  if (!selectedFile) return;
  const btn = document.getElementById("runBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Scoring';
  try {
    const fd = new FormData();
    fd.append("file", selectedFile);
    const data = await api("/api/batch", { method: "POST", body: fd });
    render(data);
    toast(`Scored ${data.summary.total} samples`);
  } catch (err) {
    toast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyse file";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const dz = document.getElementById("dropzone");
  const input = document.getElementById("fileInput");
  input.addEventListener("change", () => setFile(input.files[0]));
  ["dragenter", "dragover"].forEach((ev) =>
    dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("hover"); }));
  ["dragleave", "drop"].forEach((ev) =>
    dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("hover"); }));
  dz.addEventListener("drop", (e) => {
    const f = e.dataTransfer.files[0];
    if (f) setFile(f);
  });
  document.getElementById("runBtn").addEventListener("click", run);
});
