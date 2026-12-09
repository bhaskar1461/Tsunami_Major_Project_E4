"""FastAPI Decision-Support Console API for Tsunami-Generating Earthquake Classification."""

from __future__ import annotations

import json
import math
import sys
import threading
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import requests
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.inference import (
    ARTIFACTS_DIR,
    TsunamiPredictor,
    append_review_queue,
    load_review_queue,
    resolve_review_item,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
PLOTS_DIR = PROJECT_ROOT / "plots"
DATASET_SUMMARY_PATH = PROJECT_ROOT / "data" / "processed" / "dataset_summary.json"

AUDIT_RING_CAPACITY = 50
_AUDIT_LOCK = threading.Lock()
_AUDIT_LOG: deque[dict[str, Any]] = deque(maxlen=AUDIT_RING_CAPACITY)

app = FastAPI(
    title="Tsunami Early Classification Analyst Console (SNIST Batch E4)",
    version="1.1.0",
)

if PLOTS_DIR.exists():
    app.mount("/plots", StaticFiles(directory=str(PLOTS_DIR)), name="plots")

_PREDICTOR: TsunamiPredictor | None = None


def get_predictor() -> TsunamiPredictor:
    global _PREDICTOR
    if _PREDICTOR is None:
        _PREDICTOR = TsunamiPredictor(artifacts_dir=ARTIFACTS_DIR)
    return _PREDICTOR


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    try:
        pred = get_predictor()
        pred.predict_event(magnitude=8.0, depth_km=25.0, latitude=10.0, longitude=125.0, mechanism="thrust", enqueue_if_review=False)
    except FileNotFoundError:
        pass
    yield


app.router.lifespan_context = _lifespan


def _record_audit_entry(prediction: dict[str, Any]) -> None:
    entry = {
        "prediction_id": prediction["prediction_id"],
        "timestamp_utc": prediction["timestamp_utc"],
        "event_name": prediction["event_name"],
        "inputs": prediction["inputs"],
        "tpi": prediction["tpi"],
        "calibrated_probability": prediction["calibrated_probability"],
        "cost_sensitive_label": prediction["cost_sensitive_label"],
        "binary_prediction": prediction["binary_prediction"],
        "action_tier": prediction["action_tier"],
        "inference_time_ms": prediction["inference_time_ms"],
    }
    with _AUDIT_LOCK:
        _AUDIT_LOG.appendleft(entry)


def _audit_snapshot() -> tuple[list[dict[str, Any]], float]:
    with _AUDIT_LOCK:
        entries = list(_AUDIT_LOG)
    if not entries:
        return [], 0.0
    avg_ms = round(sum(float(e["inference_time_ms"]) for e in entries) / len(entries), 2)
    return entries, avg_ms


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    raw_errors = exc.errors()
    formatted = [
        {
            "field": ".".join(str(part) for part in err.get("loc", ())),
            "message": err.get("msg", "Invalid value"),
            "type": err.get("type", "validation_error"),
        }
        for err in raw_errors
    ]
    return JSONResponse(
        status_code=422,
        content=jsonable_encoder({
            "error": "Validation Error",
            "message": "Invalid seismic event parameters",
            "errors": formatted,
            "detail": raw_errors,
        }),
    )


class SeismicEventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_name: str = Field(default="Ad-hoc Seismic Event", min_length=1, max_length=160)
    magnitude: float = Field(..., ge=4.0, le=10.0, allow_inf_nan=False, description="Moment magnitude (Mw) in [4.0, 10.0]")
    depth_km: float = Field(..., ge=0.0, le=700.0, allow_inf_nan=False, description="Focal depth (km) in [0.0, 700.0]")
    latitude: float = Field(..., ge=-90.0, le=90.0, allow_inf_nan=False, description="Latitude in [-90.0, 90.0]")
    longitude: float = Field(..., ge=-180.0, le=180.0, allow_inf_nan=False, description="Longitude in [-180.0, 180.0]")
    mechanism: Literal["thrust", "normal", "strike_slip", "unknown"] = "unknown"
    rake: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False, description="Focal-mechanism rake angle in [-180.0, 180.0] or null")
    gate_low: float = Field(default=0.35, ge=0.05, le=0.50, allow_inf_nan=False)
    gate_high: float = Field(default=0.65, ge=0.50, le=0.95, allow_inf_nan=False)

    @field_validator("magnitude", "depth_km", "latitude", "longitude", mode="before")
    @classmethod
    def _reject_booleans(cls, val: Any) -> Any:
        if isinstance(val, bool):
            raise ValueError("Boolean value is not a valid numeric seismic parameter")
        return val

    @field_validator("rake", mode="before")
    @classmethod
    def _reject_rake_boolean(cls, val: Any) -> Any:
        if isinstance(val, bool):
            raise ValueError("Boolean value is not a valid rake angle")
        return val

    @field_validator("magnitude", "depth_km", "latitude", "longitude")
    @classmethod
    def _ensure_finite(cls, val: float) -> float:
        if not math.isfinite(val):
            raise ValueError("Numeric parameter must be finite")
        return float(val)

    @field_validator("rake")
    @classmethod
    def _ensure_finite_rake(cls, val: float | None) -> float | None:
        if val is not None and not math.isfinite(val):
            raise ValueError("Rake angle must be finite")
        return val

    @model_validator(mode="after")
    def _validate_gate_bounds(self) -> SeismicEventInput:
        if self.gate_low >= self.gate_high:
            raise ValueError("gate_low must be strictly less than gate_high")
        return self


class PredictRequest(SeismicEventInput):
    enqueue_if_review: bool = True


class SensitivityRequest(SeismicEventInput):
    pass


class ReviewResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analyst_decision: Literal["CONFIRM_ALERT", "MARK_BENIGN", "ESCALATE_FURTHER"]
    analyst_notes: str = Field(default="", max_length=500)


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/api/health")
def health() -> dict[str, object]:
    try:
        pred = get_predictor()
        return {"status": "ok", "model_loaded": True, "model": pred.model_name}
    except FileNotFoundError as exc:
        return {"status": "uninitialized", "model_loaded": False, "detail": str(exc)}


@app.post("/api/predict")
def predict(req: PredictRequest) -> dict[str, Any]:
    pred = get_predictor()
    res = pred.predict_event(
        magnitude=req.magnitude,
        depth_km=req.depth_km,
        latitude=req.latitude,
        longitude=req.longitude,
        mechanism=req.mechanism,
        rake=req.rake,
        event_name=req.event_name,
        gate_low=req.gate_low,
        gate_high=req.gate_high,
        enqueue_if_review=req.enqueue_if_review,
    )
    _record_audit_entry(res)
    return res


@app.post("/api/sensitivity")
def sensitivity(req: SensitivityRequest) -> dict[str, Any]:
    pred = get_predictor()
    return pred.predict_sensitivity(
        magnitude=req.magnitude,
        depth_km=req.depth_km,
        latitude=req.latitude,
        longitude=req.longitude,
        mechanism=req.mechanism,
        rake=req.rake,
        gate_low=req.gate_low,
        gate_high=req.gate_high,
    )


@app.get("/api/system-status")
def system_status() -> dict[str, Any]:
    pred = get_predictor()
    _, avg_ms = _audit_snapshot()

    dataset_event_count = 0
    if DATASET_SUMMARY_PATH.exists():
        ds = json.loads(DATASET_SUMMARY_PATH.read_text(encoding="utf-8"))
        dataset_event_count = int(ds.get("total_merged_events", 0))
    else:
        metrics_path = ARTIFACTS_DIR / "metrics_summary.json"
        if metrics_path.exists():
            m = json.loads(metrics_path.read_text(encoding="utf-8"))
            dataset_event_count = int(m.get("dataset_summary", {}).get("total_merged_events", 0))

    return {
        "model_status": "ready",
        "primary_model": pred.model_name,
        "calibration_method": pred.calibration_method,
        "operating_threshold": round(pred.optimal_threshold, 3),
        "uncertainty_band": [round(pred.default_gate_low, 4), round(pred.default_gate_high, 4)],
        "pb2002_subduction_segments_loaded": pred.pb2002_subduction_segments_loaded,
        "dataset_event_count": dataset_event_count,
        "average_inference_ms": avg_ms,
    }


@app.get("/api/audit-log")
def audit_log() -> dict[str, Any]:
    entries, avg_ms = _audit_snapshot()
    return {
        "count": len(entries),
        "capacity": AUDIT_RING_CAPACITY,
        "average_inference_ms": avg_ms,
        "entries": entries,
    }


@app.post("/api/review-queue/add")
def manual_enqueue(req: PredictRequest) -> dict[str, Any]:
    pred = get_predictor()
    res = pred.predict_event(
        magnitude=req.magnitude,
        depth_km=req.depth_km,
        latitude=req.latitude,
        longitude=req.longitude,
        mechanism=req.mechanism,
        rake=req.rake,
        event_name=req.event_name,
        gate_low=req.gate_low,
        gate_high=req.gate_high,
        enqueue_if_review=False,
    )
    return append_review_queue(res)


@app.get("/api/review-queue")
def get_queue() -> dict[str, Any]:
    items = load_review_queue()
    return {"items": items, "pending_count": sum(1 for x in items if x.get("status") == "PENDING")}


@app.post("/api/review-queue/{prediction_id}/resolve")
def resolve_queue_item(prediction_id: str, req: ReviewResolveRequest) -> dict[str, Any]:
    updated = resolve_review_item(prediction_id, req.analyst_decision, req.analyst_notes)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Review queue item {prediction_id} not found")
    return updated


@app.get("/api/metrics")
def get_metrics() -> dict[str, Any]:
    path = ARTIFACTS_DIR / "metrics_summary.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="metrics_summary.json not found; run training first")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/case-studies")
def get_case_studies() -> dict[str, Any]:
    path = ARTIFACTS_DIR / "case_studies.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="case_studies.json not found; run training first")
    return {"cases": json.loads(path.read_text(encoding="utf-8"))}


@app.get("/api/live-usgs")
def live_usgs(
    min_magnitude: float = Query(default=6.0, ge=4.5, le=9.5),
    limit: int = Query(default=10, ge=1, le=25),
) -> dict[str, Any]:
    """Fetch recent global earthquakes from USGS ComCat with a 3-second timeout failover."""
    url = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    try:
        resp = requests.get(
            url,
            params={"format": "geojson", "minmagnitude": min_magnitude, "limit": limit, "orderby": "time"},
            timeout=3.0,
            headers={"User-Agent": "SNIST-BatchE4-TsunamiConsole/1.1"},
        )
        resp.raise_for_status()
        feats = resp.json().get("features", [])
        events = []
        for f in feats:
            p = f.get("properties", {})
            c = (f.get("geometry") or {}).get("coordinates") or [0, 0, 10]
            events.append(
                {
                    "id": f.get("id"),
                    "title": p.get("title"),
                    "place": p.get("place"),
                    "time_ms": p.get("time"),
                    "magnitude": p.get("mag"),
                    "longitude": c[0],
                    "latitude": c[1],
                    "depth_km": max(0.0, float(c[2] or 10.0)),
                    "mechanism": "unknown",
                }
            )
        return {"source": "live_usgs", "events": events}
    except Exception as exc:
        fallback_path = ARTIFACTS_DIR / "case_studies.json"
        if fallback_path.exists():
            cases = json.loads(fallback_path.read_text(encoding="utf-8"))
            return {"source": "offline_cache", "warning": str(exc), "events": cases}
        raise HTTPException(status_code=503, detail=f"USGS feed unavailable: {exc}")
