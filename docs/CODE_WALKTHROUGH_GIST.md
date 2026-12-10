# PTWC-ML // Code Walkthrough & Mentor Evaluation Gist

**Project:** Tsunami Early Classification Analyst Console (SNIST CSE Major Project, Batch E4)  
**Team:** Bhaskar Sharma (23311A05Y6) & Sripad Kulkarni (23311A05X5) · **Internal Guide:** Dr. Devarapu Sreenivasrao

---

## 1. End-to-End Architecture Flow

```text
[1] Raw Data     : USGS M>=6.5 + NOAA Tsunamis + PB2002 Steps         [fetch_catalogs.py]
      |-> Spatio-temporal match (<=120m/<=200km) + Haversine trench distance
[2] Preprocess   : 4,604 Fused Events + 9 Withheld Landmarks              [preprocess.py]
[3] Physics TPI  : 10^[1.5*(Mw-5)] * exp(-h/70) * W_mech (Aki-Richards)          [tpi.py]
      |-> In-fold SMOTE + GridSearchCV + Isotonic Calibration + TreeSHAP (tau*=0.100)
[4] Model Bundle : production_bundle.joblib + metrics_summary.json    [train_and_evaluate.py]
      |-> In-mem n_jobs=1 (<115ms), Atomic RLock queue, 3s USGS failover  [inference.py]
[5] FastAPI      : Pydantic v2 /predict, /sensitivity, /system-status, /audit    [server.py]
      |-> 5 hardware tabs, dark PB2002 vector map, sensitivity chart, diverging SHAP bars
[6] Console UI   : PTWC-ML // Tsunami Triage Console v1.0           [app/static/index.html]
```

---

## 2. File-by-File Code Map

| File Path | Exact Responsibility | Key Functions / Classes & Line Numbers |
| :--- | :--- | :--- |
| `src/fetch_catalogs.py` | Downloads/caches USGS ComCat M≥6.5 earthquakes (1900–2024), NOAA tsunami labels, moment-tensor rakes, and PB2002 boundaries. | `fetch_noaa_tsunamis()` (`L57`), `fetch_usgs_earthquakes()` (`L86`), `enrich_usgs_mechanisms()` (`L146`) |
| `src/preprocess.py` | Fuses USGS + NOAA catalogs, computes minimum Haversine distance to `1,129` PB2002 `SUB` segments, and tags `9` withheld landmarks. | `compute_subduction_distances()` (`L66`), `match_noaa_tsunamis()` (`L184`), `run_preprocessing()` (`L333`) |
| `src/tpi.py` | Implements Aki–Richards rake-to-mechanism mapping and the Tsunami Potential Index (`TPI`) physics feature. | `mechanism_from_rake()` (`L37`), `compute_tpi_scalar()` (`L78`), `compute_tpi_series()` (`L101`) |
| `src/train_and_evaluate.py` | Trains leak-free CV pipelines with inside-fold SMOTE, calibrates probabilities, optimizes `τ*`, computes Ablations A1–A6 & TreeSHAP. | `optimize_cost_threshold()` (`L101`), `_make_base_pipeline()` (`L153`), `fit_and_calibrate()` (`L198`), `run_training_pipeline()` (`L276`) |
| `src/generate_plots.py` | Renders the 6 publication-quality `300-DPI` evaluation figures from saved NumPy/JSON metrics into `plots/`. | `_set_style()` (`L17`), `generate_all_plots()` (`L33`) |
| `src/inference.py` | Loads locked bundle with single-thread inference speedup, scores single events & sweeps, runs TreeSHAP, and persists queue atomically. | `TsunamiPredictor.predict_event()` (`L217`), `predict_sensitivity()` (`L285`), `_atomic_write_json()` (`L360`) |
| `app/server.py` | FastAPI telemetry API: Pydantic v2 validation (`422`), 50-slot audit ring buffer, queue lifecycle, `/api/system-status`, USGS failover. | `SeismicEventInput` (`L117`), `predict()` (`L200`), `sensitivity()` (`L219`), `live_usgs()` (`L320`) |
| `app/static/index.html` | Self-contained 5-tab hardware UI with PB2002 vector trench map, sensitivity curve, TPI inspector, consensus & SHAP bars. | `updateMapAndVector()` (`L2601`), `runScoring()` (`L2786`), `renderPredictionResult()` (`L2853`), `renderSensitivity()` (`L2990`) |
| `tests/test_pipeline.py` | 23 automated tests covering TPI physics, API `422` checks, sensitivity, system status, audit ring buffer, USGS failover, and concurrency. | `test_predict_strict_pydantic_validation_422()` (`L214`), `test_system_status_and_audit_log_ring_buffer()` (`L285`), `test_atomic_concurrent_review_queue_persistence()` (`L367`) |

---

## 3. Live Demo Click-Path Script (60 Seconds)

1. **Click Preset `04 SUMATRA (M9.1)` -> then `94 BOLIVIA (631km)`** (`01 SCORING TELEMETRY` -> Panel `01B` & `01F`):
   - *Takeaway:* "A shallow `9.1 Mw` subduction thrust event (Sumatra) hits `TPI = 920,182.1` (`70.8%` -> `HIGH_ALERT`), whereas a deep `8.2 Mw` rupture at `631.3 km` (Bolivia) is attenuated by `exp(-h/70)` to `TPI = 7.64` (`9.1%` -> `STAND_DOWN`)."
2. **Click Depth Node `300 km` on What-If Sensitivity Chart & Switch Mechanism to `STRIKE-SS`** (`01C // WHAT-IF SENSITIVITY`):
   - *Takeaway:* "Holding magnitude fixed and varying depth across `[10..300 km]` and mechanism across all 4 fault classes via `/api/sensitivity` proves how both hypocentral depth attenuation and Aki–Richards mechanism weight (`0.2` vs `1.0`) collapse tsunami probability."
3. **Click `MARGINAL` Preset -> Open `03 ANALYST QUEUE` -> Enter Note -> Click `CONFIRM ALERT`** (`01B` -> `Tab 03`):
   - *Takeaway:* "Events inside the `[0.35, 0.65]` uncertainty gate automatically route to an `RLock`-guarded, atomic `os.replace` review queue alongside their top TreeSHAP drivers so duty seismologists can resolve edge cases safely."
4. **Open Tab `04 BENCHMARKS & ABLATIONS` -> Click any 300-DPI Plot Thumbnail** (`Tab 04`):
   - *Takeaway:* "Calibrated `Random Forest + TPI` at the `10:1` cost-sensitive cutoff (`τ* = 0.100`) increases tsunami recall from `47.83%` (`B1` raw) to `89.86%` (`McNemar p < 0.001`), cutting asymmetric `10:1` expected loss by `46.3%` (`745 -> 400`)."
5. **Open Tab `05 AUDIT LOG`** (`Tab 05`):
   - *Takeaway:* "Every single scoring call records its exact inputs, calibrated tier, and sub-150ms inference latency inside a thread-safe 50-entry in-memory telemetry ring buffer."

---

## 4. How Each Core Technical Concept Maps to Code

| Concept | Exact File, Symbol & Line Reference | Implementation Summary |
| :--- | :--- | :--- |
| **(a) Leak-free inside-fold SMOTE** | `src/train_and_evaluate.py` -> `_make_base_pipeline()` (`L153-L195`, SMOTE at `L163-L164`), `fit_and_calibrate()` (`L213-L229`), `run_training_pipeline()` (`L289-L299`) | Withholds the 9 landmark events first (`L289`), performs stratified 60/20/20 split (`L297-L299`), and embeds `SMOTE` inside `ImbPipeline` (`L195`) so oversampling runs strictly inside training folds during `GridSearchCV` (`L214`) and CV calibration (`L228`). |
| **(b) TPI formula & Aki–Richards rake weights** | `src/tpi.py` -> `DEFAULT_MECH_WEIGHTS` (`L10-L18`), `mechanism_from_rake()` (`L37-L60`), `compute_tpi_scalar()` (`L78-L98`); `src/inference.py` -> `_resolve_mechanism()` (`L123-L127`) | Classifies rake angles (`+30°..+150°` thrust `1.0`, `-150°..-30°` normal `0.6`, else strike-slip `0.2`, unknown `0.5`) when explicit mechanism is `unknown`, then computes `10^[1.5*(Mw-5)] * exp(-h/70) * W_mech`. |
| **(c) Isotonic calibration & `τ = 0.100` cost thresholding** | `src/train_and_evaluate.py` -> `fit_and_calibrate()` (`L225-L237`), `optimize_cost_threshold()` (`L101-L122`); `src/inference.py` -> `_determine_tier()` (`L195-L215`) | Evaluates 5-fold Sigmoid vs Isotonic `CalibratedClassifierCV` by validation `log_loss` (selecting `isotonic`), then searches around Elkan's optimal `1/(1+10)=0.0909` to lock `τ* = 0.100`; `_determine_tier()` routes `[0.35, 0.65)` to `ESCALATE_REVIEW`/`REVIEW_QUEUE`. |
| **(d) TreeSHAP per-event explanation** | `src/train_and_evaluate.py` -> `shap.TreeExplainer` (`L595-L609`, bundled at `L618-L625`); `src/inference.py` -> `_compute_shap_attributions()` (`L170-L193`); `app/static/index.html` (`L2948-L2975`) | Explains individual 10-feature predictions in `<10 ms` via exact `TreeExplainer` on the uncalibrated RF estimator (`raw_rf_for_shap`), sorts drivers by `abs_shap`, and renders left/right diverging bars around `0.000`. |
| **(e) Atomic review queue + offline USGS fallback** | `src/inference.py` -> `_atomic_write_json()` (`L360-L375`), `_QUEUE_LOCK = threading.RLock()` (`L33`), `append_review_queue()` (`L388`), `resolve_review_item()` (`L404`); `app/server.py` -> `live_usgs()` (`L319-L358`) | Serializes queue mutations under an `RLock` by writing to a `.tmp` file, flushing + `os.fsync()`, and atomically swapping via `os.replace()`. `/api/live-usgs` uses `timeout=3.0` and fails over cleanly to `case_studies.json` with `"source": "offline_cache"`. |

---

## 5. Top 6 Code-Level Viva Questions

**Q1. Why is `SMOTE` placed inside `imblearn.pipeline.Pipeline` instead of oversampling `X_train` before cross-validation?**  
If SMOTE ran before `GridSearchCV` or `CalibratedClassifierCV`, synthetic minority neighbors would leak between training and validation folds, artificially inflating CV scores. Wrapping `SMOTE` inside `ImbPipeline` (`src/train_and_evaluate.py:L163-L195`) ensures synthetic points are generated solely from each fold's training split while validation folds stay 100% real data.

**Q2. Why did you calibrate probabilities with `CalibratedClassifierCV` and set the cutoff to `τ = 0.100` instead of `0.50`?**  
Unweighted trees trained under SMOTE distort class priors, so `fit_and_calibrate()` compares Platt Sigmoid vs Isotonic calibration on holdout validation log-loss (`src/train_and_evaluate.py:L226-L235`) to restore calibrated probabilities. Under a `10:1` missed-tsunami-to-false-alarm cost matrix (`COST_FN=10, COST_FP=1`), Elkan decision theory places the Bayes optimal cutoff near `1/(1+10) = 0.0909`, which empirically refines to `τ* = 0.100` (`L101-L122`) and boosts recall from `47.83%` to `89.86%`.

**Q3. Why is `shap.TreeExplainer` attached to `raw_rf_for_shap` rather than the `CalibratedClassifierCV` wrapper?**  
`TreeExplainer` exploits exact tree-path dynamic programming that only operates directly on tree ensembles (`RandomForestClassifier`), whereas a 5-fold isotonic `CalibratedClassifierCV` is a non-tree meta-estimator (`src/train_and_evaluate.py:L595-L596`). The RF pipeline gives exact feature-level additive log-odds/probability attributions (`_compute_shap_attributions()` in `src/inference.py:L170`) while isotonic mapping preserves monotonic ranking for alerts.

**Q4. How did you get `/api/predict` and `/api/sensitivity` latency under 150 ms without changing or retraining `production_bundle.joblib`?**  
Because the pickled 5-fold `RandomForestClassifier` estimators stored `n_jobs=-1`, single-row inference paid multi-thread `joblib` fork-join overhead on every fold. `_force_single_thread_in_memory()` (`src/inference.py:L62-L80`) sets `n_jobs=1` strictly in memory on load, `predict_event()` reuses the primary RF score, and `predict_sensitivity()` batches all `12` sweep rows into one matrix call (`L311-L315`), cutting latency to `~110 ms` / `~88 ms` with zero prediction change.

**Q5. How do you prevent `review_queue.json` corruption when two requests or analysts resolve items concurrently?**  
All reads, appends, and resolutions acquire a re-entrant `threading.RLock()` (`src/inference.py:L33, L378-L423`) before mutating the queue list. Writes go through `_atomic_write_json()` (`L360-L375`), which writes to a thread-ID temporary file, calls `flush()` + `os.fsync()`, and executes an atomic POSIX/Windows `os.replace()` swap tested under 8-thread concurrency (`tests/test_pipeline.py:L367`).

**Q6. What happens if someone sends invalid sensor values (like `depth = -5` or booleans) or if external campus internet fails?**  
FastAPI delegates request parsing to `SeismicEventInput` (`app/server.py:L117-L162`), whose Pydantic v2 field/model validators reject out-of-bounds numbers, `NaN`, and booleans with a structured HTTP `422` payload via `validation_exception_handler` (`L95`). If external internet fails, `/api/live-usgs` times out in `3.0 s` to `case_studies.json` (`"source": "offline_cache"`, `L330-L357`) and `app/static/index.html` renders all `1,129` PB2002 trenches via local inline SVG with system font fallbacks.
