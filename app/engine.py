"""Model loading, prediction, explanation and batch scoring for JalDrishti."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Dict, Iterable, List

import joblib
import pandas as pd

from thresholds import (PARAM_BY_KEY, PARAM_KEYS, band_map, label_from_values,
                        primary_driver, severity_score)

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "water_model.joblib"
METRICS_PATH = ROOT / "models" / "metrics.json"

# A clean reference sample used for the ablation explanation: every parameter sits
# comfortably inside the BIS acceptable band, so resetting any one feature to this
# value removes the reason that feature gives for calling the water unsafe.
REFERENCE: Dict[str, float] = {
    "ph": 7.2, "turbidity": 0.2, "tds": 220.0, "hardness": 110.0, "chloride": 25.0,
    "sulphate": 20.0, "nitrate": 3.0, "fluoride": 0.3, "iron": 0.03,
    "arsenic": 0.001, "coliform": 0.0,
}

ALIASES = {
    "ph": ["ph", "p_h", "ph_value"],
    "turbidity": ["turbidity", "turbidity_ntu", "ntu"],
    "tds": ["tds", "total_dissolved_solids", "total dissolved solids"],
    "hardness": ["hardness", "total_hardness", "hardness_mg_l"],
    "chloride": ["chloride", "cl", "chloride_mg_l"],
    "sulphate": ["sulphate", "sulfate", "so4"],
    "nitrate": ["nitrate", "no3", "nitrate_no3"],
    "fluoride": ["fluoride", "f"],
    "iron": ["iron", "fe"],
    "arsenic": ["arsenic", "as"],
    "coliform": ["coliform", "total_coliform", "coliform_cfu", "total coliform"],
}

_state: dict = {}


def _load() -> dict:
    if "bundle" not in _state:
        bundle = joblib.load(MODEL_PATH)
        metrics = json.loads(METRICS_PATH.read_text()) if METRICS_PATH.exists() else {}
        _state["bundle"] = bundle
        _state["metrics"] = metrics
    return _state


def model():
    return _load()["bundle"]["model"]


def metrics() -> dict:
    return _load()["metrics"]


def _predict_proba(values: Dict[str, float]) -> float:
    row = pd.DataFrame([{k: float(values[k]) for k in PARAM_KEYS}])
    return float(model().predict_proba(row)[0, 1])


def predict_many(rows: Iterable[Dict[str, float]]) -> List[float]:
    """Score a whole list of samples in one vectorised call."""
    frame = pd.DataFrame([{k: float(r[k]) for k in PARAM_KEYS} for r in rows])
    if frame.empty:
        return []
    return [float(x) for x in model().predict_proba(frame[PARAM_KEYS])[:, 1]]


def _fmt(value: float) -> str:
    if value == int(value) and abs(value) < 10000:
        return f"{int(value):,}"
    if abs(value) < 1:
        return f"{value:.4g}"
    return f"{value:,.1f}".rstrip("0").rstrip(".")


def _driver_sentence(key: str, value: float, band: str) -> str:
    p = PARAM_BY_KEY[key]
    unit = f" {p.unit}" if p.unit else ""
    if band == "fail":
        if p.permissible_high and p.permissible_high > 0:
            mult = value / p.permissible_high
            if mult >= 1.05:
                return (f"{p.label} is {_fmt(value)}{unit}, about {mult:.1f}× the "
                        f"BIS permissible limit of {_fmt(p.permissible_high)}{unit}.")
        if p.direction == "range":
            return f"{p.label} is {_fmt(value)}{unit}, outside the acceptable band of {p.limit_text()}."
        if not p.acceptable_high:
            return (f"{p.label} is {_fmt(value)}{unit}; any detectable level exceeds the "
                    f"BIS limit of 0{unit}.")
        return (f"{p.label} is {_fmt(value)}{unit}, {value / p.acceptable_high:.1f}× the "
                f"BIS limit of {_fmt(p.acceptable_high)}{unit}.")
    if band == "marginal":
        return (f"{p.label} is {_fmt(value)}{unit}, above the acceptable limit of "
                f"{_fmt(p.acceptable_high)}{unit} but inside the permissible limit of "
                f"{_fmt(p.permissible_high)}{unit} meant for use without an alternate source.")
    headroom = 100.0
    if p.direction == "range":
        lo, hi = p.acceptable_low or 0.0, p.acceptable_high or 0.0
        headroom = min(abs(value - lo), abs(value - hi)) / max(hi - lo, 1e-9) * 100
    elif p.acceptable_high:
        headroom = max(0.0, (p.acceptable_high - value) / p.acceptable_high * 100)
    return (f"{p.label} is {_fmt(value)}{unit}, within the acceptable limit of "
            f"{_fmt(p.acceptable_high)}{unit} with {headroom:.0f}% headroom left.")


def analyse(values: Dict[str, float], detail: bool = True) -> dict:
    values = {k: float(values[k]) for k in PARAM_KEYS}
    return _compose(values, _predict_proba(values), detail)


def analyse_many(rows: Iterable[Dict[str, float]], detail: bool = False) -> List[dict]:
    """Bulk scoring for batch uploads and the seeded demo history."""
    values_list = [{k: float(r[k]) for k in PARAM_KEYS} for r in rows]
    probs = predict_many(values_list)
    return [_compose(v, p, detail) for v, p in zip(values_list, probs)]


def _compose(values: Dict[str, float], proba: float, detail: bool) -> dict:
    bands = band_map(values)
    rule_unsafe = label_from_values(values) == 1
    severity = severity_score(values)

    # The published standard is the backstop: a sample that breaks a limit is
    # never reported as safe, whatever the model's probability says.
    unsafe = bool(proba >= 0.5 or rule_unsafe)
    risk = 100.0 * (0.35 * proba + 0.65 * severity)
    if unsafe:
        risk = max(risk, 52.0)
    else:
        risk = min(risk, 48.0)
    risk = int(round(min(max(risk, 0.0), 100.0)))

    if risk < 25:
        band_label, band_tone = "Low risk", "safe"
    elif risk < 50:
        band_label, band_tone = "Moderate risk", "caution"
    elif risk < 75:
        band_label, band_tone = "High risk", "high"
    else:
        band_label, band_tone = "Critical risk", "critical"

    params = []
    for key in PARAM_KEYS:
        p = PARAM_BY_KEY[key]
        params.append({
            "key": key,
            "label": p.label,
            "unit": p.unit,
            "value": values[key],
            "band": bands[key],
            "acceptable": p.acceptable_high,
            "permissible": p.permissible_high,
            "limit_text": p.limit_text(),
            "standard": p.bis_ref,
            "note": p.note,
        })

    result = {
        "verdict": "unsafe" if unsafe else "safe",
        "primary_driver": primary_driver(values),
        "risk": risk,
        "risk_band": band_label,
        "tone": band_tone,
        "probability": round(proba, 4),
        "rule_unsafe": rule_unsafe,
        "severity": round(severity, 3),
        "params": params,
        "failing": [p["key"] for p in params if p["band"] == "fail"],
        "marginal": [p["key"] for p in params if p["band"] == "marginal"],
    }

    if detail:
        result.update(explain(values, proba, bands, unsafe))
    return result


def explain(values: Dict[str, float], proba: float, bands: Dict[str, str], unsafe: bool) -> dict:
    """Local attribution by ablation: how much each parameter moves the probability.

    For each parameter we replace its measured value with a clean reference value,
    re-score the sample, and record the drop in unsafe probability. The drop is the
    contribution of that parameter to this particular verdict. This is model
    behaviour, not a claim about causation in the real world.
    """
    base = proba
    contributions = []
    for key in PARAM_KEYS:
        if abs(values[key] - REFERENCE[key]) < 1e-12:
            continue
        probe = dict(values)
        probe[key] = REFERENCE[key]
        delta = base - _predict_proba(probe)
        if delta > 0.001:
            contributions.append({
                "key": key,
                "label": PARAM_BY_KEY[key].label,
                "delta": round(delta, 4),
                "band": bands[key],
                "value": values[key],
                "sentence": _driver_sentence(key, values[key], bands[key]),
            })
    contributions.sort(key=lambda r: r["delta"], reverse=True)

    top = contributions[:4]
    if unsafe:
        failing = [PARAM_BY_KEY[k].label for k, b in bands.items() if b == "fail"]
        if failing:
            lead = ("Water is unsafe by the standard: " + " and ".join(failing)
                    + (" exceeds" if len(failing) == 1 else " exceed")
                    + " the BIS permissible limit.")
        else:
            lead = "Water is unsafe by the standard."
        if top:
            lead += " " + top[0]["sentence"]
    else:
        lead = "All 11 parameters are inside the BIS acceptable limits."
        marginal = [k for k, b in bands.items() if b == "marginal"]
        if marginal:
            names = ", ".join(PARAM_BY_KEY[k].label for k in marginal)
            lead += f" {names} is above the acceptable limit but within the permissible limit, so the supply should be improved where an alternate source exists."
        else:
            closest = min(
                (k for k in PARAM_KEYS),
                key=lambda k: _closeness(k, values[k]),
            )
            lead += " " + _driver_sentence(closest, values[closest], "pass")

    return {"drivers": top, "explanation": lead,
            "all_contributions": contributions}


def _closeness(key: str, value: float) -> float:
    from thresholds import closeness
    return closeness(key, value)


def read_batch_csv(raw: bytes) -> pd.DataFrame:
    """Parse an uploaded CSV and map its column headers onto our parameters."""
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Could not read that file as CSV: {exc}") from exc
    if df.empty:
        raise ValueError("The CSV has no data rows.")

    normalised = {str(c).strip().lower(): c for c in df.columns}
    mapping: Dict[str, str] = {}
    missing: List[str] = []
    for key, names in ALIASES.items():
        found = next((normalised[n] for n in names if n in normalised), None)
        if found is None:
            missing.append(PARAM_BY_KEY[key].label)
        else:
            mapping[key] = found
    if missing:
        raise ValueError(
            "Missing required column(s): " + ", ".join(missing)
            + ". Expected columns: " + ", ".join(PARAM_KEYS) + "."
        )

    out = pd.DataFrame()
    for key, col in mapping.items():
        out[key] = pd.to_numeric(df[col], errors="coerce")
    bad = out.isna().any(axis=1)
    if bad.any():
        raise ValueError(
            f"{int(bad.sum())} row(s) have a missing or non-numeric value in a required column."
        )
    # Keep any identifier columns the user provided for readability.
    for label in ("sample_id", "id", "location", "village", "source", "state"):
        if label in normalised:
            out[label if label != "id" else "sample_id"] = df[normalised[label]]
    return out


def score_batch(df: pd.DataFrame, limit: int = 500) -> List[dict]:
    if len(df) > limit:
        raise ValueError(f"This file has {len(df)} rows; the batch limit is {limit}.")
    rows = []
    values_list = [{k: float(row[k]) for k in PARAM_KEYS} for _, row in df.iterrows()]
    results = analyse_many(values_list)
    for (_, row), values, result in zip(df.iterrows(), values_list, results):
        rows.append({
            "sample_id": str(row.get("sample_id", "")) if "sample_id" in df.columns else "",
            "location": str(row.get("location", "")) if "location" in df.columns else "",
            "values": values,
            "verdict": result["verdict"],
            "risk": result["risk"],
            "risk_band": result["risk_band"],
            "failing": result["failing"],
            "prob": result["probability"],
        })
    return rows


def sample_presets() -> List[dict]:
    """Four realistic examples shown as one-click cards on the home page."""
    return [
        {
            "id": "municipal",
            "name": "Municipal tap water, Pune",
            "hint": "Treated surface supply after chlorination",
            "values": {"ph": 7.31, "turbidity": 0.4, "tds": 268, "hardness": 146,
                       "chloride": 38, "sulphate": 27, "nitrate": 6.4, "fluoride": 0.34,
                       "iron": 0.05, "arsenic": 0.0016, "coliform": 0},
        },
        {
            "id": "arsenic",
            "name": "Handpump, arsenic-affected block",
            "hint": "Groundwater from the Ganga plain",
            "values": {"ph": 7.62, "turbidity": 1.2, "tds": 418, "hardness": 238,
                       "chloride": 62, "sulphate": 25, "nitrate": 11, "fluoride": 0.58,
                       "iron": 1.42, "arsenic": 0.041, "coliform": 6},
        },
        {
            "id": "nitrate",
            "name": "Open well, fertiliser belt",
            "hint": "Shallow agricultural well",
            "values": {"ph": 7.28, "turbidity": 3.6, "tds": 612, "hardness": 268,
                       "chloride": 121, "sulphate": 68, "nitrate": 71, "fluoride": 0.62,
                       "iron": 0.31, "arsenic": 0.005, "coliform": 44},
        },
        {
            "id": "saline",
            "name": "Borewell, coastal salinity",
            "hint": "Seawater ingress into the aquifer",
            "values": {"ph": 7.84, "turbidity": 1.6, "tds": 2380, "hardness": 560,
                       "chloride": 940, "sulphate": 248, "nitrate": 17, "fluoride": 0.92,
                       "iron": 0.36, "arsenic": 0.005, "coliform": 0},
        },
    ]
