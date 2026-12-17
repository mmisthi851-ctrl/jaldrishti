"""JalDrishti - AI Water Safety & Risk Intelligence.

FastAPI application. Serves the five screens and the JSON API used by them.
Run:  uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

# The app and the ml package sit side by side in the repository; make both
# importable whether uvicorn is started from the repo root or from app/.
_APP_DIR = Path(__file__).resolve().parent
for _p in (str(_APP_DIR), str(_APP_DIR.parent / "ml")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

import db
import engine
import geo
from thresholds import PARAM_BY_KEY, PARAM_KEYS, PARAMETERS, thresholds_payload

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"

app = FastAPI(title="JalDrishti", version="1.0.0",
              description="AI water safety and risk intelligence for SDG 6.")

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.on_event("startup")
def _startup() -> None:
    db.init()
    seed = 0
    seed += db.seed_demo_history()
    seed += db.seed_demo_reports()
    if seed:
        print(f"[JalDrishti] seeded {seed} simulated demo rows")


# ---------------------------------------------------------------- pages

def page(name: str) -> FileResponse:
    return FileResponse(STATIC / name, media_type="text/html")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return page("index.html")


@app.get("/batch", include_in_schema=False)
def batch_page() -> FileResponse:
    return page("batch.html")


@app.get("/reports", include_in_schema=False)
def reports_page() -> FileResponse:
    return page("reports.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard_page() -> FileResponse:
    return page("dashboard.html")


@app.get("/model", include_in_schema=False)
def model_page() -> FileResponse:
    return page("model.html")


# ---------------------------------------------------------------- schemas

class Sample(BaseModel):
    ph: float = Field(..., ge=0, le=14)
    turbidity: float = Field(..., ge=0)
    tds: float = Field(..., ge=0)
    hardness: float = Field(..., ge=0)
    chloride: float = Field(..., ge=0)
    sulphate: float = Field(..., ge=0)
    nitrate: float = Field(..., ge=0)
    fluoride: float = Field(..., ge=0, le=25)
    iron: float = Field(..., ge=0)
    arsenic: float = Field(..., ge=0, le=5)
    coliform: float = Field(..., ge=0, le=100000)

    def values(self) -> Dict[str, float]:
        return {k: float(getattr(self, k)) for k in PARAM_KEYS}


class AnalyzeIn(Sample):
    location: Optional[str] = None
    state: Optional[str] = None


class ReportIn(Sample):
    location: str = Field(..., min_length=2, max_length=120)
    state: str = Field(..., min_length=2, max_length=60)
    reporter: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=600)
    symptoms: List[str] = Field(default_factory=list)

    @field_validator("symptoms")
    @classmethod
    def _cap(cls, v: List[str]) -> List[str]:
        return [s.strip()[:60] for s in v if s and s.strip()][:6]


# ---------------------------------------------------------------- api

@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "app": "JalDrishti", "model": engine.metrics().get("model"),
            "trained_at": engine.metrics().get("trained_at")}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": engine.sample_presets()}


@app.get("/api/thresholds")
def thresholds() -> dict:
    return {"parameters": thresholds_payload()}


@app.get("/api/model")
def model_card() -> dict:
    m = engine.metrics()
    driver_labels = {p.key: p.label for p in PARAMETERS}
    return {
        "metrics": m,
        "labels": driver_labels,
        "reference": engine.REFERENCE,
    }


@app.post("/api/analyze")
def analyze(payload: AnalyzeIn) -> dict:
    result = engine.analyse(payload.values())
    top = (result.get("primary_driver") or {}).get("key")
    db.add_analysis("single", payload.location, payload.state, result["risk"],
                    result["verdict"] == "unsafe", top, payload.values())
    result["logged"] = True
    return result


@app.post("/api/batch")
async def batch_upload(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    if len(raw) > 4_000_000:
        raise HTTPException(413, "That file is larger than 4 MB.")
    try:
        frame = engine.read_batch_csv(raw)
        rows = engine.score_batch(frame)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    batch_id = db.add_batch(file.filename or "samples.csv", rows)
    unsafe = sum(1 for r in rows if r["verdict"] == "unsafe")
    avg = round(sum(r["risk"] for r in rows) / len(rows), 1) if rows else 0
    failing: Dict[str, int] = {}
    for r in rows:
        for k in r["failing"]:
            failing[k] = failing.get(k, 0) + 1
    order = sorted(failing.items(), key=lambda kv: -kv[1])

    for r in rows:
        db.add_analysis("batch", r.get("location") or (file.filename or "batch"), None,
                        r["risk"], r["verdict"] == "unsafe",
                        r["failing"][0] if r["failing"] else None, r["values"])

    return {
        "batch_id": batch_id,
        "filename": file.filename,
        "rows": rows,
        "summary": {
            "total": len(rows),
            "unsafe": unsafe,
            "safe": len(rows) - unsafe,
            "unsafe_pct": round(100 * unsafe / len(rows), 1) if rows else 0,
            "avg_risk": avg,
            "failing": [{"key": k, "label": PARAM_BY_KEY[k].label, "count": c,
                         "pct": round(100 * c / len(rows), 1)} for k, c in order],
        },
        "download": f"/api/batch/{batch_id}/csv",
    }


@app.get("/api/batch/{batch_id}/csv")
def batch_csv(batch_id: int) -> StreamingResponse:
    import sqlite3
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM batches WHERE id=?", (batch_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No batch with that id.")
    rows = json.loads(row["results"])
    buf = io.StringIO()
    writer = csv.writer(buf)
    header = ["sample_id", "location", *PARAM_KEYS, "verdict", "risk", "risk_band",
              "unsafe_probability", "failing_parameters"]
    writer.writerow(header)
    for r in rows:
        writer.writerow([r.get("sample_id", ""), r.get("location", ""),
                         *[r["values"][k] for k in PARAM_KEYS],
                         r["verdict"], r["risk"], r["risk_band"], r["prob"],
                         ";".join(r["failing"])])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="jaldrishti_batch_{batch_id}_results.csv"'},
    )


@app.get("/api/reports")
def get_reports(limit: int = 100) -> dict:
    rows = db.list_reports(limit=min(max(limit, 1), 300))
    for r in rows:
        r.update(geo.project(r["lat"], r["lon"]))
        r["params"] = {k: v for k, v in r["params"].items() if k in PARAM_KEYS}
    return {"reports": rows}


@app.post("/api/reports")
def create_report(payload: ReportIn) -> dict:
    result = engine.analyse(payload.values())
    top = (result.get("primary_driver") or {}).get("key")
    lat, lon = _state_centroid(payload.state)
    # Nudge each pin away from the state centroid so pins in one district fan out.
    import hashlib
    seed = int(hashlib.sha1(f"{payload.location}|{payload.state}".encode()).hexdigest()[:6], 16)
    lat += ((seed % 13) - 6) / 22.0
    lon += ((seed // 13 % 13) - 6) / 22.0
    rid = db.add_report(
        payload.reporter or "Anonymous", payload.location, payload.state,
        lat, lon, payload.symptoms, payload.notes or "",
        result["risk"], result["verdict"] == "unsafe", top, payload.values(),
    )
    if payload.symptoms:
        db.add_analysis("report", payload.location, payload.state, result["risk"],
                        result["verdict"] == "unsafe", top, payload.values())
    return {"id": rid, "verdict": result["verdict"], "risk": result["risk"],
            "risk_band": result["risk_band"], "drivers": result["drivers"][:3],
            "explanation": result["explanation"],
            "failing": result["failing"], "marginal": result["marginal"]}


def _state_centroid(state: str) -> tuple[float, float]:
    for name, lat, lon, _ in db.STATES:
        if name.lower() == state.lower():
            return lat, lon
    return 22.0, 79.0


@app.get("/api/stats")
def stats() -> dict:
    data = db.stats()
    labels = {p.key: p.label for p in PARAMETERS}
    data["labels"] = labels
    return data


@app.get("/api/export/analyses.csv")
def export_analyses() -> StreamingResponse:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT created_at, source, location, state, risk, unsafe, top_driver FROM analyses"
            " ORDER BY created_at DESC"
        ).fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["created_at", "source", "location", "state", "risk", "unsafe", "top_driver"])
    for r in rows:
        w.writerow([r["created_at"], r["source"], r["location"], r["state"],
                    r["risk"], r["unsafe"], r["top_driver"] or ""])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="jaldrishti_analyses.csv"'})


@app.exception_handler(RequestValidationError)
def validation_error(request, exc: RequestValidationError):  # noqa: ANN001, ARG001
    parts = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err.get("loc", [])[1:]) or "value"
        parts.append(f"{field}: {err.get('msg', 'invalid value')}")
    return JSONResponse(status_code=422, content={"detail": "; ".join(parts)})
