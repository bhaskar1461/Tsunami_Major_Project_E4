"""Single-event sub-second inference, TreeSHAP attributions, sensitivity sweeps, and atomic review persistence."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.preprocess import FULL_FEATURE_COLS, haversine_km_matrix
from src.tpi import (
    CANONICAL_MECHANISMS,
    canonicalize_mechanism,
    compute_tpi_scalar,
    mechanism_from_rake,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
BUNDLED_REVIEW_QUEUE_PATH = ARTIFACTS_DIR / "review_queue.json"
VERCEL_REVIEW_QUEUE_PATH = Path("/tmp/review_queue.json")
REVIEW_QUEUE_PATH = VERCEL_REVIEW_QUEUE_PATH if os.environ.get("VERCEL") else BUNDLED_REVIEW_QUEUE_PATH

SENSITIVITY_DEPTHS_KM: tuple[float, ...] = (10.0, 25.0, 50.0, 75.0, 100.0, 150.0, 200.0, 300.0)

_QUEUE_LOCK = threading.RLock()


def _load_pb2002_subduction_points(pb2002_steps_path: Path) -> tuple[np.ndarray, np.ndarray, int]:
    """Load and cache PB2002 subduction boundary coordinates and segment count once."""
    if not pb2002_steps_path.exists():
        return np.empty(0, dtype=float), np.empty(0, dtype=float), 0

    pb = json.loads(pb2002_steps_path.read_text(encoding="utf-8"))
    pts_lat: list[float] = []
    pts_lon: list[float] = []
    segment_count = 0
    for feat in pb.get("features", []):
        props = feat.get("properties", {})
        if props.get("STEPCLASS") != "SUB":
            continue
        slat = props.get("STARTLAT")
        slon = props.get("STARTLONG")
        flat = props.get("FINALLAT")
        flon = props.get("FINALLONG")
        if None in (slat, slon, flat, flon):
            continue
        segment_count += 1
        pts_lat.extend([float(slat), 0.5 * (float(slat) + float(flat)), float(flat)])
        pts_lon.extend([float(slon), 0.5 * (float(slon) + float(flon)), float(flon)])

    return np.asarray(pts_lat, dtype=float), np.asarray(pts_lon, dtype=float), segment_count


def _force_single_thread_in_memory(model_obj: Any) -> None:
    """Force single-threaded leaf evaluation in memory to eliminate 1-row joblib thread overhead."""
    visited: set[int] = set()
    stack = [model_obj]
    while stack:
        obj = stack.pop()
        if obj is None or id(obj) in visited:
            continue
        visited.add(id(obj))
        if hasattr(obj, "n_jobs") and isinstance(getattr(obj, "n_jobs", None), int):
            if obj.n_jobs != 1:
                obj.n_jobs = 1
        for cc in getattr(obj, "calibrated_classifiers_", ()) or ():
            stack.append(getattr(cc, "estimator", None))
            stack.append(getattr(cc, "base_estimator", None))
        for _, step_est in getattr(obj, "steps", ()) or ():
            stack.append(step_est)
        if hasattr(obj, "estimator"):
            stack.append(getattr(obj, "estimator", None))


class TsunamiPredictor:
    """Loaded production bundle for single-event scoring, SHAP explanations, sensitivity, and triage."""

    def __init__(self, artifacts_dir: Path = ARTIFACTS_DIR, raw_dir: Path = RAW_DIR):
        self.artifacts_dir = Path(artifacts_dir)
        self.raw_dir = Path(raw_dir)
        bundle_path = self.artifacts_dir / "production_bundle.joblib"
        if not bundle_path.exists():
            raise FileNotFoundError(
                f"Production model bundle not found at {bundle_path}. Run python -m src.train_and_evaluate first."
            )
        self.bundle: dict[str, Any] = joblib.load(bundle_path)
        for m_obj in self.bundle.get("calibrated_models", {}).values():
            _force_single_thread_in_memory(m_obj)
        _force_single_thread_in_memory(self.bundle.get("raw_rf_for_shap"))
        self.model_name: str = self.bundle["primary_model_name"]
        self.calibrated_model = self.bundle["calibrated_models"][self.model_name]
        self.calibration_method: str = str(getattr(self.calibrated_model, "method", "isotonic"))
        self.raw_rf_model = self.bundle["raw_rf_for_shap"]
        self.shap_explainer = self.bundle["tree_shap_explainer"]
        self.optimal_threshold: float = float(self.bundle["optimal_threshold"])
        self.feature_cols: list[str] = list(self.bundle.get("feature_cols", FULL_FEATURE_COLS))
        self.pb2002_steps_path = self.raw_dir / "PB2002_steps.json"
        self._sub_lat, self._sub_lon, self.pb2002_subduction_segments_loaded = (
            _load_pb2002_subduction_points(self.pb2002_steps_path)
        )
        self.default_gate_low: float = float(self.bundle.get("gate_low", 0.35))
        self.default_gate_high: float = float(self.bundle.get("gate_high", 0.65))

    def _compute_distance_km(self, latitude: float, longitude: float) -> float:
        if len(self._sub_lat) == 0:
            return 0.0
        dmat = haversine_km_matrix(
            np.asarray([float(latitude)]),
            np.asarray([float(longitude)]),
            self._sub_lat,
            self._sub_lon,
        )
        return float(dmat.min())

    def _resolve_mechanism(self, mechanism: str = "unknown", rake: float | None = None) -> str:
        canon_mech = canonicalize_mechanism(mechanism)
        if rake is not None and canon_mech == "unknown":
            return mechanism_from_rake(rake)
        return canon_mech

    def _make_feature_dict(
        self,
        magnitude: float,
        depth_km: float,
        latitude: float,
        longitude: float,
        canon_mech: str,
        dist_val: float,
    ) -> tuple[dict[str, float], float]:
        tpi_val = compute_tpi_scalar(magnitude, depth_km, canon_mech, depth_scale_km=70.0)
        row = {
            "magnitude": float(magnitude),
            "depth_km": max(0.0, float(depth_km)),
            "latitude": float(latitude),
            "longitude": float(longitude),
            "dist_to_subduction_km": float(dist_val),
            "mech_thrust": 1.0 if canon_mech == "thrust" else 0.0,
            "mech_normal": 1.0 if canon_mech == "normal" else 0.0,
            "mech_strike_slip": 1.0 if canon_mech == "strike_slip" else 0.0,
            "mech_unknown": 1.0 if canon_mech == "unknown" else 0.0,
            "tpi": float(tpi_val),
        }
        return row, float(tpi_val)

    def _build_feature_row(
        self,
        magnitude: float,
        depth_km: float,
        latitude: float,
        longitude: float,
        mechanism: str = "unknown",
        rake: float | None = None,
        dist_to_subduction_km: float | None = None,
    ) -> tuple[pd.DataFrame, dict[str, Any]]:
        canon_mech = self._resolve_mechanism(mechanism, rake)
        dist_val = self._compute_distance_km(latitude, longitude) if dist_to_subduction_km is None else float(dist_to_subduction_km)
        row, tpi_val = self._make_feature_dict(magnitude, depth_km, latitude, longitude, canon_mech, dist_val)
        df_row = pd.DataFrame([row], columns=self.feature_cols)
        meta = {"canonical_mechanism": canon_mech, "dist_to_subduction_km": dist_val, "tpi": tpi_val, "rake": rake}
        return df_row, meta

    def _compute_shap_attributions(self, X_row: pd.DataFrame) -> list[dict[str, Any]]:
        vals = self.shap_explainer.shap_values(X_row)
        arr = np.asarray(vals)
        if arr.ndim == 3:
            shap_vec = arr[0, :, 1]
        elif arr.ndim == 2:
            shap_vec = arr[0]
        else:
            shap_vec = arr.ravel()[: len(self.feature_cols)]

        contribs: list[dict[str, Any]] = []
        for idx, col in enumerate(self.feature_cols):
            sv = float(shap_vec[idx])
            contribs.append(
                {
                    "feature": col,
                    "value": float(X_row.iloc[0][col]),
                    "shap_value": round(sv, 5),
                    "abs_shap": round(abs(sv), 5),
                    "direction": "increases_risk" if sv >= 0 else "decreases_risk",
                }
            )
        contribs.sort(key=lambda d: d["abs_shap"], reverse=True)
        return contribs

    def _determine_tier(
        self,
        prob: float,
        tpi_val: float,
        gate_low: float | None = None,
        gate_high: float | None = None,
    ) -> tuple[str, str]:
        low = self.default_gate_low if gate_low is None else float(gate_low)
        high = self.default_gate_high if gate_high is None else float(gate_high)
        if prob >= high:
            return "HIGH_ALERT", "Auto-broadcast tsunami warning escalation (high calibrated risk)"
        if low <= prob < high:
            if tpi_val >= 200.0:
                return "ESCALATE_REVIEW", "Margin-band score paired with high physical TPI — immediate analyst escalation"
            return "REVIEW_QUEUE", "Calibrated probability inside uncertainty gate — routed for analyst SHAP review"
        if prob >= self.optimal_threshold:
            return (
                "REVIEW_QUEUE",
                f"Exceeds 10:1 cost threshold (tau*={self.optimal_threshold:.3f}) below auto-alert band — queue for analyst verification",
            )
        return "STAND_DOWN", "Low calibrated tsunamigenic probability — log and archive"

    def predict_event(
        self,
        magnitude: float,
        depth_km: float,
        latitude: float,
        longitude: float,
        mechanism: str = "unknown",
        rake: float | None = None,
        event_name: str = "Ad-hoc Seismic Trigger",
        dist_to_subduction_km: float | None = None,
        gate_low: float | None = None,
        gate_high: float | None = None,
        enqueue_if_review: bool = False,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        X_row, meta = self._build_feature_row(
            magnitude=magnitude,
            depth_km=depth_km,
            latitude=latitude,
            longitude=longitude,
            mechanism=mechanism,
            rake=rake,
            dist_to_subduction_km=dist_to_subduction_km,
        )
        prob = float(self.calibrated_model.predict_proba(X_row)[0, 1])
        binary_pred = int(prob >= self.optimal_threshold)
        tier, tier_reason = self._determine_tier(prob, meta["tpi"], gate_low=gate_low, gate_high=gate_high)
        shap_attributions = self._compute_shap_attributions(X_row)

        model_probs: dict[str, float] = {}
        for mname, m_obj in self.bundle["calibrated_models"].items():
            if mname == self.model_name:
                model_probs[mname] = round(prob, 4)
            else:
                model_probs[mname] = round(float(m_obj.predict_proba(X_row)[0, 1]), 4)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        result = {
            "prediction_id": uuid.uuid4().hex[:10],
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "event_name": event_name,
            "inputs": {
                "magnitude": float(magnitude),
                "depth_km": max(0.0, float(depth_km)),
                "latitude": float(latitude),
                "longitude": float(longitude),
                "mechanism": meta["canonical_mechanism"],
                "rake": meta["rake"],
                "dist_to_subduction_km": round(meta["dist_to_subduction_km"], 2),
            },
            "tpi": round(meta["tpi"], 3),
            "calibrated_probability": round(prob, 4),
            "cost_threshold": round(self.optimal_threshold, 4),
            "cost_sensitive_label": "Tsunamigenic" if binary_pred == 1 else "Non-Tsunamigenic",
            "binary_prediction": binary_pred,
            "action_tier": tier,
            "tier_reason": tier_reason,
            "model_probabilities": model_probs,
            "shap_attributions": shap_attributions,
            "top_3_drivers": shap_attributions[:3],
            "inference_time_ms": latency_ms,
            "inference_latency_ms": latency_ms,
        }

        if enqueue_if_review and tier in ("REVIEW_QUEUE", "ESCALATE_REVIEW"):
            append_review_queue(result)
        return result

    def predict_sensitivity(
        self,
        magnitude: float,
        depth_km: float,
        latitude: float,
        longitude: float,
        mechanism: str = "unknown",
        rake: float | None = None,
        gate_low: float | None = None,
        gate_high: float | None = None,
    ) -> dict[str, Any]:
        """Score fixed depth and fault-mechanism sweeps around a base seismic event."""
        t0 = time.perf_counter()
        canon_mech = self._resolve_mechanism(mechanism, rake)
        dist_val = self._compute_distance_km(latitude, longitude)

        depth_rows: list[dict[str, float]] = []
        for d_km in SENSITIVITY_DEPTHS_KM:
            row, _ = self._make_feature_dict(magnitude, d_km, latitude, longitude, canon_mech, dist_val)
            depth_rows.append(row)

        mech_rows: list[dict[str, float]] = []
        for mech in CANONICAL_MECHANISMS:
            row, _ = self._make_feature_dict(magnitude, depth_km, latitude, longitude, mech, dist_val)
            mech_rows.append(row)

        combined_df = pd.DataFrame(depth_rows + mech_rows, columns=self.feature_cols)
        combined_probs = self.calibrated_model.predict_proba(combined_df)[:, 1]
        n_depths = len(SENSITIVITY_DEPTHS_KM)
        depth_probs = combined_probs[:n_depths]
        mech_probs = combined_probs[n_depths:]

        depth_sweep = []
        for d_km, prob, row in zip(SENSITIVITY_DEPTHS_KM, depth_probs, depth_rows):
            p_val = float(prob)
            tier, _ = self._determine_tier(p_val, row["tpi"], gate_low=gate_low, gate_high=gate_high)
            depth_sweep.append(
                {
                    "depth_km": float(d_km),
                    "tpi": round(row["tpi"], 3),
                    "calibrated_probability": round(p_val, 4),
                    "action_tier": tier,
                }
            )

        mechanism_sweep = []
        for mech, prob, row in zip(CANONICAL_MECHANISMS, mech_probs, mech_rows):
            p_val = float(prob)
            tier, _ = self._determine_tier(p_val, row["tpi"], gate_low=gate_low, gate_high=gate_high)
            mechanism_sweep.append(
                {
                    "mechanism": mech,
                    "tpi": round(row["tpi"], 3),
                    "calibrated_probability": round(p_val, 4),
                    "action_tier": tier,
                }
            )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "base_event": {
                "magnitude": float(magnitude),
                "depth_km": max(0.0, float(depth_km)),
                "latitude": float(latitude),
                "longitude": float(longitude),
                "mechanism": canon_mech,
                "rake": rake,
                "dist_to_subduction_km": round(dist_val, 2),
            },
            "depth_sweep": depth_sweep,
            "mechanism_sweep": mechanism_sweep,
            "inference_time_ms": latency_ms,
        }


def _atomic_write_json(path: Path, data: Any) -> None:
    """Write JSON atomically via temp file + flush + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _active_queue_path(path: Path | None = None) -> Path:
    """Resolve review queue path: /tmp on Vercel (read-only deployment FS), project artifacts locally."""
    if path is not None:
        return Path(path)
    if REVIEW_QUEUE_PATH != BUNDLED_REVIEW_QUEUE_PATH and REVIEW_QUEUE_PATH != VERCEL_REVIEW_QUEUE_PATH:
        return REVIEW_QUEUE_PATH
    if os.environ.get("VERCEL"):
        return VERCEL_REVIEW_QUEUE_PATH
    return REVIEW_QUEUE_PATH


def _ensure_vercel_queue_initialized(target: Path) -> None:
    """Seed writable /tmp/review_queue.json from bundled seed if present, else []."""
    if target.exists():
        return
    if os.environ.get("VERCEL") and target == VERCEL_REVIEW_QUEUE_PATH:
        seed_data: list[dict[str, Any]] = []
        if BUNDLED_REVIEW_QUEUE_PATH.exists():
            try:
                loaded = json.loads(BUNDLED_REVIEW_QUEUE_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    seed_data = loaded
            except Exception:
                seed_data = []
        _atomic_write_json(target, seed_data)


def load_review_queue(path: Path | None = None) -> list[dict[str, Any]]:
    with _QUEUE_LOCK:
        target = _active_queue_path(path)
        _ensure_vercel_queue_initialized(target)
        if not target.exists():
            return []
        try:
            return json.loads(target.read_text(encoding="utf-8"))
        except Exception:
            return []


def append_review_queue(item: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    record = {
        **item,
        "status": "PENDING",
        "analyst_decision": None,
        "analyst_notes": "",
        "reviewed_at_utc": None,
    }
    with _QUEUE_LOCK:
        target = _active_queue_path(path)
        items = load_review_queue(target)
        items.insert(0, record)
        items = items[:100]
        _atomic_write_json(target, items)
    return record


def resolve_review_item(
    prediction_id: str,
    analyst_decision: str,
    analyst_notes: str = "",
    path: Path | None = None,
) -> dict[str, Any] | None:
    with _QUEUE_LOCK:
        target = _active_queue_path(path)
        items = load_review_queue(target)
        updated = None
        for item in items:
            if item.get("prediction_id") == prediction_id:
                item["status"] = "RESOLVED"
                item["analyst_decision"] = analyst_decision
                item["analyst_notes"] = analyst_notes
                item["reviewed_at_utc"] = datetime.now(timezone.utc).isoformat()
                updated = item
                break
        if updated is not None:
            _atomic_write_json(target, items)
        return updated
