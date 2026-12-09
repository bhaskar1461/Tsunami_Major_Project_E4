"""Generate 300-DPI publication plots from real computed evaluation artifacts."""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
PLOTS_DIR = PROJECT_ROOT / "plots"


def _set_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FAFBFC",
        }
    )


def generate_all_plots(artifacts_dir: Path = ARTIFACTS_DIR, plots_dir: Path = PLOTS_DIR) -> list[Path]:
    _set_style()
    plots_dir.mkdir(parents=True, exist_ok=True)
    summary = json.loads((artifacts_dir / "metrics_summary.json").read_text(encoding="utf-8"))
    arrays = np.load(artifacts_dir / "plot_arrays.npz", allow_pickle=True)
    generated: list[Path] = []

    # 1. ROC & PR Curves
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), dpi=300)
    curves = summary["curve_keys"]
    palette = {
        "B1_RF_raw": ("#64748B", "--"),
        "B2_RF_SMOTE": ("#94A3B8", "-."),
        "B3_Pipeline_no_TPI": ("#D97706", ":"),
        "Proposed_RF_TPI": ("#1B365D", "-"),
        "Proposed_SVM_TPI": ("#0D9488", "-"),
        "Proposed_LR_TPI": ("#7C3AED", "-"),
    }
    labels_map = {
        "B1_RF_raw": "B1: RF Raw",
        "B2_RF_SMOTE": "B2: RF + SMOTE",
        "B3_Pipeline_no_TPI": "B3: Pipeline w/o TPI",
        "Proposed_RF_TPI": "Proposed (RF + TPI)",
        "Proposed_SVM_TPI": "Proposed (SVM + TPI)",
        "Proposed_LR_TPI": "Proposed (LR + TPI)",
    }
    for key in curves:
        c, ls = palette.get(key, ("#334155", "-"))
        lbl = labels_map.get(key, key)
        fpr = arrays[f"{key}__fpr"]
        tpr = arrays[f"{key}__tpr"]
        roc_auc = float(arrays[f"{key}__roc_auc"][0])
        axes[0].plot(fpr, tpr, color=c, linestyle=ls, lw=2.0, label=f"{lbl} (AUC={roc_auc:.3f})")

        prec = arrays[f"{key}__pr_prec"]
        rec = arrays[f"{key}__pr_rec"]
        pr_auc = float(arrays[f"{key}__pr_auc"][0])
        axes[1].plot(rec, prec, color=c, linestyle=ls, lw=2.0, label=f"{lbl} (AP={pr_auc:.3f})")

    axes[0].plot([0, 1], [0, 1], "k--", lw=0.9, alpha=0.5)
    axes[0].set_title("ROC Curves (Test Partition)")
    axes[0].set_xlabel("False Positive Rate")
    axes[0].set_ylabel("True Positive Rate (Recall)")
    axes[0].legend(loc="lower right", fontsize=8)

    axes[1].set_title("Precision-Recall Curves (Test Partition)")
    axes[1].set_xlabel("Recall (Tsunami Detection Sensitivity)")
    axes[1].set_ylabel("Precision")
    axes[1].legend(loc="lower left", fontsize=8)

    plt.tight_layout()
    p1 = plots_dir / "fig_roc_pr_curves.png"
    fig.savefig(p1, dpi=300, bbox_inches="tight")
    plt.close(fig)
    generated.append(p1)

    # 2. Confusion Matrices Comparison
    comp = summary["comparative_table"]
    pick_keys = ["B1: RF raw", "B2: RF + SMOTE", "B4: Threshold Rule", "Proposed (RF + TPI)"]
    chosen = [r for r in comp if r["model"] in pick_keys]
    fig, axes = plt.subplots(1, len(chosen), figsize=(3.6 * len(chosen), 3.7), dpi=300)
    if len(chosen) == 1:
        axes = [axes]
    for ax, row in zip(axes, chosen):
        cm = np.array([[row["tn"], row["fp"]], [row["fn"], row["tp"]]])
        im = ax.imshow(cm, cmap="Blues", aspect="auto")
        for r_i in range(2):
            for c_i in range(2):
                val = cm[r_i, c_i]
                thresh = cm.max() * 0.55
                color = "white" if val > thresh else "#0F172A"
                tag = ["TN", "FP", "FN", "TP"][r_i * 2 + c_i]
                ax.text(c_i, r_i, f"{tag}\n{val}", ha="center", va="center", color=color, fontweight="bold", fontsize=10)
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Pred 0", "Pred 1"], fontsize=8)
        ax.set_yticklabels(["True 0", "True 1"], fontsize=8)
        ax.set_title(f"{row['model']}\nRec={row['recall']:.2f} | Loss={row['expected_loss']}", fontsize=9.5)
        ax.grid(False)
    plt.tight_layout()
    p2 = plots_dir / "fig_confusion_matrices.png"
    fig.savefig(p2, dpi=300, bbox_inches="tight")
    plt.close(fig)
    generated.append(p2)

    # 3. Ablation A1: With vs Without TPI
    a1 = summary["ablation_a1_tpi"]
    models = [r["model"] for r in a1]
    x = np.arange(len(models))
    w = 0.34
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.7), dpi=300)
    axes[0].bar(x - w / 2, [r["recall_without_tpi"] for r in a1], w, label="Without TPI", color="#94A3B8")
    axes[0].bar(x + w / 2, [r["recall_with_tpi"] for r in a1], w, label="With TPI", color="#0D9488")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(models, fontsize=9)
    axes[0].set_ylim(0, 1.08)
    axes[0].set_ylabel("Tsunami Recall")
    axes[0].set_title("Ablation A1: Tsunami Recall (Without vs With TPI)")
    axes[0].legend()
    for i, r in enumerate(a1):
        axes[0].text(x[i] - w / 2, r["recall_without_tpi"] + 0.02, f"{r['recall_without_tpi']:.3f}", ha="center", fontsize=8)
        axes[0].text(x[i] + w / 2, r["recall_with_tpi"] + 0.02, f"{r['recall_with_tpi']:.3f}", ha="center", fontsize=8, fontweight="bold")

    axes[1].bar(x - w / 2, [r["expected_loss_without_tpi"] for r in a1], w, label="Without TPI", color="#DC2626", alpha=0.65)
    axes[1].bar(x + w / 2, [r["expected_loss_with_tpi"] for r in a1], w, label="With TPI", color="#1B365D")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(models, fontsize=9)
    max_loss = max(max(r["expected_loss_without_tpi"], r["expected_loss_with_tpi"]) for r in a1)
    axes[1].set_ylim(0, max_loss * 1.18)
    axes[1].set_ylabel("Expected Cost Loss (10*FN + FP)")
    axes[1].set_title("Ablation A1: Cost-Weighted Expected Loss")
    axes[1].legend()
    for i, r in enumerate(a1):
        axes[1].text(x[i] - w / 2, r["expected_loss_without_tpi"] + max_loss * 0.02, f"{r['expected_loss_without_tpi']:.0f}", ha="center", fontsize=8)
        axes[1].text(x[i] + w / 2, r["expected_loss_with_tpi"] + max_loss * 0.02, f"{r['expected_loss_with_tpi']:.0f}", ha="center", fontsize=8, fontweight="bold")

    plt.tight_layout()
    p3 = plots_dir / "fig_tpi_ablation.png"
    fig.savefig(p3, dpi=300, bbox_inches="tight")
    plt.close(fig)
    generated.append(p3)

    # 4. Ablation A4: Cost Ratio Frontier
    a4 = summary["ablation_a4_cost_ratio"]
    ratios = [r["cost_ratio_label"] for r in a4]
    recalls = [r["recall"] for r in a4]
    precs = [r["precision"] for r in a4]
    fa100 = [r["false_alarms_per_100"] for r in a4]
    losses = [r["expected_loss_at_10_to_1"] for r in a4]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), dpi=300)
    axes[0].plot(ratios, recalls, "o-", color="#1B365D", lw=2.2, label="Tsunami Recall")
    axes[0].plot(ratios, precs, "s--", color="#D97706", lw=2.0, label="Precision")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_xlabel("FN : FP Asymmetric Cost Ratio")
    axes[0].set_ylabel("Score")
    axes[0].set_title("Cost-Ratio Recall vs. Precision Trade-off")
    axes[0].legend()

    ax_r = axes[1].twinx()
    l1 = axes[1].plot(ratios, fa100, "o-", color="#DC2626", lw=2.0, label="False Alarms / 100 events")
    l2 = ax_r.plot(ratios, losses, "D--", color="#0D9488", lw=2.0, label="Eval Loss under 10:1")
    axes[1].set_xlabel("FN : FP Asymmetric Cost Ratio")
    axes[1].set_ylabel("False Alarms per 100 Events", color="#DC2626")
    axes[1].set_ylim(0, max(fa100) * 1.18)
    ax_r.set_ylabel("Expected Loss (10:1)", color="#0D9488")
    ax_r.set_ylim(min(losses) * 0.88, max(losses) * 1.08)
    axes[1].set_title("False Alarm Budget & Expected Loss Across Cost Ratios")
    lines = l1 + l2
    axes[1].legend(lines, [ln.get_label() for ln in lines], loc="upper center", fontsize=8, framealpha=0.95)
    ax_r.grid(False)

    plt.tight_layout()
    p4 = plots_dir / "fig_cost_frontier.png"
    fig.savefig(p4, dpi=300, bbox_inches="tight")
    plt.close(fig)
    generated.append(p4)

    # 5. Global TreeSHAP Feature Importance
    shap_global = summary["global_shap_importance"][:10]
    feats = [r["feature"] for r in reversed(shap_global)]
    vals = [r["mean_abs_shap"] for r in reversed(shap_global)]
    colors = ["#0D9488" if f == "tpi" else "#1B365D" for f in feats]

    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=300)
    bars = ax.barh(feats, vals, color=colors, edgecolor="#0F172A", linewidth=0.6)
    ax.set_xlabel("Mean |SHAP Value| (Impact on Tsunamigenic Probability)")
    ax.set_title("Global TreeSHAP Attribution Ranking — Proposed Random Forest + TPI")
    for b, v in zip(bars, vals):
        ax.text(v + max(vals) * 0.015, b.get_y() + b.get_height() / 2, f"{v:.4f}", va="center", fontsize=8.5)
    ax.set_xlim(0, max(vals) * 1.18)
    plt.tight_layout()
    p5 = plots_dir / "fig_shap_summary.png"
    fig.savefig(p5, dpi=300, bbox_inches="tight")
    plt.close(fig)
    generated.append(p5)

    # 6. Historical Case Studies (TPI vs Calibrated Probability)
    cases = json.loads((artifacts_dir / "case_studies.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(11.2, 5.5), dpi=300)
    custom_offsets = {
        "1994_bolivia": (-2, 32, "left"),
        "2010_haiti": (-10, 4, "right"),
        "2015_hindu_kush": (12, 10, "left"),
        "2021_kermadec": (-10, -14, "right"),
        "2012_indian_ocean": (-10, 12, "right"),
        "2015_illapel": (10, 14, "left"),
        "2010_maule": (-10, -24, "right"),
        "2011_tohoku": (-10, -20, "right"),
        "2004_sumatra": (-10, 12, "right"),
    }
    for c in cases:
        tpi_log = np.log10(max(c["tpi"], 1e-4))
        prob = c["calibrated_probability"]
        is_pos = c["historical_tsunami"] == 1
        marker = "^" if is_pos else "o"
        clr = "#DC2626" if is_pos else "#2563EB"
        ax.scatter(tpi_log, prob, s=110, c=clr, marker=marker, edgecolors="black", linewidths=0.8, zorder=4)
        dx, dy, ha = custom_offsets.get(c["landmark_key"], (8, 6, "left"))
        short_lbl = c["landmark_name"].replace(" (Wharton Basin)", "")
        ax.annotate(
            f"{short_lbl}\n(M{c['magnitude']:.1f}, h={c['depth_km']:.0f}km)",
            (tpi_log, prob),
            textcoords="offset points",
            xytext=(dx, dy),
            ha=ha,
            fontsize=7.6,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.72),
            arrowprops=dict(arrowstyle="-", color="#64748B", lw=0.6, shrinkA=0, shrinkB=4),
        )
    ax.axhline(summary["operating_threshold"], color="#D97706", ls="--", lw=1.5, label=f"10:1 Cost Threshold tau* = {summary['operating_threshold']:.3f}")
    ax.axhspan(0.35, 0.65, color="#FEF3C7", alpha=0.45, label="Uncertainty Gate Band [0.35, 0.65]")
    ax.scatter([], [], c="#DC2626", marker="^", s=90, label="Historical Tsunami = Yes")
    ax.scatter([], [], c="#2563EB", marker="o", s=90, label="Historical Tsunami = No")
    ax.set_xlabel("log10(Tsunami Potential Index)")
    ax.set_ylabel("Calibrated P(Tsunami)")
    ax.set_xlim(0.25, 6.50)
    ax.set_ylim(-0.08, 1.08)
    ax.set_title("Withheld Historical Case Studies: TPI Separation vs. Calibrated Probability")
    ax.legend(loc="lower right", fontsize=8, framealpha=0.95)
    plt.tight_layout()
    p6 = plots_dir / "fig_landmark_case_studies.png"
    fig.savefig(p6, dpi=300, bbox_inches="tight")
    plt.close(fig)
    generated.append(p6)

    print(f"Generated {len(generated)} 300-DPI evaluation plots in {plots_dir}")
    return generated


if __name__ == "__main__":
    generate_all_plots()
