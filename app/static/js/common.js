// Shared helpers for every JalDrishti screen.

const PARAMS = [
  ["ph", "pH", ""],
  ["turbidity", "Turbidity", "NTU"],
  ["tds", "Total dissolved solids", "mg/L"],
  ["hardness", "Total hardness", "mg/L"],
  ["chloride", "Chloride", "mg/L"],
  ["sulphate", "Sulphate", "mg/L"],
  ["nitrate", "Nitrate (NO₃)", "mg/L"],
  ["fluoride", "Fluoride", "mg/L"],
  ["iron", "Iron", "mg/L"],
  ["arsenic", "Arsenic", "mg/L"],
  ["coliform", "Total coliform", "CFU/100 mL"],
];

const BAND_TONE = { safe: "#157f4d", caution: "#a97600", high: "#b7561f", critical: "#b02c2c" };

function fmt(n) {
  if (n === null || n === undefined) return "—";
  if (typeof n !== "number") return String(n);
  if (Number.isInteger(n) && Math.abs(n) >= 1) return n.toLocaleString("en-IN");
  if (Math.abs(n) < 1) return Number(n.toPrecision(3)).toString();
  return n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

function fmtTime(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
}

function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

let toastTimer = null;
function toast(msg, isError = false) {
  let box = document.querySelector(".toast");
  if (!box) {
    box = document.createElement("div");
    box.className = "toast";
    document.body.appendChild(box);
  }
  box.textContent = msg;
  box.classList.toggle("err", isError);
  box.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("show"), 4200);
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  let body = null;
  const text = await res.text();
  try { body = text ? JSON.parse(text) : null; } catch { body = { detail: text }; }
  if (!res.ok) {
    const msg = body && body.detail ? body.detail : `Request failed (${res.status})`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return body;
}

function postJSON(path, payload) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

function verdictBadge(verdict, risk) {
  const tone = verdict === "unsafe" ? (risk >= 75 ? "critical" : risk >= 55 ? "high" : "high") : "safe";
  const label = verdict === "unsafe" ? "Unsafe" : "Safe";
  return `<span class="badge ${tone}">${label}</span>`;
}

function riskBand(risk) {
  if (risk < 25) return ["Low", "safe"];
  if (risk < 50) return ["Moderate", "caution"];
  if (risk < 75) return ["High", "high"];
  return ["Critical", "critical"];
}

function markActiveNav() {
  const path = location.pathname.replace(/\/$/, "") || "/";
  document.querySelectorAll(".nav-links a").forEach((a) => {
    const href = a.getAttribute("href").replace(/\/$/, "") || "/";
    if (href === path) a.classList.add("active");
  });
}

document.addEventListener("DOMContentLoaded", markActiveNav);
