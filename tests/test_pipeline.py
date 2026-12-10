"""Automated pytest verification suite for Tsunami Major Project (Batch E4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.server import app
from src.tpi import canonicalize_mechanism, compute_tpi_scalar, mechanism_from_rake

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_tpi_physics_monotonicity_and_landmarks():
    """Verify TPI correctly separates deep/strike-slip events from shallow thrust ruptures."""
    tpi_tohoku = compute_tpi_scalar(9.1, 29.0, "thrust")
    tpi_sumatra = compute_tpi_scalar(9.1, 30.0, "thrust")
    tpi_bolivia = compute_tpi_scalar(8.2, 631.0, "thrust")
    tpi_haiti = compute_tpi_scalar(7.0, 13.0, "strike_slip")

    assert tpi_tohoku > tpi_sumatra > 900000.0
    assert tpi_bolivia < 10.0, "Deep 631km M8.2 Bolivia event must attenuate strongly via exp(-h/70)"
    assert tpi_haiti < 200.0, "Shallow M7.0 strike-slip remains far below tsunami-generating thrust range due to W_mech=0.2"
    assert tpi_sumatra / tpi_bolivia > 100000.0
    assert compute_tpi_scalar(7.5, -5.0, "thrust") == compute_tpi_scalar(7.5, 0.0, "thrust")


def test_rake_angle_classification():
    assert mechanism_from_rake(90.0) == "thrust"
    assert mechanism_from_rake(45.0) == "thrust"
    assert mechanism_from_rake(-90.0) == "normal"
    assert mechanism_from_rake(10.0) == "strike_slip"
    assert mechanism_from_rake(175.0) == "strike_slip"
    assert mechanism_from_rake(None) == "unknown"
    assert canonicalize_mechanism("Oblique Reverse") == "thrust"


def test_trained_artifacts_and_metrics_exist():
    assert (PROJECT_ROOT / "artifacts" / "production_bundle.joblib").exists()
    metrics_path = PROJECT_ROOT / "artifacts" / "metrics_summary.json"
    assert metrics_path.exists()
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert len(metrics["comparative_table"]) == 7
    assert len(metrics["ablation_a1_tpi"]) == 3
    assert len(metrics["ablation_a4_cost_ratio"]) == 4


def test_fastapi_endpoints_and_single_event_scoring():
    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["model_loaded"] is True

    # Landmark positive: 2011 Tohoku
    r_pos = client.post(
        "/api/predict",
        json={
            "event_name": "Test 2011 Tohoku",
            "magnitude": 9.1,
            "depth_km": 29.0,
            "latitude": 38.297,
            "longitude": 142.373,
            "mechanism": "thrust",
            "enqueue_if_review": False,
        },
    )
    assert r_pos.status_code == 200
    pos_data = r_pos.json()
    assert pos_data["binary_prediction"] == 1
    assert pos_data["tpi"] > 900000.0
    assert len(pos_data["shap_attributions"]) == 10

    # Landmark deep non-tsunami: 1994 Bolivia
    r_neg = client.post(
        "/api/predict",
        json={
            "event_name": "Test 1994 Bolivia",
            "magnitude": 8.2,
            "depth_km": 631.0,
            "latitude": -13.841,
            "longitude": -67.553,
            "mechanism": "thrust",
            "enqueue_if_review": False,
        },
    )
    assert r_neg.status_code == 200
    neg_data = r_neg.json()
    assert neg_data["tpi"] < 10.0
    assert neg_data["calibrated_probability"] < pos_data["calibrated_probability"]

    r_metrics = client.get("/api/metrics")
    assert r_metrics.status_code == 200
    assert "ablation_a1_tpi" in r_metrics.json()

    r_cases = client.get("/api/case-studies")
    assert r_cases.status_code == 200
    assert len(r_cases.json()["cases"]) >= 8


def test_review_queue_lifecycle(tmp_path, monkeypatch):
    import src.inference as inf_mod

    tmp_q = tmp_path / "review_queue.json"
    monkeypatch.setattr(inf_mod, "REVIEW_QUEUE_PATH", tmp_q)
    orig_append = inf_mod.append_review_queue
    orig_load = inf_mod.load_review_queue
    orig_resolve = inf_mod.resolve_review_item
    monkeypatch.setattr("app.server.load_review_queue", lambda: orig_load(tmp_q))
    monkeypatch.setattr("app.server.append_review_queue", lambda item: orig_append(item, tmp_q))
    monkeypatch.setattr("app.server.resolve_review_item", lambda pid, dec, notes="": orig_resolve(pid, dec, notes, tmp_q))

    client = TestClient(app)
    r_add = client.post(
        "/api/review-queue/add",
        json={
            "event_name": "Marginal Test Quake",
            "magnitude": 7.1,
            "depth_km": 45.0,
            "latitude": 12.4,
            "longitude": 144.2,
            "mechanism": "normal",
            "enqueue_if_review": False,
        },
    )
    assert r_add.status_code == 200
    pid = r_add.json()["prediction_id"]

    r_list = client.get("/api/review-queue")
    assert r_list.status_code == 200
    assert r_list.json()["pending_count"] == 1

    r_res = client.post(
        f"/api/review-queue/{pid}/resolve",
        json={"analyst_decision": "CONFIRM_ALERT", "analyst_notes": "Verified by test"},
    )
    assert r_res.status_code == 200
    assert r_res.json()["status"] == "RESOLVED"
    assert client.get("/api/review-queue").json()["pending_count"] == 0


def test_internal_guide_full_name_unbroken_rule():
    """Unbroken rule: Internal Guide MUST ALWAYS appear as 'Dr. Devarapu Sreenivasrao'."""
    import re
    import pymupdf
    import pptx
    from docx import Document
    from docs.generators.snist_common import DOCS_DIR, META

    expected = "Dr. Devarapu Sreenivasrao"
    stale_pattern = re.compile(r"Devavarapu|Sreenivasa|\bSreenivas\b", re.IGNORECASE)
    stale_roll = re.compile(r"23311A05Y5", re.IGNORECASE)

    assert META["guide"]["name"] == expected
    assert META["students"][0]["roll"] == "23311A05X5"
    assert META["students"][1]["roll"] == "23311A05Y6"

    for text_path in (PROJECT_ROOT / "README.md", PROJECT_ROOT / "app" / "static" / "index.html", PROJECT_ROOT / "docs" / "CODE_WALKTHROUGH_GIST.md"):
        content = text_path.read_text(encoding="utf-8")
        assert expected.lower() in content.lower(), f"Missing exact guide name in {text_path.name}"
        assert not stale_pattern.search(content), f"Stale guide spelling in {text_path.name}"
        assert not stale_roll.search(content), f"Wrong roll number 23311A05Y5 in {text_path.name}"

    for pdf_name in (
        "E4_Major_Project_Final_Report.pdf",
        "E4_IEEE_Research_Paper_Complete.pdf",
        "E4_Design_Presentation.pdf",
        "E4_Implementation_Presentation.pdf",
    ):
        pdf_path = DOCS_DIR / pdf_name
        assert pdf_path.exists(), f"Missing generated PDF: {pdf_name}"
        doc = pymupdf.open(str(pdf_path))
        full = "\n".join(pg.get_text() for pg in doc)
        assert expected in full, f"Missing exact guide name in {pdf_name}"
        assert not stale_pattern.search(full), f"Stale guide spelling found in {pdf_name}"
        assert not stale_roll.search(full), f"Wrong roll number 23311A05Y5 in {pdf_name}"

    for docx_name in ("E4_Major_Project_Final_Report.docx", "E4_IEEE_Research_Paper_Complete.docx"):
        d = Document(str(DOCS_DIR / docx_name))
        full = "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])
        assert expected in full, f"Missing exact guide name in {docx_name}"
        assert not stale_pattern.search(full), f"Stale guide spelling found in {docx_name}"
        assert not stale_roll.search(full), f"Wrong roll number 23311A05Y5 in {docx_name}"

    for pptx_name in (
        "E4_Final_Defense_Presentation.pptx",
        "E4_Design_Presentation.pptx",
        "E4_Implementation_Presentation.pptx",
    ):
        prs = pptx.Presentation(str(DOCS_DIR / pptx_name))
        ppt_txt = "\n".join(
            sh.text_frame.text
            for sl in prs.slides
            for sh in sl.shapes
            if sh.has_text_frame
        )
        assert expected in ppt_txt, f"Missing exact guide name in {pptx_name}"
        assert not stale_pattern.search(ppt_txt), f"Stale guide spelling found in {pptx_name}"
        assert not stale_roll.search(ppt_txt), f"Wrong roll number 23311A05Y5 in {pptx_name}"


def test_hindu_kush_depth_typo_fixed():
    from src.preprocess import LANDMARK_SPECS

    hk_spec = [spec for spec in LANDMARK_SPECS if spec[0] == "2015_hindu_kush"][0]
    assert "231 km" in hk_spec[10]
    assert "213 km" not in hk_spec[10]

    cases = json.loads((PROJECT_ROOT / "artifacts" / "case_studies.json").read_text(encoding="utf-8"))
    hk_case = next(c for c in cases if c["landmark_key"] == "2015_hindu_kush")
    assert "231 km" in hk_case["tests_what"]
    assert "213 km" not in hk_case["tests_what"]


@pytest.mark.parametrize(
    "bad_field,bad_value",
    [
        ("depth_km", -5.0),
        ("depth_km", 701.0),
        ("magnitude", 3.5),
        ("magnitude", 10.2),
        ("latitude", -91.0),
        ("latitude", 90.5),
        ("longitude", -181.0),
        ("longitude", 180.5),
        ("rake", -181.0),
        ("rake", 181.0),
        ("magnitude", True),
    ],
)
def test_predict_strict_pydantic_validation_422(bad_field, bad_value):
    client = TestClient(app)
    payload = {
        "event_name": "Validation Boundary Test",
        "magnitude": 7.5,
        "depth_km": 25.0,
        "latitude": 15.0,
        "longitude": 140.0,
        "mechanism": "unknown",
        "rake": None,
        "enqueue_if_review": False,
    }
    payload[bad_field] = bad_value
    resp = client.post("/api/predict", json=payload)
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"] == "Validation Error"
    assert isinstance(body["errors"], list) and len(body["errors"]) >= 1
    assert isinstance(body["detail"], list) and len(body["detail"]) >= 1
    assert any(bad_field in err["field"] for err in body["errors"])


def test_predict_rake_resolution_and_telemetry():
    client = TestClient(app)
    resp = client.post(
        "/api/predict",
        json={
            "event_name": "Rake Strike-Slip Event",
            "magnitude": 7.2,
            "depth_km": 15.0,
            "latitude": 18.4,
            "longitude": -72.5,
            "rake": 10.0,
            "enqueue_if_review": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["inputs"]["mechanism"] == "strike_slip"
    assert data["inputs"]["rake"] == 10.0
    assert isinstance(data["inference_time_ms"], float)
    assert data["inference_time_ms"] >= 0.0


def test_sensitivity_endpoint():
    client = TestClient(app)
    resp = client.post(
        "/api/sensitivity",
        json={
            "event_name": "Sensitivity Base Quake",
            "magnitude": 8.4,
            "depth_km": 30.0,
            "latitude": -31.5,
            "longitude": -71.7,
            "mechanism": "thrust",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    depths = [row["depth_km"] for row in data["depth_sweep"]]
    assert depths == [10.0, 25.0, 50.0, 75.0, 100.0, 150.0, 200.0, 300.0]
    assert data["depth_sweep"][0]["tpi"] > data["depth_sweep"][-1]["tpi"]
    for row in data["depth_sweep"]:
        assert 0.0 <= row["calibrated_probability"] <= 1.0

    mechs = [row["mechanism"] for row in data["mechanism_sweep"]]
    assert mechs == ["thrust", "normal", "strike_slip", "unknown"]
    tpi_by_mech = {row["mechanism"]: row["tpi"] for row in data["mechanism_sweep"]}
    assert tpi_by_mech["thrust"] > tpi_by_mech["normal"] > tpi_by_mech["strike_slip"]


def test_system_status_and_audit_log_ring_buffer():
    import app.server as srv

    srv._AUDIT_LOG.clear()
    client = TestClient(app)

    status_before = client.get("/api/system-status")
    assert status_before.status_code == 200
    sb = status_before.json()
    assert sb["model_status"] == "ready"
    assert sb["calibration_method"] == "isotonic"
    assert sb["operating_threshold"] == 0.1
    assert sb["uncertainty_band"] == [0.35, 0.65]
    assert sb["pb2002_subduction_segments_loaded"] == 1129
    assert sb["dataset_event_count"] == 4604
    assert sb["average_inference_ms"] == 0.0

    # Record 55 predictions into ring buffer (2 real HTTP + 53 lightweight telemetry entries)
    for i in range(2):
        r = client.post(
            "/api/predict",
            json={
                "event_name": f"Telemetry Quake {i}",
                "magnitude": 8.0,
                "depth_km": 20.0,
                "latitude": 10.0,
                "longitude": 125.0,
                "mechanism": "thrust",
                "enqueue_if_review": False,
            },
        )
        assert r.status_code == 200
        assert "inference_time_ms" in r.json()

    for idx in range(53):
        srv._record_audit_entry(
            {
                "prediction_id": f"sim_{idx:04d}",
                "timestamp_utc": "2026-12-09T00:00:00+00:00",
                "event_name": f"Ring Buffer Evict {idx}",
                "inputs": {"magnitude": 7.0},
                "tpi": 100.0,
                "calibrated_probability": 0.05,
                "cost_sensitive_label": "Non-Tsunamigenic",
                "binary_prediction": 0,
                "action_tier": "STAND_DOWN",
                "inference_time_ms": 12.5,
            }
        )

    audit_resp = client.get("/api/audit-log")
    assert audit_resp.status_code == 200
    ad = audit_resp.json()
    assert ad["capacity"] == 50
    assert ad["count"] == 50
    assert len(ad["entries"]) == 50
    assert ad["entries"][0]["prediction_id"] == "sim_0052"

    status_after = client.get("/api/system-status").json()
    assert status_after["average_inference_ms"] > 0.0


def test_live_usgs_timeout_failover(monkeypatch):
    import requests
    import app.server as srv

    captured = {}

    def _fake_get(url, params=None, timeout=None, headers=None):
        captured["timeout"] = timeout
        raise requests.Timeout("Simulated 3s USGS timeout")

    monkeypatch.setattr(srv.requests, "get", _fake_get)
    client = TestClient(app)
    resp = client.get("/api/live-usgs?min_magnitude=6.0&limit=5")
    assert resp.status_code == 200
    body = resp.json()
    assert captured["timeout"] == 3.0
    assert body["source"] == "offline_cache"
    assert len(body["events"]) >= 8


def test_atomic_concurrent_review_queue_persistence(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from src.inference import append_review_queue, load_review_queue

    q_path = tmp_path / "review_queue.json"

    def _worker(i: int):
        return append_review_queue(
            {
                "prediction_id": f"conc_{i:04d}",
                "event_name": f"Concurrent Event {i}",
                "inputs": {"magnitude": 7.0, "depth_km": 30.0},
                "tpi": 250.0,
                "calibrated_probability": 0.45,
                "action_tier": "ESCALATE_REVIEW",
                "top_3_drivers": [],
            },
            path=q_path,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(_worker, range(24)))

    items = load_review_queue(path=q_path)
    assert len(items) == 24
    assert {it["prediction_id"] for it in items} == {f"conc_{i:04d}" for i in range(24)}
    assert list(tmp_path.glob("*.tmp")) == []


def test_vercel_deployment_files_and_pinned_requirements():
    req_lines = [
        ln.strip()
        for ln in (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    req_map = {ln.split("==")[0].lower(): ln for ln in req_lines}
    for required in ("fastapi", "pydantic", "joblib", "numpy", "scipy", "scikit-learn", "imbalanced-learn", "shap"):
        assert required in req_map and "==" in req_map[required], f"Missing pinned runtime package: {required}"
    assert "requests" in req_map or "httpx" in req_map
    for excluded in ("matplotlib", "seaborn", "pytest", "python-docx", "python-pptx", "reportlab", "uvicorn"):
        assert excluded not in req_map, f"Bloat package should be excluded from runtime requirements.txt: {excluded}"

    vignore = (PROJECT_ROOT / ".vercelignore").read_text(encoding="utf-8")
    for pattern in (
        ".venv/",
        "docs/",
        "*.zip",
        "*.pptx",
        "*.pdf",
        "*.docx",
        "*.bat",
        "data/raw/usgs_earthquakes_*",
        "data/raw/noaa_tsunamis_*",
        "data/raw/usgs_mechanisms_*",
        "test_pipeline.py",
    ):
        assert pattern in vignore, f"Missing .vercelignore pattern: {pattern}"

    vjson = json.loads((PROJECT_ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert vjson["framework"] == "container"
    assert vjson["fluid"] is True

    dockerfile = (PROJECT_ROOT / "Dockerfile.vercel").read_text(encoding="utf-8")
    assert "FROM python:3.11-slim" in dockerfile
    assert "VERCEL=1" in dockerfile
    assert "uvicorn" in dockerfile and "app.server:app" in dockerfile

    dignore = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8")
    for pattern in (".venv/", "docs/", "tests/", "artifacts/review_queue.json", "data/raw/usgs_earthquakes_*"):
        assert pattern in dignore, f"Missing .dockerignore pattern: {pattern}"


def test_vercel_readonly_queue_and_cwd_independent_paths(monkeypatch, tmp_path):
    import importlib
    import src.inference as inf_mod

    vercel_q = inf_mod.VERCEL_REVIEW_QUEUE_PATH
    had_existing = vercel_q.exists()
    existing_bytes = vercel_q.read_bytes() if had_existing else None
    if had_existing:
        vercel_q.unlink()

    bundled_q = inf_mod.BUNDLED_REVIEW_QUEUE_PATH
    bundled_before = bundled_q.read_bytes() if bundled_q.exists() else None

    try:
        monkeypatch.setenv("VERCEL", "1")
        monkeypatch.chdir(tmp_path)  # Simulate arbitrary Vercel function working directory
        monkeypatch.setattr(inf_mod, "REVIEW_QUEUE_PATH", inf_mod.VERCEL_REVIEW_QUEUE_PATH)

        importlib.invalidate_caches()
        client = TestClient(app)

        assert client.get("/").status_code == 200
        assert client.get("/plots/fig_roc_pr_curves.png").status_code == 200
        assert client.get("/api/system-status").json()["model_status"] == "ready"
        assert client.get("/api/metrics").status_code == 200
        assert client.get("/api/case-studies").status_code == 200

        # Ensure queue seeds cleanly at /tmp/review_queue.json and writes/resolves there without altering repo artifact
        r_list_0 = client.get("/api/review-queue")
        assert r_list_0.status_code == 200
        assert vercel_q.exists()

        r_add = client.post(
            "/api/review-queue/add",
            json={
                "event_name": "Vercel Simulation Quake",
                "magnitude": 7.4,
                "depth_km": 35.0,
                "latitude": 14.0,
                "longitude": 145.0,
                "mechanism": "normal",
                "enqueue_if_review": False,
            },
        )
        assert r_add.status_code == 200
        pid = r_add.json()["prediction_id"]

        r_res = client.post(
            f"/api/review-queue/{pid}/resolve",
            json={"analyst_decision": "MARK_BENIGN", "analyst_notes": "Vercel /tmp write verified"},
        )
        assert r_res.status_code == 200
        assert r_res.json()["status"] == "RESOLVED"

        saved_items = json.loads(vercel_q.read_text(encoding="utf-8"))
        assert any(it["prediction_id"] == pid and it["status"] == "RESOLVED" for it in saved_items)
        if bundled_before is not None:
            assert bundled_q.read_bytes() == bundled_before
    finally:
        if had_existing and existing_bytes is not None:
            vercel_q.write_bytes(existing_bytes)
        elif vercel_q.exists():
            vercel_q.unlink()
