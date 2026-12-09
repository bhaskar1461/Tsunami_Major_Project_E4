"""
Generate the 4-page Publication-Ready 2-Column IEEE Conference Manuscript (`.pdf` and `.docx`)
populating ALL datasets, experimental metrics, baselines (B1-B4), ablations (A1-A6),
McNemar/Wilcoxon tests, all 9 historical landmark case studies, production deployment
architecture (FastAPI + Container Runtime + Natural Earth / PB2002 console), and 300-DPI figures.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Table,
    TableStyle,
)

from docs.generators.snist_common import DIAGRAMS_DIR, DOCS_DIR, META, PLOTS_DIR, load_artifacts

PAGE_W, PAGE_H = A4


def _fmt_p(p: float | None) -> str:
    if p is None:
        return "N/A"
    if p <= 0 or p < 1e-6:
        return "&lt; 10<super>-6</super>"
    if p < 1e-3:
        return f"= {p:.2e}"
    return f"= {p:.5f}"


def _fmt_p_plain(p: float | None) -> str:
    if p is None:
        return "N/A"
    if p <= 0 or p < 1e-6:
        return "< 1e-6"
    if p < 1e-3:
        return f"= {p:.2e}"
    return f"= {p:.5f}"


def _footer_canvas(canvas_obj, doc):
    canvas_obj.saveState()
    canvas_obj.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas_obj.setLineWidth(0.4)
    canvas_obj.line(0.56 * inch, 34, PAGE_W - 0.56 * inch, 34)
    canvas_obj.setFont("Times-Roman", 8.5)
    canvas_obj.drawCentredString(
        PAGE_W / 2.0,
        22,
        f"IEEE Conference Manuscript Preprint — Dept. of CSE, {META['college']}  |  Page {doc.page}",
    )
    canvas_obj.restoreState()


def _compact_tbl_style(highlight_rows: list[int] | None = None) -> TableStyle:
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#475569")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.0),
    ]
    for r_idx in highlight_rows or []:
        cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#EFF6FF")))
    return TableStyle(cmds)


def build_ieee_paper_pdf(out_path: Path) -> Path:
    metrics, cases = load_artifacts()
    ds = metrics["dataset_summary"]
    comp = metrics["comparative_table"]
    a1 = metrics["ablation_a1_tpi"]
    a2 = metrics["ablation_a2_mech_weights"]
    a3 = metrics["ablation_a3_depth_scale"]
    a4 = metrics["ablation_a4_cost_ratio"]
    a5 = metrics["ablation_a5_calibration"]
    a6 = metrics["ablation_a6_uncertainty_gate"]
    stat = metrics["statistical_tests"]

    prop_rf = next(r for r in comp if r["model"] == "Proposed (RF + TPI)")
    prop_svm = next(r for r in comp if r["model"] == "Proposed (SVM + TPI)")
    prop_lr = next(r for r in comp if r["model"] == "Proposed (LR + TPI)")
    b1 = next(r for r in comp if r["model"] == "B1: RF raw")
    b3 = next(r for r in comp if r["model"] == "B3: Pipeline w/o TPI")
    b4 = next(r for r in comp if r["model"] == "B4: Threshold Rule")

    margin = 0.56 * inch
    gap = 0.22 * inch
    # Balanced top banner height frames Title + 3-author + Affiliation + Contact cleanly above Column 1
    top_banner_h = 1.30 * inch
    col_w = (PAGE_W - 2 * margin - gap) / 2.0
    full_w = PAGE_W - 2 * margin

    frame_top = Frame(
        margin,
        PAGE_H - margin - top_banner_h,
        full_w,
        top_banner_h,
        id="top",
        topPadding=0,
        bottomPadding=2,
        leftPadding=0,
        rightPadding=0,
    )
    col1_h = PAGE_H - 2 * margin - top_banner_h - 0.04 * inch
    frame_l_first = Frame(
        margin,
        margin,
        col_w,
        col1_h,
        id="l1",
        topPadding=2,
        bottomPadding=2,
        leftPadding=0,
        rightPadding=0,
    )
    frame_r_first = Frame(
        margin + col_w + gap,
        margin,
        col_w,
        col1_h,
        id="r1",
        topPadding=2,
        bottomPadding=2,
        leftPadding=0,
        rightPadding=0,
    )
    frame_l = Frame(
        margin,
        margin,
        col_w,
        PAGE_H - 2 * margin,
        id="l2",
        topPadding=2,
        bottomPadding=2,
        leftPadding=0,
        rightPadding=0,
    )
    frame_r = Frame(
        margin + col_w + gap,
        margin,
        col_w,
        PAGE_H - 2 * margin,
        id="r2",
        topPadding=2,
        bottomPadding=2,
        leftPadding=0,
        rightPadding=0,
    )

    doc = BaseDocTemplate(
        str(out_path),
        pagesize=A4,
        pageTemplates=[
            PageTemplate(id="FirstPage", frames=[frame_top, frame_l_first, frame_r_first], onPage=_footer_canvas),
            PageTemplate(id="TwoCol", frames=[frame_l, frame_r], onPage=_footer_canvas),
        ],
    )

    styles = getSampleStyleSheet()
    title_s = ParagraphStyle(
        "IT",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=15.0,
        leading=18.0,
        alignment=1,
        spaceAfter=5,
    )
    auth_s = ParagraphStyle(
        "IA",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=9.8,
        leading=12.5,
        alignment=1,
        spaceAfter=2,
    )
    aff_s = ParagraphStyle(
        "IAf",
        parent=styles["Normal"],
        fontName="Times-Italic",
        fontSize=8.6,
        leading=11.0,
        alignment=1,
        spaceAfter=2,
    )
    h1_s = ParagraphStyle(
        "IH1",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=10.2,
        leading=12.8,
        alignment=1,
        spaceBefore=8.0,
        spaceAfter=4.0,
        keepWithNext=True,
    )
    h2_s = ParagraphStyle(
        "IH2",
        parent=styles["Normal"],
        fontName="Times-BoldItalic",
        fontSize=9.5,
        leading=11.8,
        alignment=0,
        spaceBefore=5.5,
        spaceAfter=3.0,
        keepWithNext=True,
    )
    body_s = ParagraphStyle(
        "IB",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=9.7,
        leading=12.0,
        alignment=4,
        spaceAfter=4.9,
    )
    abs_s = ParagraphStyle(
        "IAbs",
        parent=body_s,
        fontName="Times-Bold",
        fontSize=9.2,
        leading=11.4,
        spaceAfter=4.8,
    )
    cap_s = ParagraphStyle(
        "IC",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=8.0,
        leading=10.0,
        alignment=1,
        spaceBefore=2.5,
        spaceAfter=5.8,
    )
    tbl_s = ParagraphStyle(
        "ITbl",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=7.0,
        leading=8.8,
        alignment=1,
        spaceAfter=0,
    )
    tbl_l_s = ParagraphStyle("ITblL", parent=tbl_s, alignment=0)
    ref_s = ParagraphStyle(
        "IRef",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=8.2,
        leading=10.4,
        alignment=4,
        spaceAfter=3.0,
    )

    story = []
    # Top banner strictly spans full width, then FrameBreak moves cleanly into Column 1
    s1, s2 = META["students"][0], META["students"][1]
    story.append(Paragraph(META["subtitle"], title_s))
    story.append(
        Paragraph(
            f"<b>{s1['name']}</b><super>1</super>, <b>{s2['name']}</b><super>2</super>, "
            f"and <b>{META['guide']['name']}</b><super>3</super>",
            auth_s,
        )
    )
    story.append(
        Paragraph(
            f"{META['dept']}, {META['college']} (Autonomous), {META['address']}<br/>"
            f"Student IDs: {s1['roll']}, {s2['roll']} &nbsp;&middot;&nbsp; "
            f"{META['guide']['title']} &nbsp;&middot;&nbsp; Contact: 23311a05y6@cse.sreenidhi.edu.in",
            aff_s,
        )
    )
    story.append(FrameBreak())
    story.append(NextPageTemplate("TwoCol"))

    # Column 1 Start: Complete Abstract + Index Terms + Section I
    loss_red_pct = ((b1["expected_loss"] - prop_rf["expected_loss"]) / b1["expected_loss"]) * 100.0
    story.append(
        Paragraph(
            f"<i>Abstract</i>&mdash;Rapid source-side screening of tsunamigenic earthquakes within minutes of rupture is "
            f"vital before coastal tide gauges or DART buoys register a wave. Extending Ziadi et al. (2026) [1], we present an "
            f"end-to-end physics-informed, cost-sensitive, and explainable classification framework over N={ds.get('total_merged_events')} "
            f"fused NOAA/NCEI and USGS ANSS ComCat earthquakes (1900&ndash;2024, Mw &ge; 6.5; {ds.get('tsunami_positive_count')} tsunamigenic). "
            f"We formalize the scalar Tsunami Potential Index (TPI = 10<super>1.5(Mw&minus;5)</super>&middot;exp(&minus;h/70)&middot;W<Sub>mech</Sub>), "
            f"exact Haversine distance to 1,129 PB2002 subduction segments, leak-free inside-fold SMOTE, cross-validated Isotonic probability "
            f"calibration, a 10:1 missed-tsunami-to-false-alarm Bayes cutoff (&tau;*={metrics['operating_threshold']:.3f}), and TreeSHAP human-in-the-loop review routing. "
            f"On held-out test seismicity (n={metrics['split_sizes']['test']}), Proposed RF+TPI lifts tsunami recall from {b1['recall']:.4f} (raw RF) "
            f"to {prop_rf['recall']:.4f} (ROC-AUC={prop_rf['roc_auc']:.4f}, PR-AUC={prop_rf['pr_auc']:.4f}) while cutting asymmetric 10:1 expected loss by {loss_red_pct:.1f}% "
            f"({b1['expected_loss']:.0f} to {prop_rf['expected_loss']:.0f}, McNemar p {_fmt_p(stat['mcnemar_proposed_vs_b1_raw']['p_value'])}). "
            f"A containerized FastAPI decision-support console with interactive Natural Earth coastlines and PB2002 trenches is deployed publicly in production.",
            abs_s,
        )
    )
    story.append(
        Paragraph(
            "<i>Index Terms</i>&mdash;Tsunami classification, Tsunami Potential Index (TPI), cost-sensitive thresholding, "
            "probability calibration, Random Forest, TreeSHAP, PB2002 subduction boundaries, FastAPI telemetry console.",
            body_s,
        )
    )

    story.append(Paragraph("I. INTRODUCTION", h1_s))
    story.append(
        Paragraph(
            "Submarine earthquakes above moment magnitude Mw 6.5 can launch destructive trans-oceanic tsunamis within minutes, yet "
            "numerical hydrodynamic solvers such as MOST [8] require 15&ndash;45 minutes of finite-fault slip inversion and tsunami propagation "
            "computation [9]. Consequently, real-time warning centers rely on rapid binary screening using only early hypocentral telemetry "
            "(magnitude, focal depth, coordinates, and preliminary focal mechanism) [1].",
            body_s,
        )
    )
    story.append(
        Paragraph(
            "Prior benchmark studies [1] evaluate Random Forest (RF), Support Vector Machines (SVM), and Logistic Regression (LR) "
            "on raw earthquake catalog attributes under symmetric probability cutoffs (0.50). Because confirmed tsunamigenic earthquakes represent only "
            f"{ds.get('tsunami_positive_pct')}% of global M&ge;6.5 seismicity, standard 0.50 cutoffs miss more than half of hazardous earthquakes "
            f"(baseline raw RF recall = {b1['recall']*100:.2f}%). Furthermore, uncalibrated ensemble probabilities over-predict risk after SMOTE oversampling "
            "and fail to communicate transparent physical reasoning to duty officers.",
            body_s,
        )
    )
    story.append(
        Paragraph(
            "This study addresses these gaps through four integrated contributions: (1) formalizing the Tsunami Potential Index (TPI) directly in supervised "
            "feature space alongside exact Haversine distance to 1,129 global subduction boundary segments; (2) enforcing fold-safe SMOTE, cross-validated Isotonic calibration, "
            "and Elkan's 10:1 cost-sensitive cutoff (&tau;*=0.100); (3) verifying performance via six systematic ablations (A1&ndash;A6), non-parametric significance tests, "
            "and 9 withheld historical landmark earthquakes; and (4) deploying an operational containerized FastAPI console featuring live USGS ComCat failover, "
            "what-if counterfactual sensitivity sweeps, Natural Earth/PB2002 mapping, and TreeSHAP per-event explanations.",
            body_s,
        )
    )

    story.append(Paragraph("II. DATASET FUSION &amp; PHYSICS-GUIDED FEATURES", h1_s))
    story.append(Paragraph("<i>A. Catalog Acquisition, Deduplication &amp; Ground-Truth Matching</i>", h2_s))
    story.append(
        Paragraph(
            f"Two authoritative geophysical archives spanning 1900&ndash;2024 are fused deterministically: NOAA/NCEI Global Historical Tsunami Database [10] "
            f"({ds.get('noaa_total_records')} historical records filtered to {ds.get('noaa_validated_eq_tsunamis')} validated earthquake-generated tsunamis with validity &ge; 3 "
            f"and cause codes 1 or 3) and USGS ANSS ComCat M&ge;6.5 seismicity [11] ({ds.get('usgs_raw_features')} candidate events). Dropping 45 malformed entries "
            f"and removing 5 duplicate events within 120 s and 25 km leaves N={ds.get('total_merged_events')} unique earthquakes. Positive ground-truth labels require "
            f"spatio-temporal correlation (&le;120 min origin difference, &le;200 km epicenter separation) with validated NOAA tsunami events, yielding "
            f"{ds.get('tsunami_positive_count')} ({ds.get('tsunami_positive_pct')}%) tsunamigenic and {ds.get('non_tsunami_count')} ({ds.get('non_tsunami_pct')}%) non-tsunamigenic records.",
            body_s,
        )
    )
    story.append(
        Paragraph(
            f"Moment-tensor rake angles retrieved from USGS detail products classify focal mechanisms across {ds.get('known_mechanism_count')} catalog events "
            f"({ds.get('known_mechanism_pct')}%) under Aki&ndash;Richards conventions: thrust/reverse (+30&deg; &le; rake &le; +150&deg;), "
            f"normal (&minus;150&deg; &le; rake &le; &minus;30&deg;), and strike-slip (otherwise). Events lacking archival focal tensors retain an explicit unknown mechanism indicator.",
            body_s,
        )
    )
    story.append(Paragraph("<i>B. PB2002 Subduction Distance &amp; Tsunami Potential Index (TPI)</i>", h2_s))
    story.append(
        Paragraph(
            "Using Peter Bird's PB2002 global plate boundary catalog [15], we extract all 1,129 convergent subduction (SUB) boundary steps and compute "
            "each earthquake's minimum great-circle Haversine distance (km) to the nearest subduction trench. Grounded in Okal's hydrodynamic excitation theory [5], "
            "we construct the scalar Tsunami Potential Index:",
            body_s,
        )
    )
    story.append(
        Paragraph(
            "<b>TPI = 10<super>1.5(Mw &minus; 5)</super> &middot; exp(&minus;max(0, h) / &lambda;) &middot; W<Sub>mech</Sub></b> &nbsp;&nbsp;&nbsp;(1)",
            ParagraphStyle("Eq", parent=body_s, alignment=1, spaceBefore=2, spaceAfter=3),
        )
    )
    story.append(
        Paragraph(
            "where Mw denotes moment magnitude, h denotes focal depth (km), &lambda;=70 km reflects elastic depth attenuation across submarine lithosphere, "
            "and W<Sub>mech</Sub> models vertical seafloor uplift efficiency (1.0 thrust, 0.6 normal, 0.2 strike-slip, 0.5 unknown). Across the full catalog, "
            f"median TPI is {ds.get('median_tpi_positive'):.2f} for tsunamigenic events versus {ds.get('median_tpi_negative'):.2f} for non-tsunamigenic controls.",
            body_s,
        )
    )
    story.append(Paragraph("<i>C. Supervised Feature Vector &amp; Cost-Gated Triage Policy</i>", h2_s))
    story.append(
        Paragraph(
            "Each seismic trigger maps deterministically onto a 10-dimensional feature vector: scalar TPI, moment magnitude Mw, focal depth (km), "
            "epicentral latitude and longitude, minimum Haversine trench distance (km), and four mutually exclusive one-hot mechanism flags "
            "(<i>mech_thrust</i>, <i>mech_normal</i>, <i>mech_strike_slip</i>, <i>mech_unknown</i>). Rather than exposing raw binary threshold decisions, calibrated "
            "Random Forest probabilities follow a four-branch operational triage policy: P &ge; 0.65 issues an immediate HIGH_ALERT advisory; "
            "0.35 &le; P &lt; 0.65 triggers ESCALATE_REVIEW when physical TPI &ge; 200 (or REVIEW_QUEUE otherwise); &tau;* &le; P &lt; 0.35 routes marginal "
            "triggers above the 10:1 Bayes cutoff (&tau;*=0.100) into REVIEW_QUEUE for duty-analyst TreeSHAP verification; and P &lt; 0.100 logs STAND_DOWN.",
            body_s,
        )
    )

    story.append(Paragraph("III. CALIBRATION, COST THRESHOLDING &amp; ARCHITECTURE", h1_s))
    story.append(
        Paragraph(
            f"To guarantee unbiased generalization testing, 9 historical landmark earthquakes (including 2004 Sumatra, 2011 Tohoku, and 1994 Bolivia) are withheld strictly "
            f"before preprocessing. The remaining 4,595 earthquakes follow a stratified 60/20/20 split into train ({metrics['split_sizes']['train']}, {metrics['split_sizes']['train_pos']}+), "
            f"validation ({metrics['split_sizes']['val']}, {metrics['split_sizes']['val_pos']}+), and test ({metrics['split_sizes']['test']}, {metrics['split_sizes']['test_pos']}+) sets. "
            "Within 5-fold Stratified GridSearchCV [12], SMOTE [6] executes inside an imbalanced-learn pipeline solely on training folds while validation folds stay 100% real.",
            body_s,
        )
    )
    story.append(
        Paragraph(
            "Cross-validated probability calibration compares Platt Sigmoid scaling [13] (validation log-loss 0.3030) against non-parametric Isotonic regression [14] "
            f"(validation log-loss 0.2958), reducing held-out test log-loss from {a5[0]['test_logloss']:.4f} (uncalibrated RF) to {a5[1]['test_logloss']:.4f}. "
            f"Under asymmetric warning loss L = 10&middot;FN + 1&middot;FP, Elkan's Bayes decision theorem [7] places the theoretical cutoff at &tau;<Sub>theo</Sub> = 1/(1+10) = 0.0909; "
            f"empirical validation locks &tau;* = {metrics['operating_threshold']:.3f}. Predictions falling inside the uncertain gate [0.35, 0.65) are routed to a human-in-the-loop "
            "analyst queue with per-event TreeSHAP attributions [4] extracted from the underlying Random Forest ensemble.",
            body_s,
        )
    )

    arch_img = DIAGRAMS_DIR / "fig1_architecture.png"
    if arch_img.exists():
        story.append(
            KeepTogether([
                Image(str(arch_img), width=col_w - 2, height=(col_w - 2) * 0.49),
                Paragraph("Fig. 1. Five-layer system pipeline: catalog fusion, TPI physics engine, leak-free SMOTE + Isotonic calibration, 10:1 threshold gate, and TreeSHAP review triage.", cap_s),
            ])
        )

    # TABLE I: 7-model comparison with 3-decimal thresholds
    t1_rows = [[
        Paragraph("<b>Model</b>", tbl_s),
        Paragraph("<b>&tau;</b>", tbl_s),
        Paragraph("<b>Acc</b>", tbl_s),
        Paragraph("<b>Prec</b>", tbl_s),
        Paragraph("<b>Rec</b>", tbl_s),
        Paragraph("<b>F2</b>", tbl_s),
        Paragraph("<b>PR-AUC</b>", tbl_s),
        Paragraph("<b>Loss</b>", tbl_s),
    ]]
    for r in comp:
        sn = r["model"].replace("Proposed (", "Prop. ").replace(")", "").replace("Pipeline ", "Pipe ")
        is_prop = "Proposed (RF" in r["model"]
        t1_rows.append([
            Paragraph(sn, tbl_l_s),
            Paragraph(f"{r['threshold']:.3f}", tbl_s),
            Paragraph(f"{r['accuracy']:.3f}", tbl_s),
            Paragraph(f"{r['precision']:.3f}", tbl_s),
            Paragraph(f"<b>{r['recall']:.3f}</b>" if is_prop else f"{r['recall']:.3f}", tbl_s),
            Paragraph(f"{r['f2']:.3f}", tbl_s),
            Paragraph(f"{r['pr_auc']:.3f}", tbl_s),
            Paragraph(f"<b>{r['expected_loss']:.0f}</b>" if is_prop else f"{r['expected_loss']:.0f}", tbl_s),
        ])
    t1 = Table(t1_rows, colWidths=[col_w * 0.25, col_w * 0.10, col_w * 0.10, col_w * 0.10, col_w * 0.11, col_w * 0.10, col_w * 0.13, col_w * 0.11])
    t1.setStyle(_compact_tbl_style(highlight_rows=[5]))
    story.append(KeepTogether([t1, Paragraph("TABLE I. HELD-OUT TEST EVALUATION (n=919, COST C<Sub>FN</Sub>=10, C<Sub>FP</Sub>=1)", cap_s)]))

    roc_img = PLOTS_DIR / "fig_roc_pr_curves.png"
    if roc_img.exists():
        story.append(
            KeepTogether([
                Image(str(roc_img), width=col_w - 2, height=(col_w - 2) * 0.411),
                Paragraph("Fig. 2. ROC and Precision-Recall curves comparing baselines B1&ndash;B3 against Proposed TPI models.", cap_s),
            ])
        )

    cm_img = PLOTS_DIR / "fig_confusion_matrices.png"
    if cm_img.exists():
        story.append(
            KeepTogether([
                Image(str(cm_img), width=col_w - 2, height=(col_w - 2) * 0.252),
                Paragraph("Fig. 3. Test-set confusion matrices: Proposed RF+TPI reduces missed tsunamis (FN) from 72 (B1 raw) to 14.", cap_s),
            ])
        )

    # TABLE II: Keep Section IV + IV-A headings directly bound with TABLE II so headings never orphan
    ab_rows = [[
        Paragraph("<b>Ablation Experiment</b>", tbl_l_s),
        Paragraph("<b>Setting</b>", tbl_s),
        Paragraph("<b>Rec</b>", tbl_s),
        Paragraph("<b>FA/Q</b>", tbl_s),
        Paragraph("<b>Loss / Metric</b>", tbl_s),
    ]]
    for r in a1:
        m_short = r["model"].replace("Random Forest", "RF").replace("Logistic Regression", "LR").replace("SVM (RBF)", "SVM")
        ab_rows.append([
            Paragraph(f"A1: {m_short} w/o&rarr;w/ TPI", tbl_l_s),
            Paragraph("&tau;* opt", tbl_s),
            Paragraph(f"{r['recall_without_tpi']:.3f}&rarr;{r['recall_with_tpi']:.3f}", tbl_s),
            Paragraph("&mdash;", tbl_s),
            Paragraph(f"{r['expected_loss_without_tpi']:.0f}&rarr;{r['expected_loss_with_tpi']:.0f}", tbl_s),
        ])
    ab_rows.append([
        Paragraph("A2: Uniform vs Diff. Mech", tbl_l_s),
        Paragraph("0.5 vs diff", tbl_s),
        Paragraph(f"{a2[1]['recall']:.3f}/{a2[0]['recall']:.3f}", tbl_s),
        Paragraph("&mdash;", tbl_s),
        Paragraph(f"Loss {a2[1]['expected_loss']:.0f} vs {a2[0]['expected_loss']:.0f}", tbl_s),
    ])
    for r in a3:
        ab_rows.append([
            Paragraph("A3: Depth Scale &lambda;", tbl_l_s),
            Paragraph(f"{r['depth_scale_km']} km", tbl_s),
            Paragraph(f"{r['recall']:.3f}", tbl_s),
            Paragraph("&mdash;", tbl_s),
            Paragraph(f"Loss {r['expected_loss']:.0f} (PR {r['pr_auc']:.3f})", tbl_s),
        ])
    for r in a4:
        ab_rows.append([
            Paragraph("A4: Cost Ratio Frontier", tbl_l_s),
            Paragraph(f"{r['cost_ratio_label']} ({r['threshold']:.2f})", tbl_s),
            Paragraph(f"{r['recall']:.3f}", tbl_s),
            Paragraph(f"{r['false_alarms_per_100']:.1f}", tbl_s),
            Paragraph(f"Loss {r['expected_loss_at_10_to_1']:.0f}", tbl_s),
        ])
    for r in a6:
        ab_rows.append([
            Paragraph("A6: Review Gate Band", tbl_l_s),
            Paragraph(r["band"].replace("Narrow ", "").replace("Default ", "").replace("Conservative ", ""), tbl_s),
            Paragraph(f"Auto {r['automated_coverage_pct']:.1f}%", tbl_s),
            Paragraph(f"{r['review_queue_pct']:.1f}%", tbl_s),
            Paragraph(f"Absorbs {r['error_absorption_pct']:.1f}%", tbl_s),
        ])
    t_ab = Table(ab_rows, colWidths=[col_w * 0.28, col_w * 0.17, col_w * 0.21, col_w * 0.125, col_w * 0.215])
    t_ab.setStyle(_compact_tbl_style(highlight_rows=[1, 10, 13]))
    story.append(
        KeepTogether([
            Paragraph("IV. ABLATIONS, SIGNIFICANCE &amp; LANDMARK CASES", h1_s),
            Paragraph("<i>A. Ablation Suite (A1&ndash;A6) &amp; Statistical Significance</i>", h2_s),
            t_ab,
            Paragraph("TABLE II. ABLATIONS A1&ndash;A6 (TPI PHYSICS, COST RATIO &amp; QUEUE % UNDER REVIEW GATE)", cap_s),
        ])
    )

    tpi_img = PLOTS_DIR / "fig_tpi_ablation.png"
    if tpi_img.exists():
        story.append(
            KeepTogether([
                Image(str(tpi_img), width=col_w - 2, height=(col_w - 2) * 0.387),
                Paragraph("Fig. 4. Ablations A1&ndash;A3: adding TPI raises RF recall (+1.45 pts), differential Aki&ndash;Richards weights cut expected loss, and &lambda;=70 km peaks depth scaling.", cap_s),
            ])
        )

    r5 = stat["repeated_5_splits"]
    mc1 = stat["mcnemar_proposed_vs_b1_raw"]
    mc3 = stat["mcnemar_proposed_vs_b3_no_tpi"]
    mc4 = stat["mcnemar_proposed_vs_b4_threshold"]
    story.append(
        Paragraph(
            f"While B3 (without TPI) achieves slightly fewer false alarms on the single test partition (loss 377 vs. 400), integrating TPI increases "
            f"RF tsunami recall from 0.8841 to {prop_rf['recall']:.4f} (cutting false negatives from {b3['fn']} to {prop_rf['fn']}), ranks #1 across "
            f"all global TreeSHAP drivers (mean |SHAP|={metrics['global_shap_importance'][0]['mean_abs_shap']:.4f}, over 2&times; magnitude's "
            f"{metrics['global_shap_importance'][1]['mean_abs_shap']:.4f}), and lowers LR expected loss (437&rarr;436). On probability calibration (A5), "
            f"non-parametric Isotonic regression achieves validation log-loss 0.2958 (vs. 0.3030 Platt Sigmoid) and cuts uncalibrated test log-loss from "
            f"{a5[0]['test_logloss']:.4f} to {a5[1]['test_logloss']:.4f}, stabilizing risk thresholds around &tau;*={metrics['operating_threshold']:.3f}. "
            f"On held-out test seismicity (n={metrics['split_sizes']['test']}), Fig. 3 details exact confusion counts: Proposed RF+TPI achieves "
            f"TP={prop_rf['tp']}, FN={prop_rf['fn']}, TN={prop_rf['tn']}, and FP={prop_rf['fp']}, recovering 58 historical tsunamis missed by raw B1 "
            f"(TP={b1['tp']}, FN={b1['fn']}, TN={b1['tn']}, FP={b1['fp']}) while shifting moderate-confidence positives into the [0.35, 0.65) human review gate.",
            body_s,
        )
    )
    story.append(
        Paragraph(
            f"Across 5 repeated stratified splits, Proposed RF+TPI achieves {r5['proposed_recall_mean_std']} recall vs. B1 {r5['b1_recall_mean_std']} and "
            f"{r5['proposed_loss_mean_std']} expected loss vs. {r5['b1_loss_mean_std']} (Wilcoxon p {_fmt_p(r5['wilcoxon_recall_p'])}; "
            f"McNemar &chi;<super>2</super>={mc1['statistic']:.1f} vs. B1 p {_fmt_p(mc1['p_value'])}, "
            f"&chi;<super>2</super>={mc3['statistic']:.1f} vs. B3 p {_fmt_p(mc3['p_value'])}, &chi;<super>2</super>={mc4['statistic']:.1f} vs. B4 p {_fmt_p(mc4['p_value'])}).",
            body_s,
        )
    )

    cf_img = PLOTS_DIR / "fig_cost_frontier.png"
    if cf_img.exists():
        story.append(
            KeepTogether([
                Image(str(cf_img), width=col_w - 2, height=(col_w - 2) * 0.378),
                Paragraph("Fig. 5. Asymmetric cost frontier (Ablation A4): expected 10:1 loss reaches its clean minimum at the 10:1 cost ratio (&tau;*=0.100).", cap_s),
            ])
        )

    shap_img = PLOTS_DIR / "fig_shap_summary.png"
    if shap_img.exists():
        story.append(
            KeepTogether([
                Image(str(shap_img), width=col_w - 2, height=(col_w - 2) * 0.528),
                Paragraph("Fig. 6. Global TreeSHAP feature attribution ranking confirming dominance of TPI, magnitude, focal depth, latitude, and PB2002 distance.", cap_s),
            ])
        )

    # Table III kept cleanly with Section IV-B heading
    c_rows = [[
        Paragraph("<b>Historical Event</b>", tbl_l_s),
        Paragraph("<b>Mw / h</b>", tbl_s),
        Paragraph("<b>TPI</b>", tbl_s),
        Paragraph("<b>P</b>", tbl_s),
        Paragraph("<b>True</b>", tbl_s),
        Paragraph("<b>Decision Tier</b>", tbl_s),
    ]]
    for c in cases:
        tpi_str = f"{c['tpi']:,.0f}" if c["tpi"] >= 1000 else f"{c['tpi']:.1f}"
        tier_clean = "HIGH ALERT" if c["action_tier"] == "HIGH_ALERT" else ("ESCALATE" if "ESCALATE" in c["action_tier"] else "STAND DOWN")
        ev_short = c["landmark_name"].replace("2012 Indian Ocean (Wharton Basin)", "2012 Wharton (SS)").replace(", Chile", "").replace(" Islands", "")
        c_rows.append([
            Paragraph(ev_short, tbl_l_s),
            Paragraph(f"{c['magnitude']:.1f}/{c['depth_km']:.0f}", tbl_s),
            Paragraph(tpi_str, tbl_s),
            Paragraph(f"{c['calibrated_probability']:.3f}", tbl_s),
            Paragraph("Yes" if c["historical_tsunami"] == 1 else "No", tbl_s),
            Paragraph(tier_clean, tbl_s),
        ])
    t_case = Table(c_rows, colWidths=[col_w * 0.29, col_w * 0.14, col_w * 0.16, col_w * 0.10, col_w * 0.09, col_w * 0.22])
    t_case.setStyle(_compact_tbl_style(highlight_rows=[2, 5, 1]))
    story.append(
        KeepTogether([
            Paragraph("<i>B. Withheld Historical Landmark Validation (n=9)</i>", h2_s),
            t_case,
            Paragraph("TABLE III. WITHHELD LANDMARK EARTHQUAKE EVALUATION (M<Sub>w</Sub> / DEPTH h IN KM)", cap_s),
        ])
    )

    cs_img = PLOTS_DIR / "fig_landmark_case_studies.png"
    if cs_img.exists():
        story.append(
            KeepTogether([
                Image(str(cs_img), width=col_w - 2, height=(col_w - 2) * 0.486),
                Paragraph("Fig. 7. Withheld landmark separation: shallow megathrusts exceed &tau;*=0.100 while deep/strike-slip controls clear safely.", cap_s),
            ])
        )

    story.append(Paragraph("V. PRODUCTION DEPLOYMENT &amp; TELEMETRY CONSOLE", h1_s))
    story.append(
        Paragraph(
            "To validate operational usability beyond offline notebooks, the frozen bundle is packaged into a Python 3.11-slim "
            "OCI container running FastAPI and deployed publicly behind custom HTTPS domain <i>https://www.proofsy.tech</i> (with HTTP 308 apex canonicalization "
            "from <i>https://proofsy.tech</i>). At startup, pickled 5-fold Random Forest estimators switch in memory to single-thread inference (<i>n_jobs=1</i>), "
            "eliminating joblib fork overhead on single-row requests without modifying weights or predictions.",
            body_s,
        )
    )

    # TABLE IV: Operational REST Telemetry & Frontend Capabilities
    api_rows = [
        [Paragraph("<b>Endpoint / Module</b>", tbl_l_s), Paragraph("<b>Verification &amp; Runtime Role</b>", tbl_l_s)],
        [Paragraph("POST /api/predict", tbl_l_s), Paragraph("Pydantic v2 bounds (422), TPI, consensus, TreeSHAP &amp; queue gate", tbl_l_s)],
        [Paragraph("POST /api/sensitivity", tbl_l_s), Paragraph("Batched 8-depth [10..300 km] &times; 4-mechanism counterfactual sweep", tbl_l_s)],
        [Paragraph("GET /api/system-status", tbl_l_s), Paragraph("Model readiness, &tau;=0.100, gate [0.35, 0.65], 1,129 PB2002 segments", tbl_l_s)],
        [Paragraph("GET /api/live-usgs", tbl_l_s), Paragraph("Live USGS M6.0+ ComCat stream with 3.0 s cache failover", tbl_l_s)],
        [Paragraph("GET /api/audit-log", tbl_l_s), Paragraph("Thread-safe 50-slot ring buffer + atomic RLock/os.replace queue", tbl_l_s)],
        [Paragraph("Web Cartographic UI", tbl_l_s), Paragraph("Natural Earth 1:50m coastlines/borders [16] + PB2002 vector overlay", tbl_l_s)],
    ]
    t_api = Table(api_rows, colWidths=[col_w * 0.34, col_w * 0.66])
    t_api.setStyle(_compact_tbl_style(highlight_rows=[]))
    story.append(KeepTogether([t_api, Paragraph("TABLE IV. PRODUCTION FASTAPI TELEMETRY &amp; CONSOLE CAPABILITIES", cap_s)]))

    story.append(Paragraph("<i>A. Live Verification &amp; Cartographic Interpretability</i>", h2_s))
    story.append(
        Paragraph(
            "An interactive zero-dependency frontend renders real Web Mercator Natural Earth 1:50m landmasses and 1:110m national boundaries [16] "
            "aligned with all 1,129 UTIG PB2002 subduction segments, decodes all 39 PB2002 tectonic plate identifiers, decomposes TPI into potency, "
            "depth retention percentage, and mechanism uplift tier, and provides plain-language TreeSHAP takeaways alongside a built-in operator glossary. "
            "Live production verification on <i>https://www.proofsy.tech</i> records sub-200 ms end-to-end scoring including TreeSHAP (2004 Sumatra "
            "HIGH_ALERT p=0.7084, TPI=920,182.127 in 189.81 ms; 2011 Tohoku ESCALATE_REVIEW p=0.6264, TPI=933,421.931 with 133.5 ms header latency; "
            "1994 Bolivia deep control STAND_DOWN p=0.0913, TPI=7.643). Read-only container environments route atomic RLock/os.replace queue persistence to "
            "ephemeral storage (<i>VERCEL=1</i>), and all 25 automated <i>pytest</i> verification checks pass with zero runtime errors.",
            body_s,
        )
    )

    seq_img = DIAGRAMS_DIR / "fig5_sequence.png"
    if seq_img.exists():
        story.append(
            KeepTogether([
                Image(str(seq_img), width=col_w - 2, height=(col_w - 2) * 0.616),
                Paragraph("Fig. 8. Twelve-step real-time scoring sequence from POST /api/predict through TPI, 3-model calibrated consensus, [0.35, 0.65) gating, TreeSHAP explanation, and queue resolution.", cap_s),
            ])
        )

    story.append(Paragraph("VI. LIMITATIONS &amp; FUTURE WORK", h1_s))
    story.append(
        Paragraph(
            "Archival USGS focal-mechanism availability covers 13.9% of pre-2024 historical M&ge;6.5 events, though modern automated moment tensors address this at inference time. "
            "Scalar point-source features also omit finite-fault slip heterogeneity and nearshore coastal bathymetry amplification; under the 10:1 cost rule, rare great oceanic "
            "strike-slip ruptures (e.g., 2012 Wharton Basin M8.6) receive conservative HIGH_ALERT warnings. Future extensions integrate real-time Global CMT W-phase tensors, "
            "continental shelf slope bathymetry, and wave run-up regression.",
            body_s,
        )
    )

    story.append(Paragraph("VII. CONCLUSION", h1_s))
    story.append(
        Paragraph(
            "Combining Okal's physics excitation scaling (TPI) with fold-safe SMOTE, Isotonic calibration, Elkan 10:1 cost thresholding (&tau;*=0.100), "
            "TreeSHAP explanations, and a containerized real-time FastAPI console transforms tsunami source screening from an uncalibrated accuracy benchmark into a "
            f"transparent, safety-first operational system (RF PR-AUC {prop_rf['pr_auc']:.3f}, SVM PR-AUC {prop_svm['pr_auc']:.3f}, LR PR-AUC {prop_lr['pr_auc']:.3f}).",
            body_s,
        )
    )

    story.append(Paragraph("VIII. DATA, CODE AVAILABILITY &amp; ACKNOWLEDGMENT", h1_s))
    story.append(
        Paragraph(
            "All seismic and tsunami catalog inputs originate from public NOAA/NCEI [10], USGS ANSS ComCat [11], UTIG PB2002 [15], and Natural Earth [16] archives. "
            "The frozen inference bundle, training/ablation scripts, container specification, and 25-case automated verification suite are publicly maintained at "
            "<i>https://github.com/bhaskar1461/Tsunami_Major_Project_E4</i>. The authors thank the Department of Computer Science and Engineering, Sreenidhi Institute "
            "of Science and Technology (Autonomous), Hyderabad, and project supervisor Dr. Devavarapu Sreenivasa Rao for academic supervision and evaluation.",
            body_s,
        )
    )

    story.append(Paragraph("REFERENCES", h1_s))
    refs = [
        "[1] I. Ziadi, N. Essaddi, and M. Besbes, \"AI-Driven Classification of Tsunami-Generating Earthquakes: Harnessing Random Forest, SVM, and Logistic Regression for Early Detection,\" IEEE JSTARS, vol. 19, pp. 8441&ndash;8447, 2026, doi:10.1109/JSTARS.2026.3664318.",
        "[2] L. Breiman, \"Random forests,\" Machine Learning, vol. 45, no. 1, pp. 5&ndash;32, 2001.",
        "[3] C. Cortes and V. Vapnik, \"Support-vector networks,\" Machine Learning, vol. 20, no. 3, pp. 273&ndash;297, 1995.",
        "[4] S. M. Lundberg and S.-I. Lee, \"A unified approach to interpreting model predictions,\" Proc. NeurIPS, pp. 4765&ndash;4774, 2017.",
        "[5] E. A. Okal, \"Seismic parameters controlling far-field tsunami amplitudes,\" Pure Appl. Geophys., vol. 126, pp. 175&ndash;198, 1988.",
        "[6] N. V. Chawla, K. W. Bowyer, L. O. Hall, and W. P. Kegelmeyer, \"SMOTE: Synthetic minority over-sampling technique,\" J. Artif. Intell. Res., vol. 16, pp. 321&ndash;357, 2002.",
        "[7] C. Elkan, \"The foundations of cost-sensitive learning,\" Proc. IJCAI, pp. 973&ndash;978, 2001.",
        "[8] V. V. Titov et al., \"Real-time tsunami forecasting: Challenges and solutions,\" Natural Hazards, vol. 35, pp. 41&ndash;58, 2005.",
        "[9] UNESCO/IOC, \"Tsunami Early Warning and Mitigation Systems,\" https://tsunami.ioc-unesco.org/",
        "[10] NOAA/NCEI, \"Global Historical Tsunami Database,\" National Centers for Environmental Information, doi:10.7289/V5PN93H7.",
        "[11] U.S. Geological Survey, \"ANSS Comprehensive Earthquake Catalog (ComCat),\" https://earthquake.usgs.gov/",
        "[12] F. Pedregosa et al., \"Scikit-learn: Machine learning in Python,\" J. Mach. Learn. Res., vol. 12, pp. 2825&ndash;2830, 2011.",
        "[13] J. C. Platt, \"Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods,\" MIT Press, 2000.",
        "[14] A. Niculescu-Mizil and R. Caruana, \"Predicting good probabilities with supervised learning,\" Proc. ICML, pp. 625&ndash;632, 2005.",
        "[15] P. Bird, \"An updated digital model of plate boundaries,\" Geochem. Geophys. Geosyst., vol. 4, no. 3, 1027, doi:10.1029/2001GC000252, 2003.",
        "[16] Natural Earth, \"Free Vector and Raster Map Data (1:50m Land &amp; 1:110m Boundary Lines),\" https://www.naturalearthdata.com/",
        "[17] S. Ramirez, \"FastAPI High-Performance Web Framework for Python,\" https://fastapi.tiangolo.com/",
    ]
    for rf in refs:
        story.append(Paragraph(rf, ref_s))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story)
    return out_path


def build_ieee_paper_docx(out_path: Path) -> Path:
    metrics, cases = load_artifacts()
    ds = metrics["dataset_summary"]
    comp = metrics["comparative_table"]
    a5 = metrics["ablation_a5_calibration"]
    a6 = metrics["ablation_a6_uncertainty_gate"]
    stat = metrics["statistical_tests"]

    prop_rf = next(r for r in comp if r["model"] == "Proposed (RF + TPI)")
    b1 = next(r for r in comp if r["model"] == "B1: RF raw")
    loss_red_pct = ((b1["expected_loss"] - prop_rf["expected_loss"]) / b1["expected_loss"]) * 100.0

    doc = Document()
    sec0 = doc.sections[0]
    sec0.top_margin = Inches(0.60)
    sec0.bottom_margin = Inches(0.60)
    sec0.left_margin = Inches(0.60)
    sec0.right_margin = Inches(0.60)
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(9.2)

    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_t.add_run(META["subtitle"])
    r.font.bold = True
    r.font.size = Pt(15.5)

    s1, s2 = META["students"][0], META["students"][1]
    p_a = doc.add_paragraph()
    p_a.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_a.add_run(f"{s1['name']}, {s2['name']}, and {META['guide']['name']}\n").font.bold = True
    p_a.add_run(
        f"{META['dept']}, {META['college']} (Autonomous), {META['address']}\n"
        f"Student IDs: {s1['roll']}, {s2['roll']} | {META['guide']['title']} | Contact: 23311a05y6@cse.sreenidhi.edu.in"
    ).font.italic = True

    sec_2col = doc.add_section(WD_SECTION.CONTINUOUS)
    sectPr = sec_2col._sectPr
    cols = sectPr.xpath("./w:cols")
    if cols:
        cols[0].set(qn("w:num"), "2")
        cols[0].set(qn("w:space"), "340")
    else:
        el = OxmlElement("w:cols")
        el.set(qn("w:num"), "2")
        el.set(qn("w:space"), "340")
        sectPr.append(el)

    def add_h(txt):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(3)
        rn = p.add_run(txt)
        rn.font.bold = True
        rn.font.size = Pt(10.0)

    def add_p(txt, bold=False):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(4)
        rn = p.add_run(txt)
        rn.font.bold = bold

    add_p(
        f"Abstract—We present a physics-informed, cost-sensitive, explainable tsunami classification framework extending "
        f"Ziadi et al. (2026) [1] across N={ds.get('total_merged_events')} fused NOAA/NCEI + USGS ComCat earthquakes "
        f"(1900–2024, Mw >= 6.5; {ds.get('tsunami_positive_count')} tsunamigenic). Integrating the Tsunami Potential Index "
        f"(TPI = 10^[1.5(Mw-5)]*exp(-h/70)*W_mech), PB2002 trench distance (1,129 segments), fold-safe SMOTE, Isotonic calibration, "
        f"10:1 cost optimization (tau*={metrics['operating_threshold']:.3f}), and TreeSHAP review triage improves tsunami recall from "
        f"{b1['recall']:.4f} to {prop_rf['recall']:.4f} while reducing expected 10:1 warning loss by {loss_red_pct:.1f}% "
        f"({b1['expected_loss']:.0f} to {prop_rf['expected_loss']:.0f}). A containerized FastAPI console is live at https://www.proofsy.tech.",
        bold=True,
    )
    add_p("Index Terms—Tsunami Classification, Tsunami Potential Index (TPI), Cost-Sensitive Learning, Probability Calibration, TreeSHAP, PB2002, FastAPI Console.")

    add_h("I. INTRODUCTION")
    add_p(
        "Rapid source-side tsunami screening must prevent catastrophic missed detections while keeping operator alert loads manageable. "
        "Prior baselines [1] benchmark RF, SVM, and Logistic Regression on raw features under unweighted thresholds, missing over half of "
        "tsunamigenic events due to severe 15.07% positive class imbalance. We bridge Okal's physical tsunami scaling [5], Bird's PB2002 "
        "subduction geometry [15], and Elkan's 10:1 cost theory [7] with TreeSHAP [4] human-in-the-loop review and live web deployment."
    )

    add_h("II. METHODOLOGY & ARCHITECTURE")
    add_p(
        f"NOAA/NCEI tsunami records ({ds.get('noaa_total_records')}) and USGS ComCat M>=6.5 hypocenters ({ds.get('usgs_raw_features')}) are merged, "
        f"deduplicated (N={ds.get('total_merged_events')}), and enriched with Aki-Richards mechanism weights (1.0 thrust, 0.6 normal, 0.2 strike-slip, 0.5 unknown) "
        f"and exact Haversine distance to 1,129 PB2002 SUB steps. Nine landmark earthquakes are withheld prior to a 2757/919/919 stratified split. "
        f"SMOTE executes strictly inside 5-fold Stratified CV, Isotonic calibration lowers test log-loss from {a5[0]['test_logloss']:.4f} to {a5[1]['test_logloss']:.4f}, "
        f"and validation thresholding selects tau*={metrics['operating_threshold']:.3f}."
    )

    add_h("III. EXPERIMENTAL RESULTS, ABLATIONS & CASES")
    tbl = doc.add_table(rows=len(comp) + 1, cols=7)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdrs = ["Model", "Acc", "Prec", "Rec", "F2", "PR-AUC", "Loss"]
    for i, h in enumerate(hdrs):
        tbl.rows[0].cells[i].paragraphs[0].add_run(h).font.bold = True
    for r_i, r in enumerate(comp, start=1):
        vals = [r["model"], f"{r['accuracy']:.3f}", f"{r['precision']:.3f}", f"{r['recall']:.3f}", f"{r['f2']:.3f}", f"{r['pr_auc']:.3f}", f"{r['expected_loss']:.0f}"]
        for c_i, v in enumerate(vals):
            tbl.rows[r_i].cells[c_i].paragraphs[0].add_run(v).font.size = Pt(8)

    r5 = stat["repeated_5_splits"]
    add_p(
        f"Repeated 5-split validation confirms significant improvements (recall {r5['proposed_recall_mean_std']} vs B1 {r5['b1_recall_mean_std']}; "
        f"Wilcoxon recall {_fmt_p_plain(r5['wilcoxon_recall_p'])}, McNemar vs B1 {_fmt_p_plain(stat['mcnemar_proposed_vs_b1_raw']['p_value'])}, "
        f"vs B3 {_fmt_p_plain(stat['mcnemar_proposed_vs_b3_no_tpi']['p_value'])}). Default [0.35, 0.65) gating (A6) routes {a6[1]['review_queue_pct']}% "
        f"of events to human analysts while absorbing {a6[1]['error_absorption_pct']}% of baseline errors. All 9 withheld landmark cases align cleanly "
        f"(2004 Sumatra p=0.708 HIGH_ALERT, 2011 Tohoku p=0.626 ESCALATE_REVIEW, 1994 Bolivia/2010 Haiti/2015 Hindu Kush STAND_DOWN)."
    )

    tbl_c = doc.add_table(rows=len(cases) + 1, cols=6)
    tbl_c.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Landmark Event", "Mw/h", "TPI", "Prob", "True", "Tier"]):
        tbl_c.rows[0].cells[i].paragraphs[0].add_run(h).font.bold = True
    for r_i, c in enumerate(cases, start=1):
        vals = [
            c["landmark_name"],
            f"{c['magnitude']:.1f}/{c['depth_km']:.0f}",
            f"{c['tpi']:,.1f}",
            f"{c['calibrated_probability']:.3f}",
            "Yes" if c["historical_tsunami"] == 1 else "No",
            c["action_tier"],
        ]
        for c_i, v in enumerate(vals):
            tbl_c.rows[r_i].cells[c_i].paragraphs[0].add_run(v).font.size = Pt(7.5)

    for fig_p in [
        DIAGRAMS_DIR / "fig1_architecture.png",
        PLOTS_DIR / "fig_roc_pr_curves.png",
        PLOTS_DIR / "fig_confusion_matrices.png",
        PLOTS_DIR / "fig_tpi_ablation.png",
        PLOTS_DIR / "fig_cost_frontier.png",
        PLOTS_DIR / "fig_shap_summary.png",
        PLOTS_DIR / "fig_landmark_case_studies.png",
        DIAGRAMS_DIR / "fig5_sequence.png",
    ]:
        if fig_p.exists():
            p_im = doc.add_paragraph()
            p_im.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_im.add_run().add_picture(str(fig_p), width=Inches(3.1))

    add_h("IV. PRODUCTION DEPLOYMENT & CONSOLE")
    add_p(
        "The trained bundle is deployed via a Python 3.11-slim OCI container hosting FastAPI at https://www.proofsy.tech (HTTP 308 from https://proofsy.tech). "
        "Runtime upgrades include in-memory single-threaded RF scoring (n_jobs=1), Pydantic v2 strict bounds (HTTP 422), "
        "POST /api/sensitivity (8 depths x 4 mechanisms), GET /api/system-status, 50-entry /api/audit-log ring buffer, "
        "3.0 s USGS ComCat cache failover, atomic RLock + os.replace() queue writes (/tmp/review_queue.json on VERCEL=1), "
        "and a Natural Earth 1:50m + PB2002 Web Mercator map console verified across 25 automated tests. Live endpoint timings "
        "record sub-200 ms end-to-end scoring (2004 Sumatra HIGH_ALERT p=0.7084 in 189.81 ms; 2011 Tohoku ESCALATE_REVIEW p=0.6264, 133.5 ms header latency)."
    )

    add_h("V. LIMITATIONS, DATA AVAILABILITY & REFERENCES")
    add_p(
        "Future extensions address 13.9% historical focal-mechanism coverage via live W-phase GCMT ingestion and nearshore bathymetric run-up coupling. "
        "Overall, TPI physics, 10:1 cost calibration, TreeSHAP interpretability, and containerized deployment deliver an auditable operational early warning console. "
        "All code, frozen model artifacts, and the 25-test suite are maintained at https://github.com/bhaskar1461/Tsunami_Major_Project_E4 under supervision of Dr. Devavarapu Sreenivasa Rao, SNIST CSE."
    )
    add_p(
        "Key References: [1] Ziadi et al., IEEE JSTARS 2026; [4] Lundberg & Lee, NeurIPS 2017; [5] Okal, Pure Appl. Geophys. 1988; "
        "[6] Chawla et al., JAIR 2002; [7] Elkan, IJCAI 2001; [10] NOAA/NCEI Tsunami DB; [11] USGS ComCat; [15] Bird, Geochem. Geophys. Geosyst. 2003; [16] Natural Earth."
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path


def generate_all() -> tuple[Path, Path]:
    p_pdf = build_ieee_paper_pdf(DOCS_DIR / "E4_IEEE_Research_Paper_Complete.pdf")
    p_docx = build_ieee_paper_docx(DOCS_DIR / "E4_IEEE_Research_Paper_Complete.docx")
    print(f"Generated 4-page IEEE Paper -> {p_pdf} & {p_docx}")
    return p_pdf, p_docx


if __name__ == "__main__":
    generate_all()
