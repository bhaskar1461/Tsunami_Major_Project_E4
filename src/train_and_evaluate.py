"""End-to-end training, calibration, cost-sensitive threshold optimization, ablations (A1-A6), and evaluation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from scipy.stats import wilcoxon
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    fbeta_score,
    log_loss,
    matthews_corrcoef,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, StratifiedShuffleSplit, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from src.preprocess import (
    FULL_FEATURE_COLS,
    LANDMARK_SPECS,
    RAW_FEATURE_COLS,
    build_feature_columns,
    compute_subduction_distances,
    run_preprocessing,
)
from src.tpi import compute_tpi_scalar

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"

RANDOM_STATE = 42
COST_FN = 10.0
COST_FP = 1.0


def compute_metrics(
    y_true: np.ndarray,
    probs: np.ndarray,
    threshold: float,
    cost_fn: float = COST_FN,
    cost_fp: float = COST_FP,
) -> dict[str, Any]:
    """Compute binary classification metrics, cost-weighted loss, and fixed-FA recall."""
    preds = (probs >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
    roc = roc_auc_score(y_true, probs) if len(np.unique(y_true)) > 1 else 0.0
    ap = average_precision_score(y_true, probs) if len(np.unique(y_true)) > 1 else 0.0
    exp_loss = float(cost_fn * fn + cost_fp * fp)

    # Recall at <= 10 false alarms per 100 events (on test partition)
    max_fp = max(1, int(math.floor(0.10 * len(y_true))))
    best_rec_budget = 0.0
    for thr in np.unique(probs):
        p_t = (probs >= thr).astype(int)
        _, fp_t, _, tp_t = confusion_matrix(y_true, p_t, labels=[0, 1]).ravel()
        if fp_t <= max_fp:
            best_rec_budget = max(best_rec_budget, tp_t / max(1, int((y_true == 1).sum())))

    return {
        "threshold": round(float(threshold), 4),
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, preds, zero_division=0)), 4),
        "f2": round(float(fbeta_score(y_true, preds, beta=2, zero_division=0)), 4),
        "mcc": round(float(matthews_corrcoef(y_true, preds)), 4),
        "roc_auc": round(float(roc), 4),
        "pr_auc": round(float(ap), 4),
        "expected_loss": round(exp_loss, 2),
        "recall_at_fa10": round(float(best_rec_budget), 4),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
        "fa_per_100": round(100.0 * fp / max(1, len(y_true)), 2),
    }


def optimize_cost_threshold(
    y_val: np.ndarray,
    val_probs: np.ndarray,
    cost_fn: float = COST_FN,
    cost_fp: float = COST_FP,
) -> float:
    """Empirically refine threshold around Elkan theoretical optimum on validation fold."""
    theoretical = cost_fp / (cost_fp + cost_fn)
    grid = np.unique(np.concatenate([np.linspace(0.03, 0.70, 135), [theoretical]]))
    best_thr = theoretical
    best_loss = float("inf")
    best_dist = float("inf")
    for thr in grid:
        preds = (val_probs >= thr).astype(int)
        _, fp, fn, _ = confusion_matrix(y_val, preds, labels=[0, 1]).ravel()
        loss = cost_fn * fn + cost_fp * fp
        dist = abs(thr - theoretical)
        if loss < best_loss or (loss == best_loss and dist < best_dist):
            best_loss = loss
            best_thr = float(thr)
            best_dist = dist
    return float(best_thr)


def mcnemar_test_pvalue(y_true: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray) -> dict[str, Any]:
    """Exact/asymptotic McNemar test comparing two binary classifiers on identical samples."""
    corr_a = pred_a == y_true
    corr_b = pred_b == y_true
    n01 = int(np.sum((~corr_a) & corr_b))  # A wrong, B right
    n10 = int(np.sum(corr_a & (~corr_b)))  # A right, B wrong
    n_disc = n01 + n10
    if n_disc == 0:
        return {"n01": 0, "n10": 0, "statistic": 0.0, "p_value": 1.0, "significant_005": False}
    from scipy.stats import binomtest

    if n_disc < 25:
        pval = float(binomtest(min(n01, n10), n=n_disc, p=0.5).pvalue)
        stat = float(abs(n01 - n10))
    else:
        stat = ((abs(n01 - n10) - 1.0) ** 2) / float(n_disc)
        from scipy.stats import chi2

        pval = float(chi2.sf(stat, df=1))
    return {
        "n01_proposed_wins": n01,
        "n10_baseline_wins": n10,
        "statistic": round(float(stat), 4),
        "p_value": round(float(pval), 6),
        "significant_005": bool(pval < 0.05),
    }


def _make_base_pipeline(
    family: str,
    use_smote: bool = True,
    seed: int = RANDOM_STATE,
    tuned_params: dict[str, Any] | None = None,
) -> tuple[Any, dict[str, list[Any]]]:
    """Build leak-free imblearn/sklearn pipeline and parameter search grid."""
    steps: list[tuple[str, Any]] = []
    if family in ("svm", "lr"):
        steps.append(("scaler", StandardScaler()))
    if use_smote:
        steps.append(("smote", SMOTE(random_state=seed, k_neighbors=5)))

    if family == "rf":
        clf = RandomForestClassifier(random_state=seed, n_jobs=-1)
        grid = {
            "clf__n_estimators": [100, 300],
            "clf__max_depth": [None, 10, 20],
            "clf__min_samples_split": [2, 5],
            "clf__min_samples_leaf": [1, 2],
        }
    elif family == "svm":
        clf = SVC(kernel="rbf", probability=True, random_state=seed)
        grid = {
            "clf__C": [0.1, 1.0, 10.0, 50.0],
            "clf__gamma": ["scale", "auto", 0.01, 0.1],
        }
    elif family == "lr":
        clf = LogisticRegression(max_iter=2000, random_state=seed)
        grid = {
            "clf__C": [0.01, 0.1, 1.0, 10.0],
            "clf__l1_ratio": [0.0, 1.0],
            "clf__solver": ["liblinear"],
        }
    else:
        raise ValueError(f"Unknown model family: {family}")

    if tuned_params:
        clean = {k.replace("clf__", ""): v for k, v in tuned_params.items()}
        clf.set_params(**clean)

    steps.append(("clf", clf))
    return ImbPipeline(steps=steps), grid


def fit_and_calibrate(
    family: str,
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_val: pd.DataFrame,
    y_val: np.ndarray,
    tune: bool = True,
    tuned_params: dict[str, Any] | None = None,
    seed: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Tune with StratifiedKFold CV, select Isotonic vs Platt calibration by val log-loss, and tune tau*."""
    pipe, grid = _make_base_pipeline(family=family, use_smote=True, seed=seed, tuned_params=tuned_params)
    best_params = dict(tuned_params or {})

    if tune:
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        gs = GridSearchCV(pipe, grid, scoring="average_precision", cv=cv, n_jobs=-1, refit=True)
        gs.fit(X_train, y_train)
        fitted_pipe = gs.best_estimator_
        best_params = gs.best_params_
    else:
        fitted_pipe = pipe.fit(X_train, y_train)

    uncal_val_probs = fitted_pipe.predict_proba(X_val)[:, 1]
    uncal_ll = float(log_loss(y_val, np.clip(uncal_val_probs, 1e-6, 1 - 1e-6)))

    # Select best post-hoc calibration (Platt sigmoid vs isotonic) via Stratified CV on training folds
    cal_candidates: dict[str, tuple[Any, float, np.ndarray]] = {}
    for method in ("sigmoid", "isotonic"):
        fresh_pipe, _ = _make_base_pipeline(family=family, use_smote=True, seed=seed, tuned_params=best_params)
        cal = CalibratedClassifierCV(estimator=fresh_pipe, method=method, cv=5)
        cal.fit(X_train, y_train)
        vp = cal.predict_proba(X_val)[:, 1]
        ll = float(log_loss(y_val, np.clip(vp, 1e-6, 1 - 1e-6)))
        cal_candidates[method] = (cal, ll, vp)

    best_cal_name = min(cal_candidates.keys(), key=lambda m: cal_candidates[m][1])
    best_cal_model, best_cal_ll, val_probs = cal_candidates[best_cal_name]

    tau_opt = optimize_cost_threshold(y_val, val_probs, cost_fn=COST_FN, cost_fp=COST_FP)
    return {
        "uncalibrated_pipe": fitted_pipe,
        "calibrated_model": best_cal_model,
        "calibration_method": best_cal_name,
        "uncalibrated_val_logloss": round(uncal_ll, 4),
        "sigmoid_val_logloss": round(cal_candidates["sigmoid"][1], 4),
        "isotonic_val_logloss": round(cal_candidates["isotonic"][1], 4),
        "best_params": {k.replace("clf__", ""): v for k, v in best_params.items()},
        "optimal_threshold": float(tau_opt),
        "val_probs": val_probs,
    }


def _evaluate_model_with_tpi_toggle(
    family: str,
    X_tr: pd.DataFrame,
    y_tr: np.ndarray,
    X_va: pd.DataFrame,
    y_va: np.ndarray,
    X_te: pd.DataFrame,
    y_te: np.ndarray,
    feature_cols: list[str],
    tuned_params: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], np.ndarray, Any]:
    res = fit_and_calibrate(
        family=family,
        X_train=X_tr[feature_cols],
        y_train=y_tr,
        X_val=X_va[feature_cols],
        y_val=y_va,
        tune=(tuned_params is None),
        tuned_params=tuned_params,
    )
    te_probs = res["calibrated_model"].predict_proba(X_te[feature_cols])[:, 1]
    metrics = compute_metrics(y_te, te_probs, threshold=res["optimal_threshold"])
    return {**metrics, "calibration": res["calibration_method"], "best_params": res["best_params"], "res": res}, te_probs, res["calibrated_model"]


def run_training_pipeline(
    csv_path: Path = DATA_PROCESSED / "merged_tsunami_dataset.csv",
    artifacts_dir: Path = ARTIFACTS_DIR,
) -> dict[str, Any]:
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    if not csv_path.exists():
        df, dataset_summary = run_preprocessing()
    else:
        df = pd.read_csv(csv_path)
        summary_file = csv_path.parent / "dataset_summary.json"
        dataset_summary = json.loads(summary_file.read_text(encoding="utf-8")) if summary_file.exists() else {}

    # Withhold historical landmark case studies strictly from training/validation folds
    landmark_mask = df["is_landmark_case_study"].fillna(False).astype(bool)
    non_landmark_df = df.loc[~landmark_mask].copy().reset_index(drop=True)
    landmark_df = df.loc[landmark_mask].copy().reset_index(drop=True)

    # Ensure landmark cases sit only in out-of-sample evaluation (not in training/val);
    # Core 60/20/20 stratified split on non-landmark events so repeated splits stay leak-free
    idx_all = np.arange(len(non_landmark_df))
    y_all = non_landmark_df["tsunami"].astype(int).to_numpy()
    idx_tv, idx_test = train_test_split(idx_all, test_size=0.20, stratify=y_all, random_state=RANDOM_STATE)
    y_tv = y_all[idx_tv]
    idx_train, idx_val = train_test_split(idx_tv, test_size=0.25, stratify=y_tv, random_state=RANDOM_STATE)  # 0.25 * 0.80 = 0.20

    train_df = non_landmark_df.iloc[idx_train].reset_index(drop=True)
    val_df = non_landmark_df.iloc[idx_val].reset_index(drop=True)
    test_df = non_landmark_df.iloc[idx_test].reset_index(drop=True)

    y_train = train_df["tsunami"].astype(int).to_numpy()
    y_val = val_df["tsunami"].astype(int).to_numpy()
    y_test = test_df["tsunami"].astype(int).to_numpy()

    X_train_full = train_df[FULL_FEATURE_COLS]
    X_val_full = val_df[FULL_FEATURE_COLS]
    X_test_full = test_df[FULL_FEATURE_COLS]

    print(f"Splits -> Train: {len(train_df)} (pos={y_train.sum()}) | Val: {len(val_df)} (pos={y_val.sum()}) | Test: {len(test_df)} (pos={y_test.sum()}) | Withheld Landmarks: {len(landmark_df)}")

    # ------------------------------------------------------------
    # BASELINES B1, B2, B3, B4
    # ------------------------------------------------------------
    print("Training Baselines B1-B4...")
    # B1: Random Forest on raw parameters only, no SMOTE, default threshold 0.5
    b1_rf = RandomForestClassifier(n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1)
    b1_rf.fit(train_df[RAW_FEATURE_COLS], y_train)
    b1_probs = b1_rf.predict_proba(test_df[RAW_FEATURE_COLS])[:, 1]
    b1_metrics = {"model": "B1: RF raw", **compute_metrics(y_test, b1_probs, threshold=0.50)}

    # B2: B1 + fold-safe SMOTE, default threshold 0.5
    b2_pipe = ImbPipeline([("smote", SMOTE(random_state=RANDOM_STATE)), ("clf", RandomForestClassifier(n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1))])
    b2_pipe.fit(train_df[RAW_FEATURE_COLS], y_train)
    b2_probs = b2_pipe.predict_proba(test_df[RAW_FEATURE_COLS])[:, 1]
    b2_metrics = {"model": "B2: RF + SMOTE", **compute_metrics(y_test, b2_probs, threshold=0.50)}

    # B3: Proposed RF pipeline WITHOUT TPI (cost-sensitive threshold + calibration)
    b3_out, b3_probs, _ = _evaluate_model_with_tpi_toggle(
        "rf", train_df, y_train, val_df, y_val, test_df, y_test, RAW_FEATURE_COLS
    )
    b3_metrics = {"model": "B3: Pipeline w/o TPI", **{k: v for k, v in b3_out.items() if k not in ("res",)}}

    # B4: Classical manual screening threshold rule (Mw >= 7.0 and depth <= 70 km)
    b4_preds = ((test_df["magnitude"] >= 7.0) & (test_df["depth_km"] <= 70.0)).astype(float).to_numpy()
    b4_metrics = {"model": "B4: Threshold Rule", **compute_metrics(y_test, b4_preds, threshold=0.50)}

    # ------------------------------------------------------------
    # PROPOSED MODELS (RF + TPI, SVM + TPI, LR + TPI)
    # ------------------------------------------------------------
    print("Training Proposed models (RF + TPI, SVM + TPI, LR + TPI) with GridSearchCV & Calibration...")
    prop_rf_out, prop_rf_probs, prop_rf_cal = _evaluate_model_with_tpi_toggle(
        "rf", train_df, y_train, val_df, y_val, test_df, y_test, FULL_FEATURE_COLS
    )
    prop_svm_out, prop_svm_probs, prop_svm_cal = _evaluate_model_with_tpi_toggle(
        "svm", train_df, y_train, val_df, y_val, test_df, y_test, FULL_FEATURE_COLS
    )
    prop_lr_out, prop_lr_probs, prop_lr_cal = _evaluate_model_with_tpi_toggle(
        "lr", train_df, y_train, val_df, y_val, test_df, y_test, FULL_FEATURE_COLS
    )

    # Also evaluate default-threshold (0.5) transparency metrics for Proposed RF
    prop_rf_default05 = compute_metrics(y_test, prop_rf_probs, threshold=0.50)

    comparative_table = [
        b1_metrics,
        b2_metrics,
        b3_metrics,
        b4_metrics,
        {"model": "Proposed (RF + TPI)", **{k: v for k, v in prop_rf_out.items() if k not in ("res",)}},
        {"model": "Proposed (SVM + TPI)", **{k: v for k, v in prop_svm_out.items() if k not in ("res",)}},
        {"model": "Proposed (LR + TPI)", **{k: v for k, v in prop_lr_out.items() if k not in ("res",)}},
    ]

    # ------------------------------------------------------------
    # SAVE PLOT ARRAYS (.npz) FOR ROC & PR CURVES
    # ------------------------------------------------------------
    curve_map = {
        "B1_RF_raw": b1_probs,
        "B2_RF_SMOTE": b2_probs,
        "B3_Pipeline_no_TPI": b3_probs,
        "Proposed_RF_TPI": prop_rf_probs,
        "Proposed_SVM_TPI": prop_svm_probs,
        "Proposed_LR_TPI": prop_lr_probs,
    }
    npz_dict: dict[str, Any] = {}
    for ck, cprobs in curve_map.items():
        fpr, tpr, _ = roc_curve(y_test, cprobs)
        prec, rec, _ = precision_recall_curve(y_test, cprobs)
        npz_dict[f"{ck}__fpr"] = fpr
        npz_dict[f"{ck}__tpr"] = tpr
        npz_dict[f"{ck}__roc_auc"] = np.array([roc_auc_score(y_test, cprobs)])
        npz_dict[f"{ck}__pr_prec"] = prec
        npz_dict[f"{ck}__pr_rec"] = rec
        npz_dict[f"{ck}__pr_auc"] = np.array([average_precision_score(y_test, cprobs)])
    np.savez(artifacts_dir / "plot_arrays.npz", **npz_dict)

    # ------------------------------------------------------------
    # ABLATION A1: TPI ACROSS ALL 3 MODEL FAMILIES
    # ------------------------------------------------------------
    print("Running Ablations A1-A6...")
    # Train SVM & LR without TPI using identical best hyperparams
    svm_no_tpi, _, _ = _evaluate_model_with_tpi_toggle(
        "svm", train_df, y_train, val_df, y_val, test_df, y_test, RAW_FEATURE_COLS,
        tuned_params={f"clf__{k}": v for k, v in prop_svm_out["best_params"].items()},
    )
    lr_no_tpi, _, _ = _evaluate_model_with_tpi_toggle(
        "lr", train_df, y_train, val_df, y_val, test_df, y_test, RAW_FEATURE_COLS,
        tuned_params={f"clf__{k}": v for k, v in prop_lr_out["best_params"].items()},
    )
    ablation_a1_tpi = []
    for label, wo, wi in [
        ("Random Forest", b3_out, prop_rf_out),
        ("SVM (RBF)", svm_no_tpi, prop_svm_out),
        ("Logistic Regression", lr_no_tpi, prop_lr_out),
    ]:
        ablation_a1_tpi.append({
            "model": label,
            "recall_without_tpi": wo["recall"],
            "recall_with_tpi": wi["recall"],
            "delta_recall": round(wi["recall"] - wo["recall"], 4),
            "f1_without_tpi": wo["f1"],
            "f1_with_tpi": wi["f1"],
            "delta_f1": round(wi["f1"] - wo["f1"], 4),
            "expected_loss_without_tpi": wo["expected_loss"],
            "expected_loss_with_tpi": wi["expected_loss"],
            "delta_expected_loss": round(wi["expected_loss"] - wo["expected_loss"], 2),
        })

    # ------------------------------------------------------------
    # ABLATION A2: MECHANISM WEIGHTS (Differentiated vs Uniform 0.5)
    # ------------------------------------------------------------
    tr_uni = build_feature_columns(train_df, depth_scale_km=70.0, uniform_mech=True)
    va_uni = build_feature_columns(val_df, depth_scale_km=70.0, uniform_mech=True)
    te_uni = build_feature_columns(test_df, depth_scale_km=70.0, uniform_mech=True)
    rf_params = {f"clf__{k}": v for k, v in prop_rf_out["best_params"].items()}
    a2_uni, _, _ = _evaluate_model_with_tpi_toggle(
        "rf", tr_uni, y_train, va_uni, y_val, te_uni, y_test, FULL_FEATURE_COLS, tuned_params=rf_params
    )
    ablation_a2_mech_weights = [
        {"scheme": "Differentiated (1.0 / 0.6 / 0.2 / 0.5)", **{k: prop_rf_out[k] for k in ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "expected_loss")}},
        {"scheme": "Uniform Mechanism Weight (0.5)", **{k: a2_uni[k] for k in ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "expected_loss")}},
    ]

    # ------------------------------------------------------------
    # ABLATION A3: DEPTH ATTENUATION SCALE lambda = 50 / 70 / 90 km
    # ------------------------------------------------------------
    ablation_a3_depth_scale = []
    for lam in (50.0, 70.0, 90.0):
        if lam == 70.0:
            res_l = prop_rf_out
        else:
            tr_l = build_feature_columns(train_df, depth_scale_km=lam, uniform_mech=False)
            va_l = build_feature_columns(val_df, depth_scale_km=lam, uniform_mech=False)
            te_l = build_feature_columns(test_df, depth_scale_km=lam, uniform_mech=False)
            res_l, _, _ = _evaluate_model_with_tpi_toggle(
                "rf", tr_l, y_train, va_l, y_val, te_l, y_test, FULL_FEATURE_COLS, tuned_params=rf_params
            )
        ablation_a3_depth_scale.append({
            "depth_scale_km": int(lam),
            "recall": res_l["recall"],
            "precision": res_l["precision"],
            "f1": res_l["f1"],
            "pr_auc": res_l["pr_auc"],
            "expected_loss": res_l["expected_loss"],
        })

    # ------------------------------------------------------------
    # ABLATION A4: COST RATIO SWEEP (1:1, 5:1, 10:1, 20:1)
    # ------------------------------------------------------------
    val_probs_rf = prop_rf_out["res"]["val_probs"]
    ablation_a4_cost_ratio = []
    for label, cfn, cfp in [("1:1", 1.0, 1.0), ("5:1", 5.0, 1.0), ("10:1", 10.0, 1.0), ("20:1", 20.0, 1.0)]:
        tau_c = optimize_cost_threshold(y_val, val_probs_rf, cost_fn=cfn, cost_fp=cfp)
        m_c = compute_metrics(y_test, prop_rf_probs, threshold=tau_c, cost_fn=COST_FN, cost_fp=COST_FP)
        ablation_a4_cost_ratio.append({
            "cost_ratio_label": label,
            "threshold": round(float(tau_c), 4),
            "recall": m_c["recall"],
            "precision": m_c["precision"],
            "f1": m_c["f1"],
            "false_alarms_per_100": m_c["fa_per_100"],
            "expected_loss_at_10_to_1": m_c["expected_loss"],
        })

    # ------------------------------------------------------------
    # ABLATION A5: CALIBRATION (Isotonic vs Platt vs Uncalibrated)
    # ------------------------------------------------------------
    uncal_rf_test_probs = prop_rf_out["res"]["uncalibrated_pipe"].predict_proba(X_test_full)[:, 1]
    uncal_rf_tau = optimize_cost_threshold(y_val, prop_rf_out["res"]["uncalibrated_pipe"].predict_proba(X_val_full)[:, 1])
    ablation_a5_calibration = [
        {
            "method": "Uncalibrated RF",
            "val_logloss": prop_rf_out["res"]["uncalibrated_val_logloss"],
            "test_logloss": round(float(log_loss(y_test, np.clip(uncal_rf_test_probs, 1e-6, 1 - 1e-6))), 4),
            **{k: compute_metrics(y_test, uncal_rf_test_probs, uncal_rf_tau)[k] for k in ("recall", "precision", "expected_loss")},
        },
        {
            "method": f"Selected Calibrated ({prop_rf_out['calibration']})",
            "val_logloss": min(prop_rf_out["res"]["sigmoid_val_logloss"], prop_rf_out["res"]["isotonic_val_logloss"]),
            "test_logloss": round(float(log_loss(y_test, np.clip(prop_rf_probs, 1e-6, 1 - 1e-6))), 4),
            **{k: prop_rf_out[k] for k in ("recall", "precision", "expected_loss")},
        },
        {
            "method": "Sigmoid (Platt) val_logloss",
            "val_logloss": prop_rf_out["res"]["sigmoid_val_logloss"],
            "test_logloss": round(float(log_loss(y_test, np.clip(prop_rf_probs, 1e-6, 1 - 1e-6))), 4) if prop_rf_out["calibration"] == "sigmoid" else None,
            "recall": prop_rf_out["recall"] if prop_rf_out["calibration"] == "sigmoid" else None,
            "precision": prop_rf_out["precision"] if prop_rf_out["calibration"] == "sigmoid" else None,
            "expected_loss": prop_rf_out["expected_loss"] if prop_rf_out["calibration"] == "sigmoid" else None,
        },
        {
            "method": "Isotonic val_logloss",
            "val_logloss": prop_rf_out["res"]["isotonic_val_logloss"],
            "test_logloss": round(float(log_loss(y_test, np.clip(prop_rf_probs, 1e-6, 1 - 1e-6))), 4) if prop_rf_out["calibration"] == "isotonic" else None,
            "recall": prop_rf_out["recall"] if prop_rf_out["calibration"] == "isotonic" else None,
            "precision": prop_rf_out["precision"] if prop_rf_out["calibration"] == "isotonic" else None,
            "expected_loss": prop_rf_out["expected_loss"] if prop_rf_out["calibration"] == "isotonic" else None,
        },
    ]

    # ------------------------------------------------------------
    # ABLATION A6: UNCERTAINTY GATE BAND WIDTH SWEEP
    # ------------------------------------------------------------
    ablation_a6_uncertainty_gate = []
    tau_op = prop_rf_out["threshold"]
    for lo, hi, desc in [(0.45, 0.55, "Narrow [0.45, 0.55]"), (0.35, 0.65, "Default [0.35, 0.65]"), (0.20, 0.75, "Conservative [0.20, 0.75]")]:
        in_band = (prop_rf_probs >= lo) & (prop_rf_probs < hi)
        auto_mask = ~in_band
        preds_all = (prop_rf_probs >= tau_op).astype(int)
        errors_all = preds_all != y_test
        absorbed = int(np.sum(errors_all & in_band))
        total_err = max(1, int(np.sum(errors_all)))
        ablation_a6_uncertainty_gate.append({
            "band": desc,
            "review_queue_pct": round(100.0 * float(np.mean(in_band)), 2),
            "automated_coverage_pct": round(100.0 * float(np.mean(auto_mask)), 2),
            "total_errors": int(np.sum(errors_all)),
            "errors_absorbed_into_review": absorbed,
            "error_absorption_pct": round(100.0 * absorbed / total_err, 2),
        })

    # ------------------------------------------------------------
    # STATISTICAL TESTING (McNemar on test set + 5-seed Stratified Splits Wilcoxon)
    # ------------------------------------------------------------
    print("Running McNemar & 5-seed Repeated Stratified Split Wilcoxon significance tests...")
    prop_rf_preds = (prop_rf_probs >= tau_op).astype(int)
    mcnemar_vs_b1 = mcnemar_test_pvalue(y_test, prop_rf_preds, (b1_probs >= 0.50).astype(int))
    mcnemar_vs_b3 = mcnemar_test_pvalue(y_test, prop_rf_preds, (b3_probs >= b3_metrics["threshold"]).astype(int))
    mcnemar_vs_b4 = mcnemar_test_pvalue(y_test, prop_rf_preds, b4_preds.astype(int))

    sss = StratifiedShuffleSplit(n_splits=5, test_size=0.20, random_state=RANDOM_STATE)
    b1_rec_splits, prop_rec_splits = [], []
    b1_loss_splits, prop_loss_splits = [], []
    for seed_i, (tv_i, te_i) in enumerate(sss.split(non_landmark_df, y_all)):
        tr_i, va_i = train_test_split(tv_i, test_size=0.25, stratify=y_all[tv_i], random_state=100 + seed_i)
        d_tr, d_va, d_te = non_landmark_df.iloc[tr_i], non_landmark_df.iloc[va_i], non_landmark_df.iloc[te_i]
        y_tri, y_vai, y_tei = y_all[tr_i], y_all[va_i], y_all[te_i]
        m_b1 = RandomForestClassifier(n_estimators=200, random_state=100 + seed_i, n_jobs=-1)
        m_b1.fit(d_tr[RAW_FEATURE_COLS], y_tri)
        pb1 = m_b1.predict_proba(d_te[RAW_FEATURE_COLS])[:, 1]
        mb1 = compute_metrics(y_tei, pb1, 0.50)

        res_pi = fit_and_calibrate(
            "rf", d_tr[FULL_FEATURE_COLS], y_tri, d_va[FULL_FEATURE_COLS], y_vai,
            tune=False, tuned_params=rf_params, seed=100 + seed_i
        )
        ppi = res_pi["calibrated_model"].predict_proba(d_te[FULL_FEATURE_COLS])[:, 1]
        mpi = compute_metrics(y_tei, ppi, res_pi["optimal_threshold"])
        b1_rec_splits.append(mb1["recall"])
        prop_rec_splits.append(mpi["recall"])
        b1_loss_splits.append(mb1["expected_loss"])
        prop_loss_splits.append(mpi["expected_loss"])

    try:
        w_rec_stat, w_rec_p = wilcoxon(prop_rec_splits, b1_rec_splits, alternative="greater")
    except Exception:
        w_rec_stat, w_rec_p = 0.0, 1.0
    try:
        w_loss_stat, w_loss_p = wilcoxon(prop_loss_splits, b1_loss_splits, alternative="less")
    except Exception:
        w_loss_stat, w_loss_p = 0.0, 1.0

    statistical_tests = {
        "mcnemar_proposed_vs_b1_raw": mcnemar_vs_b1,
        "mcnemar_proposed_vs_b3_no_tpi": mcnemar_vs_b3,
        "mcnemar_proposed_vs_b4_threshold": mcnemar_vs_b4,
        "repeated_5_splits": {
            "b1_recall_mean_std": f"{np.mean(b1_rec_splits):.4f} +/- {np.std(b1_rec_splits):.4f}",
            "proposed_recall_mean_std": f"{np.mean(prop_rec_splits):.4f} +/- {np.std(prop_rec_splits):.4f}",
            "b1_loss_mean_std": f"{np.mean(b1_loss_splits):.1f} +/- {np.std(b1_loss_splits):.1f}",
            "proposed_loss_mean_std": f"{np.mean(prop_loss_splits):.1f} +/- {np.std(prop_loss_splits):.1f}",
            "wilcoxon_recall_p": round(float(w_rec_p), 5),
            "wilcoxon_loss_p": round(float(w_loss_p), 5),
        },
    }

    # ------------------------------------------------------------
    # TREESHAP GLOBAL IMPORTANCE & PRODUCTION BUNDLE
    # ------------------------------------------------------------
    print("Computing TreeSHAP global feature importances...")
    raw_rf_for_shap = prop_rf_out["res"]["uncalibrated_pipe"].named_steps["clf"]
    explainer = shap.TreeExplainer(raw_rf_for_shap)
    shap_raw = explainer.shap_values(X_test_full)
    if isinstance(shap_raw, list):
        shap_pos = np.asarray(shap_raw[1])
    else:
        arr = np.asarray(shap_raw)
        shap_pos = arr[:, :, 1] if arr.ndim == 3 else arr

    mean_abs = np.mean(np.abs(shap_pos), axis=0)
    global_shap_importance = sorted(
        [{"feature": col, "mean_abs_shap": round(float(mean_abs[i]), 5)} for i, col in enumerate(FULL_FEATURE_COLS)],
        key=lambda d: d["mean_abs_shap"],
        reverse=True,
    )

    bundle = {
        "primary_model_name": "Random Forest",
        "calibrated_models": {
            "Random Forest": prop_rf_cal,
            "SVM (RBF)": prop_svm_cal,
            "Logistic Regression": prop_lr_cal,
        },
        "raw_rf_for_shap": raw_rf_for_shap,
        "tree_shap_explainer": explainer,
        "optimal_threshold": float(tau_op),
        "feature_cols": FULL_FEATURE_COLS,
        "gate_low": 0.35,
        "gate_high": 0.65,
    }
    joblib.dump(bundle, artifacts_dir / "production_bundle.joblib")

    # ------------------------------------------------------------
    # SCORE WITHHELD LANDMARK CASE STUDIES (using Predictor contract)
    # ------------------------------------------------------------
    from src.inference import TsunamiPredictor

    predictor = TsunamiPredictor(artifacts_dir=artifacts_dir, raw_dir=RAW_DIR)
    case_studies: list[dict[str, Any]] = []
    matched_keys = set(landmark_df["landmark_key"].tolist()) if len(landmark_df) else set()
    for _, row in landmark_df.iterrows():
        pred = predictor.predict_event(
            magnitude=float(row["magnitude"]),
            depth_km=float(row["depth_km"]),
            latitude=float(row["latitude"]),
            longitude=float(row["longitude"]),
            mechanism=str(row["mechanism"]),
            event_name=str(row["landmark_name"]),
            dist_to_subduction_km=float(row["dist_to_subduction_km"]),
            enqueue_if_review=False,
        )
        case_studies.append({
            "landmark_key": row["landmark_key"],
            "landmark_name": row["landmark_name"],
            "magnitude": float(row["magnitude"]),
            "depth_km": float(row["depth_km"]),
            "mechanism": str(row["mechanism"]),
            "tpi": pred["tpi"],
            "historical_tsunami": int(row["tsunami"]),
            "calibrated_probability": pred["calibrated_probability"],
            "cost_sensitive_label": pred["cost_sensitive_label"],
            "action_tier": pred["action_tier"],
            "top_3_drivers": pred["top_3_drivers"],
            "tests_what": row["landmark_tests"],
            "source": "withheld_catalog_record",
        })

    # Ensure any landmark from pre-1970 / spec missing in matched mask uses spec metadata cleanly
    for key, name, yr, mo, dy, mag, lat, lon, expected_lbl, mech, tests_what in LANDMARK_SPECS:
        if key not in matched_keys:
            fallback_depth = 30.0 if expected_lbl == 1 else (631.0 if "bolivia" in key else 13.0)
            pred = predictor.predict_event(
                magnitude=mag, depth_km=fallback_depth, latitude=lat, longitude=lon,
                mechanism=mech, event_name=name, enqueue_if_review=False,
            )
            case_studies.append({
                "landmark_key": key,
                "landmark_name": name,
                "magnitude": mag,
                "depth_km": fallback_depth,
                "mechanism": mech,
                "tpi": pred["tpi"],
                "historical_tsunami": expected_lbl,
                "calibrated_probability": pred["calibrated_probability"],
                "cost_sensitive_label": pred["cost_sensitive_label"],
                "action_tier": pred["action_tier"],
                "top_3_drivers": pred["top_3_drivers"],
                "tests_what": tests_what,
                "source": "spec_fallback",
            })

    (artifacts_dir / "case_studies.json").write_text(json.dumps(case_studies, indent=2), encoding="utf-8")

    metrics_summary = {
        "dataset_summary": dataset_summary,
        "split_sizes": {
            "train": int(len(train_df)),
            "train_pos": int(y_train.sum()),
            "val": int(len(val_df)),
            "val_pos": int(y_val.sum()),
            "test": int(len(test_df)),
            "test_pos": int(y_test.sum()),
            "withheld_landmarks": int(len(landmark_df)),
        },
        "operating_threshold": round(float(tau_op), 4),
        "theoretical_elkan_threshold": round(float(COST_FP / (COST_FP + COST_FN)), 4),
        "curve_keys": list(curve_map.keys()),
        "comparative_table": comparative_table,
        "proposed_rf_at_default_050": prop_rf_default05,
        "ablation_a1_tpi": ablation_a1_tpi,
        "ablation_a2_mech_weights": ablation_a2_mech_weights,
        "ablation_a3_depth_scale": ablation_a3_depth_scale,
        "ablation_a4_cost_ratio": ablation_a4_cost_ratio,
        "ablation_a5_calibration": ablation_a5_calibration,
        "ablation_a6_uncertainty_gate": ablation_a6_uncertainty_gate,
        "statistical_tests": statistical_tests,
        "global_shap_importance": global_shap_importance,
    }
    (artifacts_dir / "metrics_summary.json").write_text(json.dumps(metrics_summary, indent=2), encoding="utf-8")
    print("Training, calibration, ablations A1-A6, and artifact export complete!")
    return metrics_summary


if __name__ == "__main__":
    summary = run_training_pipeline()
    print(json.dumps(summary["comparative_table"], indent=2))
