"""SQLite storage for analyses, batch runs and community water-risk reports."""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(__file__).resolve().parent / "jaldrishti.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    source TEXT NOT NULL,              -- single | batch | demo
    location TEXT,
    state TEXT,
    risk INTEGER NOT NULL,
    unsafe INTEGER NOT NULL,
    top_driver TEXT,
    params TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at);

CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    filename TEXT NOT NULL,
    rows INTEGER NOT NULL,
    unsafe_rows INTEGER NOT NULL,
    avg_risk REAL NOT NULL,
    results TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    reporter TEXT,
    location TEXT NOT NULL,
    state TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    symptoms TEXT,
    notes TEXT,
    risk INTEGER NOT NULL,
    unsafe INTEGER NOT NULL,
    top_driver TEXT,
    params TEXT NOT NULL
);
"""

STATES = [
    ("Bihar", 25.61, 85.14, "Patna"),
    ("West Bengal", 22.57, 88.36, "Kolkata"),
    ("Uttar Pradesh", 26.85, 80.95, "Lucknow"),
    ("Rajasthan", 26.91, 75.79, "Jaipur"),
    ("Gujarat", 23.02, 72.57, "Ahmedabad"),
    ("Punjab", 30.90, 75.85, "Ludhiana"),
    ("Tamil Nadu", 13.08, 80.27, "Chennai"),
    ("Maharashtra", 18.52, 73.86, "Pune"),
    ("Odisha", 20.30, 85.82, "Bhubaneswar"),
    ("Andhra Pradesh", 16.51, 80.65, "Vijayawada"),
    ("Karnataka", 12.97, 77.59, "Bengaluru"),
    ("Kerala", 9.93, 76.27, "Kochi"),
    ("Madhya Pradesh", 23.26, 77.41, "Bhopal"),
    ("Jharkhand", 23.34, 85.31, "Ranchi"),
    ("Assam", 26.14, 91.74, "Guwahati"),
    ("Telangana", 17.39, 78.49, "Hyderabad"),
    ("Uttarakhand", 30.07, 78.27, "Dehradun"),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def add_analysis(source: str, location: str | None, state: str | None,
                 risk: int, unsafe: bool, top_driver: str | None,
                 params: Dict[str, float], created_at: str | None = None) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO analyses (created_at, source, location, state, risk, unsafe, top_driver, params)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (created_at or now_iso(), source, location, state, risk, int(unsafe),
             top_driver, json.dumps(params)),
        )
        return int(cur.lastrowid)


def add_batch(filename: str, rows: List[dict]) -> int:
    unsafe_rows = sum(1 for r in rows if r["verdict"] == "unsafe")
    avg = sum(r["risk"] for r in rows) / len(rows) if rows else 0
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO batches (created_at, filename, rows, unsafe_rows, avg_risk, results)"
            " VALUES (?,?,?,?,?,?)",
            (now_iso(), filename, len(rows), unsafe_rows, round(avg, 1), json.dumps(rows)),
        )
        return int(cur.lastrowid)


def add_report(reporter: str, location: str, state: str, lat: float, lon: float,
               symptoms: List[str], notes: str, risk: int, unsafe: bool,
               top_driver: str | None, params: Dict[str, float]) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO reports (created_at, reporter, location, state, lat, lon, symptoms, notes,"
            " risk, unsafe, top_driver, params) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (now_iso(), reporter, location, state, lat, lon, json.dumps(symptoms), notes,
             risk, int(unsafe), top_driver, json.dumps(params)),
        )
        return int(cur.lastrowid)


def list_reports(limit: int = 100) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM reports ORDER BY datetime(created_at) DESC LIMIT ?", (limit,)
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["symptoms"] = json.loads(d["symptoms"] or "[]")
        d["params"] = json.loads(d["params"] or "{}")
        out.append(d)
    return out


def stats() -> Dict[str, Any]:
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) c FROM analyses").fetchone()["c"]
        unsafe = conn.execute("SELECT COUNT(*) c FROM analyses WHERE unsafe=1").fetchone()["c"]
        avg = conn.execute("SELECT AVG(risk) a FROM analyses").fetchone()["a"] or 0
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
        week = conn.execute("SELECT COUNT(*) c FROM analyses WHERE created_at >= ?", (week_ago,)).fetchone()["c"]
        buckets = conn.execute(
            "SELECT CASE WHEN risk < 25 THEN 'Low' WHEN risk < 50 THEN 'Moderate'"
            " WHEN risk < 75 THEN 'High' ELSE 'Critical' END band, COUNT(*) c"
            " FROM analyses GROUP BY band"
        ).fetchall()
        drivers = conn.execute(
            "SELECT top_driver, COUNT(*) c FROM analyses WHERE top_driver IS NOT NULL"
            " AND top_driver != '' GROUP BY top_driver ORDER BY c DESC LIMIT 8"
        ).fetchall()
        trend = conn.execute(
            "SELECT substr(created_at,1,10) day, COUNT(*) c, SUM(unsafe) u, AVG(risk) a"
            " FROM analyses WHERE created_at >= ? GROUP BY day ORDER BY day",
            ((datetime.now(timezone.utc) - timedelta(days=20)).isoformat(timespec="seconds"),),
        ).fetchall()
        by_state = conn.execute(
            "SELECT state, COUNT(*) c, SUM(unsafe) u, AVG(risk) a FROM analyses"
            " WHERE state IS NOT NULL AND state != '' GROUP BY state ORDER BY c DESC LIMIT 12"
        ).fetchall()
        rep = conn.execute("SELECT COUNT(*) c, SUM(unsafe) u FROM reports").fetchone()
        rep_symptoms = conn.execute("SELECT symptoms FROM reports").fetchall()
        sources = conn.execute(
            "SELECT source, COUNT(*) c FROM analyses GROUP BY source"
        ).fetchall()
        batches = conn.execute(
            "SELECT COUNT(*) c, SUM(rows) r FROM batches"
        ).fetchone()

    symptom_counts: Dict[str, int] = {}
    for row in rep_symptoms:
        for s in json.loads(row["symptoms"] or "[]"):
            symptom_counts[s] = symptom_counts.get(s, 0) + 1

    return {
        "total": total,
        "unsafe": unsafe,
        "unsafe_pct": round(100 * (unsafe or 0) / total, 1) if total else 0,
        "avg_risk": round(avg, 1),
        "samples_week": week,
        "risk_bands": {r["band"]: r["c"] for r in buckets},
        "top_drivers": [{"key": r["top_driver"], "count": r["c"]} for r in drivers],
        "trend": [
            {"day": r["day"], "count": r["c"], "unsafe": r["u"] or 0, "avg_risk": round(r["a"] or 0, 1)}
            for r in trend
        ],
        "by_state": [
            {"state": r["state"], "count": r["c"], "unsafe": r["u"] or 0,
             "unsafe_pct": round(100 * (r["u"] or 0) / r["c"], 1), "avg_risk": round(r["a"] or 0, 1)}
            for r in by_state
        ],
        "reports": {"total": rep["c"] or 0, "unsafe": rep["u"] or 0,
                    "symptoms": sorted(symptom_counts.items(), key=lambda kv: -kv[1])},
        "sources": {r["source"]: r["c"] for r in sources},
        "batches": {"count": batches["c"] or 0, "rows": batches["r"] or 0},
    }


def seed_demo_history(force: bool = False) -> int:
    """Populate a realistic screening history so the dashboard is not empty.

    Every seeded row is tagged source='demo' and the UI labels the history as
    simulated. No row pretends to be a real field survey.
    """
    import pandas as pd
    from engine import analyse_many

    with connect() as conn:
        existing = conn.execute("SELECT COUNT(*) c FROM analyses").fetchone()["c"]
        if existing and not force:
            return 0

    data = pd.read_csv(ROOT / "data" / "water_quality_synthetic.csv")
    rng = random.Random(20261217)
    sample = data.sample(n=min(640, len(data)), random_state=17)

    weights = [4, 4, 3, 2, 2, 3, 2, 3, 2, 2, 2, 1, 1, 2, 1]  # relative volume per state
    states = [s for s, w in zip(STATES, weights) for _ in range(w)]

    base = datetime.now(timezone.utc)
    rows = []
    keys = ["ph", "turbidity", "tds", "hardness", "chloride", "sulphate",
            "nitrate", "fluoride", "iron", "arsenic", "coliform"]
    values_list = [{k: float(r[k]) for k in keys} for _, r in sample.iterrows()]
    results = analyse_many(values_list)
    for i, ((_, row), values, result) in enumerate(zip(sample.iterrows(), values_list, results)):
        state, lat, lon, city = rng.choice(states)
        top = (result.get("primary_driver") or {}).get("key") or ""
        # Spread over 20 days with a gentle weekday rhythm and more sampling in
        # the last week so the trend line has shape.
        days_ago = rng.choices(range(0, 21), weights=[6, 7, 6, 5, 5, 4, 4, 3, 4, 3, 3, 2, 3, 2, 2, 2, 2, 2, 2, 1, 1])[0]
        minute = rng.randint(0, 1439)
        ts = (base - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)
        ts = ts + timedelta(minutes=minute)
        rows.append((ts.isoformat(timespec="seconds"), "demo", f"{city}, {state}", state,
                     result["risk"], int(result["verdict"] == "unsafe"),
                     top or None, json.dumps(values)))

    with connect() as conn:
        conn.executemany(
            "INSERT INTO analyses (created_at, source, location, state, risk, unsafe, top_driver, params)"
            " VALUES (?,?,?,?,?,?,?,?)", rows
        )
    return len(rows)


def seed_demo_reports(force: bool = False) -> int:
    """A few illustrative community reports so the list and map have content."""
    import pandas as pd
    from engine import analyse

    with connect() as conn:
        existing = conn.execute("SELECT COUNT(*) c FROM reports").fetchone()["c"]
        if existing and not force:
            return 0

    data = pd.read_csv(ROOT / "data" / "water_quality_synthetic.csv")
    picks = {
        "arsenic_belt": ("Bhagalpur, Bihar", "Bihar", 25.24, 86.99,
                         ["Skin lesions", "Weakness", "Metallic taste"], "Two handpumps in the hamlet, both used for drinking.", 1, 0),
        "surface_pond": ("Nadia, West Bengal", "West Bengal", 23.47, 88.55,
                          ["Diarrhoea", "Vomiting", "Fever"], "The pond is also used for bathing.", 1, 500),
        "agricultural_nitrate": ("Ludhiana rural, Punjab", "Punjab", 30.90, 75.85,
                                  ["Blue-ish lips in an infant", "Vomiting"], "Shallow well beside cropland.", 1, 30),
        "fluoride_belt": ("Nalgonda, Telangana", "Telangana", 17.05, 79.27,
                           ["Joint pain", "Yellow-brown teeth"], "Fluorosis reported in three families.", 1, 0),
        "saline_coastal": ("Kutch, Gujarat", "Gujarat", 23.24, 69.67,
                            ["Salty taste", "Stomach upset"], "Borewell near the creek.", 1, 5),
        "industrial_borewell": ("Ranchi outskirts, Jharkhand", "Jharkhand", 23.34, 85.31,
                                 ["Metallic taste", "Staining"], "Borewell next to an industrial estate.", 1, 500),
        "groundwater_safe": ("Pune rural, Maharashtra", "Maharashtra", 18.52, 73.86,
                              ["None reported"], "Routine check after a new pipeline.", 0, 0),
        "municipal_treated": ("Kochi, Kerala", "Kerala", 9.93, 76.27,
                               ["None reported"], "Supply tested after mains repair.", 0, 0),
    }
    rows = []
    base = datetime.now(timezone.utc)
    for i, (profile, (loc, state, lat, lon, symptoms, notes, expect, max_coliform)) in enumerate(picks.items()):
        pool = data[data["source_profile"] == profile]
        # Pick a sample that matches the story the note tells (a "routine check"
        # that returns unsafe next to a complaint report would read as broken).
        pool = pool[(pool["unsafe"] == expect) & (pool["coliform"] <= max_coliform)]
        if profile == "arsenic_belt":
            # Keep the arsenic story arsenic-led: the highest-arsenic sample, where
            # iron (which travels with arsenic) is not the dominant hazard.
            pool = pool[pool["arsenic"] >= 0.02].sort_values("arsenic", ascending=False)
        sub = pool.sample(n=1, random_state=100 + i).iloc[0]
        # A report carries a village, not a state centroid: jitter so pins near the
        # same city do not sit exactly on top of each other.
        lat = lat + (0.18 if i % 2 else -0.14)
        lon = lon + (0.22 if i % 3 else -0.19)
        values = {k: float(sub[k]) for k in
                  ["ph", "turbidity", "tds", "hardness", "chloride", "sulphate",
                   "nitrate", "fluoride", "iron", "arsenic", "coliform"]}
        result = analyse(values, detail=False)
        top = (result.get("primary_driver") or {}).get("key")
        ts = base - timedelta(days=i * 2 + 1, hours=i)
        rows.append(("Community volunteer", loc, state, lat, lon, json.dumps(symptoms), notes,
                     result["risk"], int(result["verdict"] == "unsafe"), top,
                     json.dumps(values), ts.isoformat(timespec="seconds")))

    with connect() as conn:
        conn.executemany(
            "INSERT INTO reports (reporter, location, state, lat, lon, symptoms, notes, risk,"
            " unsafe, top_driver, params, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows
        )
    return len(rows)
