// Community water-risk reports: submit, list and map.

const DEMO_VALUES = {
  ph: 7.5, turbidity: 2.4, tds: 560, hardness: 240, chloride: 96, sulphate: 52,
  nitrate: 38, fluoride: 0.66, iron: 0.42, arsenic: 0.022, coliform: 18,
};

const SYMPTOMS = ["Diarrhoea", "Vomiting", "Fever", "Stomach pain", "Skin lesions",
  "Weakness", "Joint pain", "Yellow-brown teeth", "Blue-ish lips in an infant", "None reported"];

const STATES = ["Andhra Pradesh", "Assam", "Bihar", "Gujarat", "Jharkhand", "Karnataka",
  "Kerala", "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan", "Tamil Nadu",
  "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal"];

const TONE = { safe: "#157f4d", caution: "#a97600", high: "#b7561f", critical: "#b02c2c" };
const LABELS = Object.fromEntries(PARAMS.map(([k, label]) => [k, label]));

let allReports = [];

function build() {
  const sel = document.getElementById("state");
  sel.innerHTML = '<option value="">Select a state</option>' + STATES.map((s) => `<option>${s}</option>`).join("");

  document.getElementById("symptomBox").innerHTML = SYMPTOMS.map((s) => `
    <label class="small" style="display:flex;align-items:center;gap:6px;background:#f6fafb;border:1px solid var(--line);padding:5px 10px;border-radius:7px;cursor:pointer;">
      <input type="checkbox" value="${s}"> ${s}
    </label>`).join("");

  document.getElementById("paramGrid").innerHTML = PARAMS.map(([key, label, unit]) => `
    <div>
      <label class="field" for="rp_${key}">${label}${unit ? `<span class="unit">${unit}</span>` : ""}</label>
      <input type="number" step="any" min="0" id="rp_${key}" value="${DEMO_VALUES[key]}" required>
    </div>`).join("");
}

function readValues() {
  const out = {};
  for (const [key] of PARAMS) out[key] = parseFloat(document.getElementById(`rp_${key}`).value);
  return out;
}

function dotFor(r) {
  const color = r.unsafe ? (r.risk >= 75 ? TONE.critical : TONE.high)
                         : (r.risk >= 25 ? TONE.caution : TONE.safe);
  return `<div class="dot" style="left:${r.left}%;top:${r.top}%;" title="${r.location}">
    <i style="background:${color}"></i>
    <span class="tip">${r.location} · risk ${r.risk}</span>
  </div>`;
}

function renderList() {
  const box = document.getElementById("listView");
  document.getElementById("reportCount").textContent = `(${allReports.length})`;
  if (!allReports.length) {
    box.innerHTML = '<p class="muted small">No reports yet.</p>';
    return;
  }
  box.innerHTML = allReports.map((r) => `
    <div class="report-item">
      <div class="row" style="justify-content:space-between;gap:10px;">
        <div class="loc">${r.location}</div>
        <span class="badge ${r.unsafe ? (r.risk >= 75 ? "critical" : "high") : "safe"}">${r.unsafe ? "Unsafe" : "Safe"} · ${r.risk}/100</span>
      </div>
      <div class="tiny muted" style="margin-top:2px;">${r.state} · ${fmtTime(r.created_at)} · reported by ${r.reporter || "Anonymous"}</div>
      <div style="margin-top:5px;">${r.symptoms.map((s) => `<span class="sym">${s}</span>`).join("")}</div>
      ${r.notes ? `<div class="small" style="margin-top:6px;">${r.notes}</div>` : ""}
      ${r.top_driver ? `<div class="tiny muted" style="margin-top:5px;">Main driver: <b>${LABELS[r.top_driver] || r.top_driver}</b></div>` : ""}
    </div>`).join("");
}

function renderMap() {
  document.getElementById("dots").innerHTML = allReports.map(dotFor).join("");
}

async function loadReports() {
  try {
    const { reports } = await api("/api/reports");
    allReports = reports;
    renderList();
    renderMap();
  } catch (e) {
    toast(e.message, true);
  }
}

async function submit(ev) {
  ev.preventDefault();
  const btn = document.getElementById("submitBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Sending';
  try {
    const payload = {
      ...readValues(),
      location: document.getElementById("location").value.trim(),
      state: document.getElementById("state").value,
      reporter: document.getElementById("reporter").value.trim() || null,
      notes: document.getElementById("notes").value.trim() || null,
      symptoms: [...document.querySelectorAll("#symptomBox input:checked")].map((i) => i.value),
    };
    if (!payload.location || !payload.state) throw new Error("Add the village and the state.");
    const res = await postJSON("/api/reports", payload);
    const box = document.getElementById("reportResult");
    box.classList.remove("hide");
    document.getElementById("reportResultBody").innerHTML = `
      <div class="row" style="justify-content:space-between;">
        <div>
          <div class="badge ${res.verdict === "unsafe" ? (res.risk >= 75 ? "critical" : "high") : "safe"}">${res.verdict === "unsafe" ? "Unsafe" : "Safe"} · risk ${res.risk}/100</div>
          <div class="small" style="margin-top:8px;">${res.explanation}</div>
          ${res.drivers.length ? `<ul class="drivers" style="margin-top:10px;">${res.drivers.map((d) => `<li><div class="small">${d.sentence}</div><div class="bar hot"><i style="width:70%"></i></div></li>`).join("")}</ul>` : ""}
        </div>
      </div>
      <div class="tiny muted" style="margin-top:10px;">Report #${res.id} saved. It now appears in the list and on the map.</div>`;
    toast("Report submitted");
    await loadReports();
  } catch (err) {
    toast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Submit report";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  build();
  loadReports();
  document.getElementById("reportForm").addEventListener("submit", submit);
  document.getElementById("fillDemo").addEventListener("click", () => {
    for (const [k] of PARAMS) document.getElementById(`rp_${k}`).value = DEMO_VALUES[k];
  });
  const list = document.getElementById("btnList");
  const map = document.getElementById("btnMap");
  list.addEventListener("click", () => {
    list.classList.add("on"); map.classList.remove("on");
    document.getElementById("listView").classList.remove("hide");
    document.getElementById("mapView").classList.add("hide");
  });
  map.addEventListener("click", () => {
    map.classList.add("on"); list.classList.remove("on");
    document.getElementById("mapView").classList.remove("hide");
    document.getElementById("listView").classList.add("hide");
  });
});
