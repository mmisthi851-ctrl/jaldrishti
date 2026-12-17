// Home page: single-sample analysis.

const DEFAULTS = {
  ph: 7.31, turbidity: 0.4, tds: 268, hardness: 146, chloride: 38, sulphate: 27,
  nitrate: 6.4, fluoride: 0.34, iron: 0.05, arsenic: 0.0016, coliform: 0,
};

const STATES = ["Andhra Pradesh", "Assam", "Bihar", "Gujarat", "Jharkhand", "Karnataka",
  "Kerala", "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan",
  "Tamil Nadu", "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal"];

function buildForm() {
  const grid = document.getElementById("paramGrid");
  grid.innerHTML = PARAMS.map(([key, label, unit]) => `
    <div>
      <label class="field" for="p_${key}">${label}${unit ? `<span class="unit">${unit}</span>` : ""}</label>
      <input type="number" step="any" min="0" id="p_${key}" name="${key}" value="${DEFAULTS[key]}" required>
    </div>`).join("");

  const sel = document.getElementById("state");
  sel.innerHTML = '<option value="">Select a state</option>' +
    STATES.map((s) => `<option>${s}</option>`).join("");
}

function valuesFromForm() {
  const out = {};
  for (const [key] of PARAMS) out[key] = parseFloat(document.getElementById(`p_${key}`).value);
  return out;
}

function fillForm(values) {
  for (const [key] of PARAMS) document.getElementById(`p_${key}`).value = values[key];
}

function ring(risk, tone) {
  const r = 54, c = 2 * Math.PI * r;
  const color = BAND_TONE[tone] || "#0a7d8e";
  const dash = (Math.min(Math.max(risk, 0), 100) / 100) * c;
  return `
    <div class="ring">
      <svg width="132" height="132" viewBox="0 0 132 132">
        <circle cx="66" cy="66" r="${r}" fill="none" stroke="#e8f0f2" stroke-width="11"/>
        <circle cx="66" cy="66" r="${r}" fill="none" stroke="${color}" stroke-width="11"
          stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${c.toFixed(1)}"/>
      </svg>
      <div class="num"><b style="color:${color}">${risk}</b><span>risk / 100</span></div>
    </div>`;
}

function render(res) {
  const card = document.getElementById("resultBody");
  const unsafe = res.verdict === "unsafe";
  const drivers = res.drivers || [];
  const maxDelta = Math.max(...drivers.map((d) => d.delta), 0.0001);

  const driverRows = drivers.length ? drivers.map((d) => `
    <li>
      <div>
        <b>${d.label}</b>
        <div class="tiny muted">${d.sentence}</div>
      </div>
      <div class="bar ${d.band === "fail" ? "hot" : ""}"><i style="width:${Math.max(6, (d.delta / maxDelta) * 100)}%"></i></div>
    </li>`).join("") : `<li class="small muted">No single parameter is pulling this sample towards unsafe.</li>`;

  card.innerHTML = `
    <div class="card-pad">
      <div class="verdict-top">
        ${ring(res.risk, res.tone)}
        <div>
          <div class="verdict-word ${unsafe ? "unsafe" : "safe"}">${unsafe ? "Unsafe for drinking" : "Safe to drink"}</div>
          <div class="row" style="gap:8px;">
            <span class="badge ${res.tone === "safe" ? "safe" : res.tone === "caution" ? "caution" : res.tone === "high" ? "high" : "critical"}">${res.risk_band}</span>
            <span class="tiny muted">model confidence ${((unsafe ? res.probability : 1 - res.probability) * 100).toFixed(1)}%</span>
          </div>
          <div class="tiny muted" style="margin-top:6px;">
            ${res.failing.length} failing · ${res.marginal.length} marginal · 11 parameters checked
          </div>
        </div>
      </div>

      <div class="explain">${res.explanation}</div>

      <h3 style="margin:20px 0 6px;font-size:.86rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);">What drove this verdict</h3>
      <ul class="drivers">${driverRows}</ul>
    </div>

    <div class="card-head"><h2 style="font-size:.9rem;">Parameter check against BIS IS 10500</h2></div>
    <div class="scroll-x">
      <table class="ptable">
        <thead><tr><th>Parameter</th><th class="right">Measured</th><th>Acceptable limit</th><th>Status</th></tr></thead>
        <tbody>
          ${res.params.map((p) => `
            <tr>
              <td>${p.label}</td>
              <td class="n right">${fmt(p.value)}${p.unit ? ` <span class="tiny muted">${p.unit}</span>` : ""}</td>
              <td class="small muted">${p.limit_text}</td>
              <td><span class="pill ${p.band}">${p.band === "pass" ? "Pass" : p.band === "marginal" ? "Marginal" : "Fail"}</span></td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>`;

  const badge = document.getElementById("loggedBadge");
  badge.classList.toggle("hide", !res.logged);
}

async function submit(ev) {
  ev.preventDefault();
  const btn = document.getElementById("analyseBtn");
  const hint = document.getElementById("formHint");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Analysing';
  try {
    const payload = valuesFromForm();
    const loc = document.getElementById("location").value.trim();
    const state = document.getElementById("state").value;
    if (loc) payload.location = loc;
    if (state) payload.state = state;
    const res = await postJSON("/api/analyze", payload);
    render(res);
    document.getElementById("resultCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    toast(err.message, true);
    hint.textContent = "Could not analyse that sample — check the values.";
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyse sample";
  }
}

async function initPresets() {
  try {
    const { samples } = await api("/api/samples");
    document.getElementById("presets").innerHTML = "";
    samples.forEach((s) => {
      const b = el(`<button type="button" class="preset"><b>${s.name}</b><span>${s.hint}</span></button>`);
      b.addEventListener("click", async () => {
        fillForm(s.values);
        const form = document.getElementById("sampleForm");
        form.dispatchEvent(new Event("submit", { cancelable: true }));
      });
      document.getElementById("presets").appendChild(b);
    });
  } catch (e) {
    console.warn(e);
  }
}

async function initStats() {
  try {
    const s = await api("/api/stats");
    document.getElementById("statSamples").textContent = fmt(s.total);
    document.getElementById("statUnsafe").textContent = `${s.unsafe_pct}%`;
    const m = await api("/api/model");
    document.getElementById("statAuc").textContent = m.metrics.roc_auc.toFixed(3);
    document.getElementById("statReports").textContent = fmt(s.reports.total);
  } catch (e) {
    console.warn(e);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  buildForm();
  initPresets();
  initStats();
  document.getElementById("sampleForm").addEventListener("submit", submit);
  document.getElementById("resetBtn").addEventListener("click", () => fillForm(DEFAULTS));
});
