"""Generate clean 300-DPI engineering diagrams (Architecture, DFD, Use Case, Class, Sequence, Activity)."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

from docs.generators.snist_common import DIAGRAMS_DIR

NAVY = "#1B365D"; L_NAVY = "#DBEAFE"; B_NAVY = "#2C5282"
TEAL = "#0D9488"; L_TEAL = "#CCFBF1"; B_TEAL = "#14B8A6"
GREEN = "#16A34A"; L_GREEN = "#DCFCE7"; B_GREEN = "#22C55E"
AMBER = "#D97706"; L_AMBER = "#FEF3C7"; B_AMBER = "#F59E0B"
RED = "#DC2626"; L_RED = "#FEE2E2"; B_RED = "#EF4444"
PURPLE = "#7C3AED"; L_PURPLE = "#EDE9FE"; B_PURPLE = "#8B5CF6"
SLATE = "#334155"; L_SLATE = "#F1F5F9"; B_SLATE = "#94A3B8"
WHITE = "#FFFFFF"; BG = "#FAFBFC"


def _box(ax, cx, cy, w, h, title, sub="", bg=WHITE, ec="#000", tc="#000", ts=11, ss=8.5, tw="bold", rounding=0.12):
    x = cx - w / 2
    y = cy - h / 2
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.08,rounding_size={rounding}", facecolor=bg, edgecolor=ec, linewidth=1.6, zorder=2)
    ax.add_patch(p)
    if sub:
        ax.text(cx, cy + h * 0.15, title, ha="center", va="center", fontsize=ts, fontweight=tw, color=tc, zorder=3)
        ax.text(cx, cy - h * 0.18, sub, ha="center", va="center", fontsize=ss, color=SLATE, zorder=3, linespacing=1.25)
    else:
        ax.text(cx, cy, title, ha="center", va="center", fontsize=ts, fontweight=tw, color=tc, zorder=3)


def _arrow(ax, x1, y1, x2, y2, label="", color="#475569", lw=1.4, dashed=False, label_bg=BG, lsize=8):
    ls = "--" if dashed else "-"
    a = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, color=color, linewidth=lw, linestyle=ls, zorder=4)
    ax.add_patch(a)
    if label:
        mx = (x1 + x2) / 2
        my = (y1 + y2) / 2
        dx = x2 - x1
        dy = y2 - y1
        length = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)
        nx = -dy / length * 0.22
        ny = dx / length * 0.22
        ax.text(
            mx + nx, my + ny, label, ha="center", va="center", fontsize=lsize, color=color, fontweight="semibold",
            bbox=dict(boxstyle="round,pad=0.12", fc=label_bg, ec="none", alpha=0.92), zorder=5
        )


def _new_fig(w=14, h=8):
    fig, ax = plt.subplots(figsize=(w, h), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def draw_fig1(out_dir: Path) -> Path:
    fig, ax = _new_fig(16, 7.8)
    cols = [1.6, 4.8, 8.0, 11.2, 14.4]
    col_w, col_h, cy_col = 2.6, 6.8, 3.8
    col_labels = [
        ("LAYER 1", "Data Acquisition\n& Fusion", L_NAVY, B_NAVY, NAVY),
        ("LAYER 2", "Feature Engineering\n(Physics TPI)", L_GREEN, B_GREEN, GREEN),
        ("LAYER 3", "ML Training\n& Calibration", L_TEAL, B_TEAL, TEAL),
        ("LAYER 4", "Cost-Sensitive\nDecision & XAI", L_AMBER, B_AMBER, AMBER),
        ("LAYER 5", "Analyst Decision\nSupport Console", L_PURPLE, B_PURPLE, PURPLE),
    ]
    for i, (lbl, sub, bg, ec, tc) in enumerate(col_labels):
        cx = cols[i]
        p = FancyBboxPatch((cx - col_w / 2, cy_col - col_h / 2), col_w, col_h, boxstyle="round,pad=0.1,rounding_size=0.15", facecolor=bg, edgecolor=ec, linewidth=2.0, alpha=0.35, zorder=1)
        ax.add_patch(p)
        ax.text(cx, cy_col + col_h / 2 - 0.35, lbl, ha="center", va="center", fontsize=11, fontweight="bold", color=tc, zorder=2)
        ax.text(cx, cy_col + col_h / 2 - 0.75, sub, ha="center", va="center", fontsize=8, color=SLATE, zorder=2, linespacing=1.2)

    _box(ax, cols[0], 5.3, 2.2, 1.0, "NOAA / NCEI", "Tsunami DB\n(Validity Flags)", L_NAVY, B_NAVY, NAVY)
    _box(ax, cols[0], 3.8, 2.2, 1.0, "USGS ComCat", "Earthquake DB\n(Mw >= 6.5)", L_NAVY, B_NAVY, NAVY)
    _box(ax, cols[0], 2.1, 2.2, 1.2, "Catalog Merger", "Match & Dedup\nLabel (0/1)", WHITE, B_NAVY, NAVY)
    _arrow(ax, cols[0], 4.8, cols[0], 4.3)
    _arrow(ax, cols[0], 3.3, cols[0], 2.7)

    _box(ax, cols[1], 5.3, 2.2, 1.0, "TPI Engine", "10^[1.5(Mw-5)]\ne^(-h/70) * Wmech", L_GREEN, B_GREEN, GREEN)
    _box(ax, cols[1], 3.8, 2.2, 1.0, "Tectonic Context", "PB2002 Subduction\nDistance (km)", L_GREEN, B_GREEN, GREEN)
    _box(ax, cols[1], 2.1, 2.2, 1.2, "Preprocessing", "Scaler + One-Hot\nFold-Safe SMOTE", WHITE, B_GREEN, GREEN)
    _arrow(ax, cols[0] + col_w / 2, 2.1, cols[1] - col_w / 2, 2.1, "Merged\nRecords", B_NAVY, lsize=7)
    _arrow(ax, cols[1], 4.8, cols[1], 4.3)
    _arrow(ax, cols[1], 3.3, cols[1], 2.7)

    _box(ax, cols[2], 5.5, 2.2, 0.8, "Random Forest", "Bagged Trees", L_TEAL, B_TEAL, TEAL, ts=10, ss=8)
    _box(ax, cols[2], 4.4, 2.2, 0.8, "SVM (RBF)", "Margin Classifier", L_TEAL, B_TEAL, TEAL, ts=10, ss=8)
    _box(ax, cols[2], 3.3, 2.2, 0.8, "Logistic Reg.", "Linear Baseline", L_TEAL, B_TEAL, TEAL, ts=10, ss=8)
    _box(ax, cols[2], 2.0, 2.2, 1.0, "Calibration", "Platt / Isotonic\nP(Tsunami | X)", WHITE, B_TEAL, TEAL)
    _arrow(ax, cols[1] + col_w / 2, 2.1, cols[2] - col_w / 2, 2.1, "Feature\nVector", B_GREEN, lsize=7)

    _box(ax, cols[3], 5.0, 2.2, 1.4, "Cost-Sensitive\nThreshold", "C(FN)=10, C(FP)=1\nOptimal tau*", L_AMBER, B_AMBER, AMBER)
    _box(ax, cols[3], 2.7, 2.2, 1.8, "SHAP Explainer", "TreeSHAP\nFeature Attribution\nAudit Trail", L_AMBER, B_AMBER, AMBER)
    _arrow(ax, cols[2] + col_w / 2, 2.0, cols[3] - col_w / 2, 5.0, "Calibrated\nProbabilities", B_TEAL, lsize=7)

    _box(ax, cols[4], 5.5, 2.2, 1.0, "HIGH ALERT", "P >= 0.65\nAuto-Broadcast", L_RED, B_RED, RED, ts=10)
    _box(ax, cols[4], 4.0, 2.2, 1.0, "REVIEW QUEUE", "Uncertain Events\nHuman Triage", L_AMBER, B_AMBER, AMBER, ts=10)
    _box(ax, cols[4], 2.5, 2.2, 1.0, "STAND DOWN", "P < tau*\nLog & Archive", L_GREEN, B_GREEN, GREEN, ts=10)
    _arrow(ax, cols[3] + col_w / 2, 5.0, cols[4] - col_w / 2, 5.5, "Alert", B_RED, lsize=7)
    _arrow(ax, cols[3] + col_w / 2, 3.9, cols[4] - col_w / 2, 4.0, "Triage", B_AMBER, lsize=7)
    _arrow(ax, cols[3] + col_w / 2, 2.7, cols[4] - col_w / 2, 2.5, "Safe", B_GREEN, lsize=7)

    p = out_dir / "fig1_architecture.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return p


def draw_fig2(out_dir: Path) -> Path:
    fig, ax = _new_fig(16.0, 8.2)
    _box(ax, 1.4, 5.9, 2.2, 1.15, "ENTITY  E1", "USGS ComCat &\nNOAA/NCEI", L_NAVY, B_NAVY, NAVY, ts=10)
    _box(ax, 14.5, 3.1, 2.2, 1.2, "ENTITY  E2", "Warning Center\nDuty Analyst", L_PURPLE, B_PURPLE, PURPLE, ts=10)
    _box(ax, 4.8, 5.9, 2.4, 1.15, "P 1.0", "Catalog Ingestion\n& Merge", WHITE, B_TEAL, TEAL)
    _box(ax, 8.3, 5.9, 2.4, 1.15, "P 2.0", "TPI & PB2002\nEngineering", WHITE, B_GREEN, GREEN)
    _box(ax, 4.8, 3.1, 2.3, 1.15, "P 3.0", "Model Training\n& Calibration", WHITE, B_NAVY, NAVY)
    _box(ax, 8.0, 3.1, 2.4, 1.15, "P 4.0", "Cost-Sensitive\nInference (10:1)", WHITE, B_AMBER, AMBER)
    _box(ax, 11.0, 3.1, 2.1, 1.15, "P 5.0", "TreeSHAP &\nAlert Triage", WHITE, B_PURPLE, PURPLE)
    _box(ax, 1.8, 1.0, 2.6, 0.9, "STORE  D1", "Merged Catalog\n(1900–2024)", L_SLATE, B_SLATE, SLATE, ts=9, ss=7.5)
    _box(ax, 8.0, 1.0, 2.6, 0.9, "STORE  D2", "Trained Pipelines\n& Thresholds", L_SLATE, B_SLATE, SLATE, ts=9, ss=7.5)

    _arrow(ax, 2.58, 5.9, 3.52, 5.9, "Raw Catalogs")
    _arrow(ax, 6.08, 5.9, 7.02, 5.9, "Matched Events")
    _arrow(ax, 8.3, 5.25, 8.0, 3.75, "Feature Vector", lsize=7.5)
    _arrow(ax, 3.9, 5.3, 1.8, 1.52, "Historical\nRecords", lsize=7.5)
    _arrow(ax, 2.8, 1.52, 4.4, 2.45, "Training Set", lsize=7.5)
    _arrow(ax, 6.02, 3.1, 6.72, 3.1, "Calibrated\nModels", lsize=7.2)
    _arrow(ax, 5.2, 2.45, 6.9, 1.52, "Saved\nPipelines", B_NAVY, lsize=7.2)
    _arrow(ax, 8.0, 1.52, 8.0, 2.45, "Model\nWeights", lsize=7.5)
    _arrow(ax, 9.28, 3.1, 9.88, 3.1, "Scores", lsize=7.2)
    _arrow(ax, 12.12, 3.42, 13.32, 3.42, "Alerts +\nDrivers", lsize=7.2)
    _arrow(ax, 13.32, 2.78, 12.12, 2.78, "Analyst\nReview", B_PURPLE, dashed=True, lsize=7.2)

    p = out_dir / "fig2_dfd.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return p


def draw_fig3(out_dir: Path) -> Path:
    fig, ax = _new_fig(14, 8)
    ax.add_patch(FancyBboxPatch((2.8, 0.5), 8.4, 7.0, boxstyle="round,pad=0.15,rounding_size=0.2", facecolor="#F8FAFC", edgecolor=B_NAVY, linewidth=2.2, zorder=1))
    ax.text(7, 7.2, "Tsunami Early Classification System Boundary", fontsize=11, fontweight="bold", ha="center", color=NAVY, zorder=2)

    def actor(x, y, name, color=NAVY):
        ax.add_patch(Circle((x, y + 0.35), 0.16, fc=L_NAVY, ec=color, lw=1.8, zorder=3))
        ax.plot([x, x], [y + 0.19, y - 0.18], color=color, lw=2, zorder=3)
        ax.plot([x - 0.22, x + 0.22], [y + 0.06, y + 0.06], color=color, lw=2, zorder=3)
        ax.plot([x, x - 0.17], [y - 0.18, y - 0.48], color=color, lw=2, zorder=3)
        ax.plot([x, x + 0.17], [y - 0.18, y - 0.48], color=color, lw=2, zorder=3)
        ax.text(x, y - 0.72, name, ha="center", va="top", fontsize=8.5, fontweight="bold", color=color, zorder=3, linespacing=1.2)

    def uc(cx, cy, text, bg=L_NAVY, ec=B_NAVY):
        ax.add_patch(mpatches.Ellipse((cx, cy), 2.8, 0.85, fc=bg, ec=ec, lw=1.5, zorder=3))
        ax.text(cx, cy, text, ha="center", va="center", fontsize=8.5, fontweight="bold", color=NAVY, zorder=4, linespacing=1.15)

    actor(1.2, 4.6, "Warning Center\nDuty Analyst", NAVY)
    actor(1.2, 1.8, "Seismic Catalog\nFeeds (NOAA/USGS)", TEAL)
    actor(12.8, 3.8, "System Admin /\nML Engineer", PURPLE)

    uc(5.0, 6.2, "Ingest Earthquake\nTrigger Event", L_NAVY, B_NAVY)
    uc(9.0, 6.2, "Compute Physics\nTPI Feature", L_GREEN, B_GREEN)
    uc(5.0, 4.9, "Execute Cost-Sensitive\nClassification", L_AMBER, B_AMBER)
    uc(9.0, 4.9, "Inspect TreeSHAP\nAttributions", L_PURPLE, B_PURPLE)
    uc(5.0, 3.5, "Review Uncertain\nEvents (HITL Queue)", L_NAVY, B_NAVY)
    uc(9.0, 3.5, "Dispatch Tsunami\nAlert Tier", L_RED, B_RED)
    uc(5.0, 2.1, "Train & Calibrate\nModels (RF/SVM/LR)", L_TEAL, B_TEAL)
    uc(9.0, 2.1, "Run Ablations A1-A6\n& Stat Tests", L_TEAL, B_TEAL)
    uc(7.0, 1.0, "Configure Cost Matrix\n& Review Thresholds", L_AMBER, B_AMBER)

    for yy in [4.9, 3.5]:
        ax.plot([1.6, 3.6], [4.6, yy], color=NAVY, lw=1.2, zorder=2)
    ax.plot([1.6, 7.6], [4.6, 3.5], color=NAVY, lw=1.2, zorder=2)
    ax.plot([1.6, 7.6], [4.6, 4.9], color=NAVY, lw=1.2, zorder=2)
    ax.plot([1.6, 3.6], [1.8, 6.2], color=TEAL, lw=1.2, zorder=2)
    ax.plot([12.4, 6.4], [3.8, 2.1], color=PURPLE, lw=1.2, zorder=2)
    ax.plot([12.4, 10.4], [3.8, 2.1], color=PURPLE, lw=1.2, zorder=2)
    ax.plot([12.4, 8.4], [3.8, 1.0], color=PURPLE, lw=1.2, zorder=2)

    _arrow(ax, 6.4, 6.2, 7.6, 6.2, "<<include>>", B_GREEN, dashed=True, lsize=7.5)
    _arrow(ax, 6.4, 4.9, 7.6, 4.9, "<<include>>", B_PURPLE, dashed=True, lsize=7.5)
    _arrow(ax, 5.0, 4.5, 5.0, 3.92, "<<extend>>", B_AMBER, dashed=True, lsize=7.5)

    p = out_dir / "fig3_usecase.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return p


def draw_fig4(out_dir: Path) -> Path:
    fig, ax = _new_fig(16, 8.8)

    def uml_class(x, y, w, h, name, attrs, methods, hbg=L_NAVY, hc=NAVY):
        hh = 0.55
        ah = (h - hh) * 0.5
        mh = h - hh - ah
        ax.add_patch(Rectangle((x, y), w, h, fc=WHITE, ec=B_NAVY, lw=1.5, zorder=2))
        ax.add_patch(Rectangle((x, y + h - hh), w, hh, fc=hbg, ec=B_NAVY, lw=1.2, zorder=3))
        ax.text(x + w / 2, y + h - hh / 2, name, ha="center", va="center", fontsize=10, fontweight="bold", color=hc, zorder=4)
        ax.plot([x, x + w], [y + h - hh, y + h - hh], color=B_NAVY, lw=1.2, zorder=3)
        ax.plot([x, x + w], [y + mh, y + mh], color=B_NAVY, lw=1.0, zorder=3)
        ax.text(x + 0.12, y + h - hh - 0.12, "\n".join(attrs), ha="left", va="top", fontsize=7, color="#1E293B", fontfamily="monospace", zorder=4, linespacing=1.35)
        ax.text(x + 0.12, y + mh - 0.1, "\n".join(methods), ha="left", va="top", fontsize=7, color="#1E293B", fontfamily="monospace", zorder=4, linespacing=1.35)

    uml_class(0.3, 4.6, 3.5, 3.5, "SeismicEvent", ["- eventId: str", "- originTimeUtc: str", "- lat, lon: float", "- depthKm: float", "- magnitude: float", "- mechanism: str"], ["+ getCoordinates()", "+ distToSubduction()", "+ toFeatureRow()"], L_NAVY, NAVY)
    uml_class(4.3, 4.6, 3.5, 3.5, "TsunamiPotentialCalc", ["- lambdaDecay: float=70", "- mechWeights: Dict", "- baseMag: float=5.0"], ["+ computeTpiScalar()", "+ mechanismFromRake()", "+ computeTpiSeries()"], L_GREEN, GREEN)
    uml_class(8.3, 4.6, 3.5, 3.5, "CatalogFusionEngine", ["- timeTolMin: float=120", "- spatialTolKm: float=200", "- minMag: float=6.5"], ["+ fetchNoaaTsunamis()", "+ fetchUsgsComCat()", "+ matchAndMerge()"], L_TEAL, TEAL)
    uml_class(12.3, 4.6, 3.5, 3.5, "ModelTrainer", ["- families: RF/SVM/LR", "- useSmoteInCv: bool", "- calMethod: str"], ["+ fitAndCalibrate()", "+ runAblationsA1ToA6()", "+ runWilcoxonTests()"], L_PURPLE, PURPLE)
    uml_class(1.0, 0.4, 4.0, 3.5, "CostSensitiveScorer", ["- costRatioFnFp: float=10", "- optimalThreshold: float", "- gateBand: (0.35,0.65)"], ["+ optimizeThreshold()", "+ computeExpectedLoss()", "+ determineTier()"], L_AMBER, AMBER)
    uml_class(5.8, 0.4, 4.0, 3.5, "SHAPExplainerEngine", ["- explainer: TreeSHAP", "- featureCols: List[str]"], ["+ computeAttributions()", "+ globalImportance()", "+ validateBiasFree()"], L_PURPLE, PURPLE)
    uml_class(10.6, 0.4, 4.8, 3.5, "AnalystConsoleAPI", ["- predictor: TsunamiPredictor", "- reviewQueuePath: Path"], ["+ predictEvent(req)", "+ listReviewQueue()", "+ resolveQueueItem(id)"], L_RED, RED)

    _arrow(ax, 3.8, 6.35, 4.3, 6.35, "computes", B_NAVY, lsize=7)
    _arrow(ax, 7.8, 6.35, 8.3, 6.35, "feeds", B_GREEN, lsize=7)
    _arrow(ax, 11.8, 6.35, 12.3, 6.35, "trains on", B_TEAL, lsize=7)
    _arrow(ax, 3.0, 4.6, 3.0, 3.9, "evaluates", B_AMBER, lsize=7)
    _arrow(ax, 5.0, 2.15, 5.8, 2.15, "explains", B_PURPLE, lsize=7)
    _arrow(ax, 9.8, 2.15, 10.6, 2.15, "serves", B_RED, lsize=7)

    p = out_dir / "fig4_class.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return p


def draw_fig5(out_dir: Path) -> Path:
    fig, ax = _new_fig(15, 9.2)
    lifelines = [
        ("Duty\nAnalyst", 1.5, L_NAVY, B_NAVY, NAVY),
        ("FastAPI\nConsole", 4.0, L_TEAL, B_TEAL, TEAL),
        ("TPI &\nContext", 6.5, L_GREEN, B_GREEN, GREEN),
        ("Calibrated\nRF/SVM/LR", 9.0, L_PURPLE, B_PURPLE, PURPLE),
        ("Cost Gate\n(10:1)", 11.5, L_AMBER, B_AMBER, AMBER),
        ("TreeSHAP &\nQueue", 13.8, L_RED, B_RED, RED),
    ]
    top, bot = 8.4, 0.95
    for name, x, bg, ec, tc in lifelines:
        _box(ax, x, top, 1.6, 0.65, name, bg=bg, ec=ec, tc=tc, ts=9)
        ax.plot([x, x], [top - 0.33, bot], color=B_SLATE, ls="--", lw=1.0, zorder=1)
        _box(ax, x, bot - 0.42, 1.6, 0.52, name, bg=bg, ec=ec, tc=tc, ts=7.8)

    def msg(y, x1, x2, text, dashed=False, color="#334155"):
        a = FancyArrowPatch((x1, y), (x2, y), arrowstyle="-|>", mutation_scale=11, color=color, lw=1.3, linestyle="--" if dashed else "-", zorder=3)
        ax.add_patch(a)
        ax.text((x1 + x2) / 2, y + 0.18, text, ha="center", va="center", fontsize=7.5, color=color, fontweight="semibold", bbox=dict(boxstyle="round,pad=0.08", fc=BG, ec="none", alpha=0.92), zorder=4)

    msg(7.65, 1.5, 4.0, "1. POST /api/predict (Mw, depth, lat, lon, mech)")
    msg(7.05, 4.0, 6.5, "2. Compute TPI & subduction distance")
    msg(6.55, 6.5, 6.5, "3. 10^[1.5(Mw-5)]*exp(-h/70)*Wmech", color=GREEN)
    msg(6.05, 6.5, 4.0, "4. Return 10-element feature vector", dashed=True)
    msg(5.45, 4.0, 9.0, "5. Score calibrated RF, SVM, LR")
    msg(4.85, 9.0, 11.5, "6. Pass P(Tsunami)")
    msg(4.25, 11.5, 11.5, "7. Check tau* & [0.35, 0.65] band", color=AMBER)
    msg(3.65, 11.5, 13.8, "8. Request TreeSHAP + enqueue if marginal")
    msg(3.05, 13.8, 11.5, "9. Return ranked SHAP drivers", dashed=True)
    msg(2.45, 11.5, 4.0, "10. Return action tier + probability bundle")
    msg(1.85, 4.0, 1.5, "11. Render gauge & SHAP chart")
    msg(1.25, 1.5, 4.0, "12. Analyst resolves queued item", dashed=True, color=NAVY)

    p = out_dir / "fig5_sequence.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return p


def draw_fig6(out_dir: Path) -> Path:
    fig, ax = _new_fig(14, 11.4)
    ax.add_patch(Circle((7, 10.8), 0.2, fc="#000", ec="#000", zorder=3))
    _box(ax, 7, 9.9, 4.5, 0.75, "Detect Earthquake Event", "Mw >= 6.5 / Ad-hoc Trigger", L_NAVY, B_NAVY, NAVY, ts=11)
    _arrow(ax, 7, 10.6, 7, 10.35)
    _box(ax, 7, 8.7, 4.5, 0.75, "Compute Physics TPI & Distance", "10^[1.5(Mw-5)] * e^(-h/70) * Wmech", L_GREEN, B_GREEN, GREEN, ts=11)
    _arrow(ax, 7, 9.45, 7, 9.15)
    _box(ax, 7, 7.5, 4.5, 0.75, "Calibrated ML + TreeSHAP", "P(Tsunami | X) + Attributions", L_TEAL, B_TEAL, TEAL, ts=11)
    _arrow(ax, 7, 8.25, 7, 7.95)

    cy, dw, dh = 5.9, 3.3, 1.45
    ax.add_patch(Polygon([(7, cy + dh / 2), (7 + dw / 2, cy), (7, cy - dh / 2), (7 - dw / 2, cy)], fc=L_AMBER, ec=B_AMBER, lw=2, zorder=3))
    ax.text(7, cy, "Uncertainty Gate &\nCost Threshold?", ha="center", va="center", fontsize=9.2, fontweight="bold", color=AMBER, zorder=4)
    _arrow(ax, 7, 7.05, 7, 6.62)

    _box(ax, 2.3, 4.2, 3.2, 0.9, "STAND DOWN", "P < tau*\nLog & Archive", L_GREEN, B_GREEN, GREEN, ts=10)
    _arrow(ax, 5.35, 5.9, 3.9, 4.72, "[P < tau*]", B_GREEN, lsize=8)
    _box(ax, 11.7, 4.2, 3.2, 0.9, "HIGH ALERT", "P >= 0.65\nAuto-Broadcast", L_RED, B_RED, RED, ts=10)
    _arrow(ax, 8.65, 5.9, 10.1, 4.72, "[P >= 0.65]", B_RED, lsize=8)
    _box(ax, 7, 4.0, 4.1, 0.85, "REVIEW QUEUE / ESCALATE", "Band [0.35,0.65) or tau* <= P < 0.35", L_AMBER, B_AMBER, AMBER, ts=9.5)
    _arrow(ax, 7, 5.18, 7, 4.50, "[Uncertain]", B_AMBER, lsize=7.5)

    d2cy, d2w, d2h = 2.45, 2.0, 0.95
    ax.add_patch(Polygon([(7, d2cy + d2h / 2), (7 + d2w / 2, d2cy), (7, d2cy - d2h / 2), (7 - d2w / 2, d2cy)], fc=L_PURPLE, ec=B_PURPLE, lw=1.8, zorder=3))
    ax.text(7, d2cy, "Analyst\nVerdict?", ha="center", va="center", fontsize=9, fontweight="bold", color=PURPLE, zorder=4)
    _arrow(ax, 7, 3.50, 7, 2.93)
    _arrow(ax, 8.0, 2.45, 11.2, 3.68, "[Confirmed]", B_RED, lsize=7.5)
    _arrow(ax, 6.0, 2.45, 2.8, 3.68, "[Cleared]", B_GREEN, lsize=7.5)

    _box(ax, 7, 1.15, 5.2, 0.72, "Record Audit Trail & Archive", "Persist predictions, SHAP drivers & analyst resolution", L_SLATE, B_SLATE, SLATE, ts=10)
    _arrow(ax, 11.9, 3.68, 9.6, 1.52, color=B_SLATE, lsize=7)
    _arrow(ax, 2.1, 3.68, 4.4, 1.52, color=B_SLATE, lsize=7)
    ax.add_patch(Circle((7, 0.32), 0.22, fc=WHITE, ec="#000", lw=2, zorder=3))
    ax.add_patch(Circle((7, 0.32), 0.13, fc="#000", ec="#000", zorder=4))
    _arrow(ax, 7, 0.72, 7, 0.54)

    p = out_dir / "fig6_activity.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return p


def generate_all() -> list[Path]:
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    paths = [draw_fig1(DIAGRAMS_DIR), draw_fig2(DIAGRAMS_DIR), draw_fig3(DIAGRAMS_DIR), draw_fig4(DIAGRAMS_DIR), draw_fig5(DIAGRAMS_DIR), draw_fig6(DIAGRAMS_DIR)]
    print(f"Generated {len(paths)} clean 300-DPI diagrams -> {DIAGRAMS_DIR}")
    return paths


if __name__ == "__main__":
    generate_all()
