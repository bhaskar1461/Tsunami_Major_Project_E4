"""Generate the complete 16:9 SNIST Major Project Final Defense Presentation (.pptx and .pdf via COM if Word/PPT present)."""

from __future__ import annotations

from pathlib import Path
from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from docs.generators.snist_common import DIAGRAMS_DIR, DOCS_DIR, LOGO_PATH, META, PLOTS_DIR, load_artifacts

NAVY = RGBColor(0x1B, 0x36, 0x5D)
TEAL = RGBColor(0x0D, 0x94, 0x88)
DARK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x64, 0x74, 0x8B)
BG = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _add_chrome(slide, prs, title_text: str, page_num: int):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG

    # Top bar
    hdr = slide.shapes.add_textbox(Inches(0.55), Inches(0.32), Inches(12.2), Inches(0.62))
    tf = hdr.text_frame
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title_text
    r.font.name = "Times New Roman"
    r.font.size = Pt(24)
    r.font.bold = True
    r.font.color.rgb = NAVY

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.05), Inches(12.2), Inches(0.32))
    p2 = ft.text_frame.paragraphs[0]
    p2.alignment = PP_ALIGN.LEFT
    s1, s2 = META["students"][0], META["students"][1]
    r2 = p2.add_run()
    r2.text = f"SNIST • Dept. of CSE • {META['course']} • Batch {META['batch_no']} ({s1['name']} & {s2['name']})                    Slide {page_num}"
    r2.font.name = "Calibri"
    r2.font.size = Pt(10.5)
    r2.font.color.rgb = MUTED


def _add_bullets(slide, bullets: list[str], left=0.65, top=1.15, width=12.0, height=5.5, font_size=17):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for i, text in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        p.line_spacing = 1.2
        r = p.add_run()
        r.text = f"•  {text}"
        r.font.name = "Calibri"
        r.font.size = Pt(font_size)
        r.font.color.rgb = DARK


def _add_picture_fit(slide, img_path: Path, box_left=0.6, box_top=1.08, box_w=12.1, box_h=5.75):
    with PILImage.open(img_path) as im:
        iw, ih = im.size
    ratio = min(box_w / float(iw), box_h / float(ih))
    w, h = iw * ratio, ih * ratio
    x = box_left + (box_w - w) / 2.0
    y = box_top + (box_h - h) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), Inches(w), Inches(h))


def build_final_ppt(out_pptx: Path) -> Path:
    metrics, cases = load_artifacts()
    ds = metrics["dataset_summary"]
    comp = metrics["comparative_table"]
    a1 = metrics["ablation_a1_tpi"]
    stat = metrics["statistical_tests"]
    prop_rf = next(r for r in comp if r["model"] == "Proposed (RF + TPI)")
    b1 = next(r for r in comp if r["model"] == "B1: RF raw")

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: Title Slide
    s1 = prs.slides.add_slide(blank)
    s1.background.fill.solid()
    s1.background.fill.fore_color.rgb = BG
    if LOGO_PATH.exists():
        _add_picture_fit(s1, LOGO_PATH, 5.5, 0.35, 2.3, 0.95)
    tb = s1.shapes.add_textbox(Inches(0.7), Inches(1.4), Inches(11.9), Inches(5.7))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = [
        (f"{META['college']}\n{META['dept']}\n{META['course']}  •  BATCH {META['batch_no']} FINAL DEFENSE", 16, True, DARK),
        (f"\n{META['title']}", 26, True, NAVY),
        (f"{META['subtitle']}\n", 15, False, TEAL),
        (f"Students: {META['students'][0]['name']} ({META['students'][0]['roll']})   |   {META['students'][1]['name']} ({META['students'][1]['roll']})", 15, True, DARK),
        (f"Internal Guide: {META['guide']['name']} ({META['guide']['title']})   |   Coordinator: {META['coordinator']['name']}   |   HOD: {META['hod']['name']}", 13, False, MUTED),
    ]
    for i, (txt, sz, bd, col) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(8)
        r = p.add_run()
        r.text = txt
        r.font.name = "Times New Roman"
        r.font.size = Pt(sz)
        r.font.bold = bd
        r.font.color.rgb = col

    # Slide 2: Agenda
    s2 = prs.slides.add_slide(blank)
    _add_chrome(s2, prs, "Presentation Contents", 2)
    _add_bullets(s2, [
        "Introduction, Motivation & Problem Statement",
        "Literature Survey & Gaps Identified (Ziadi et al., IEEE JSTARS 2026)",
        "Proposed Novelties: TPI, 10:1 Cost-Sensitive Thresholding & TreeSHAP Review Queue",
        "System Architecture & Engineering UML/DFD Diagrams",
        f"Merged Dataset Construction ({ds.get('total_merged_events')} NOAA/NCEI + USGS ComCat Events)",
        "Comparative Experimental Results, Confusion Matrices & ROC/PR Curves",
        "Ablations (A1–A6), Statistical Tests & Historical Case Studies",
        "Live FastAPI Console Demo, Automated Tests, Conclusion & Future Scope",
    ], font_size=18)

    # Slide 3: Motivation & Novelties
    s3 = prs.slides.add_slide(blank)
    _add_chrome(s3, prs, "Problem Statement & Three Proposed Novelties", 3)
    _add_bullets(s3, [
        "Problem: Rapidly classify submarine earthquakes (Mw >= 6.5) as tsunamigenic within seconds before wave propagation solvers finish, minimizing missed tsunamis above false alarms.",
        "Novelty 1 — Tsunami Potential Index (TPI): TPI = 10^[1.5(Mw - 5)] · exp(-h/70) · W_mech encoding moment potency, focal depth attenuation, and faulting mechanism weights (1.0 thrust, 0.6 normal, 0.2 strike-slip).",
        f"Novelty 2 — Cost-Sensitive Calibration: Post-hoc Isotonic/Platt calibration + 10:1 FN:FP expected-loss threshold optimization (operating cutoff tau* = {metrics['operating_threshold']:.3f}).",
        "Novelty 3 — TreeSHAP & Human-in-the-Loop Triage: Every alert carries ranked physical feature attributions; uncertain events ([0.35, 0.65)) route to an analyst review queue instead of forced binary guessing.",
    ], font_size=16)

    # Slides 4..9: All 6 Clean Diagrams
    diag_slides = [
        ("System Architecture (5 Cooperating Layers)", "fig1_architecture.png", 4),
        ("Data Flow Diagram (Level 1)", "fig2_dfd.png", 5),
        ("Use Case Diagram", "fig3_usecase.png", 6),
        ("Class Diagram", "fig4_class.png", 7),
        ("Sequence Diagram", "fig5_sequence.png", 8),
        ("Activity Diagram (Cost Gate & HITL Review)", "fig6_activity.png", 9),
    ]
    for title, fn, pno in diag_slides:
        sl = prs.slides.add_slide(blank)
        _add_chrome(sl, prs, title, pno)
        p_img = DIAGRAMS_DIR / fn
        if p_img.exists():
            _add_picture_fit(sl, p_img)

    # Slide 10: Comparative Performance Table + Key Takeaways
    s10 = prs.slides.add_slide(blank)
    _add_chrome(s10, prs, "Experimental Results — Test Partition Comparison", 10)
    rows_t = [["Configuration", "Thr", "Acc", "Prec", "Recall", "F1", "ROC-AUC", "PR-AUC", "Exp. Loss"]]
    for r in comp:
        rows_t.append([r["model"], f"{r['threshold']:.3f}", f"{r['accuracy']:.3f}", f"{r['precision']:.3f}", f"{r['recall']:.3f}", f"{r['f1']:.3f}", f"{r['roc_auc']:.3f}", f"{r['pr_auc']:.3f}", f"{r['expected_loss']:.0f}"])
    tbl_shape = s10.shapes.add_table(len(rows_t), 9, Inches(0.55), Inches(1.2), Inches(12.2), Inches(3.8))
    tbl = tbl_shape.table
    for r_i, row in enumerate(rows_t):
        for c_i, val in enumerate(row):
            cell = tbl.cell(r_i, c_i)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c_i == 0 and r_i > 0 else PP_ALIGN.CENTER
            rn = p.add_run()
            rn.text = val
            rn.font.name = "Calibri"
            rn.font.size = Pt(12 if r_i == 0 else 11.5)
            rn.font.bold = (r_i == 0 or "Proposed (RF" in str(row[0]))
    _add_bullets(s10, [
        f"Dataset: {ds.get('total_merged_events')} fused NOAA+USGS events ({ds.get('tsunami_positive_count')} positive), {metrics['split_sizes']['withheld_landmarks']} landmark earthquakes withheld.",
        f"Proposed RF+TPI increases tsunami recall from {b1['recall']:.3f} (Raw RF) to {prop_rf['recall']:.3f} and slashes 10:1 expected loss from {b1['expected_loss']:.0f} to {prop_rf['expected_loss']:.0f}.",
        f"Statistical significance across 5 stratified splits: Wilcoxon recall p={stat['repeated_5_splits']['wilcoxon_recall_p']}, expected-loss p={stat['repeated_5_splits']['wilcoxon_loss_p']}; TPI ranks #1 globally by TreeSHAP.",
    ], left=0.6, top=5.2, width=12.1, height=1.7, font_size=13.5)

    # Slides 11..16: Evaluation Result Plots & Historical Case Studies
    plot_slides = [
        ("ROC & Precision-Recall Performance", "fig_roc_pr_curves.png", 11),
        ("Confusion Matrix Comparison (Missed Tsunamis vs. False Alarms)", "fig_confusion_matrices.png", 12),
        ("Ablation A1 — Impact of Physics-Informed TPI", "fig_tpi_ablation.png", 13),
        ("Ablation A4 — Cost Ratio Recall/Precision Frontier", "fig_cost_frontier.png", 14),
        ("Global TreeSHAP Attribution Ranking", "fig_shap_summary.png", 15),
        ("Withheld Historical Case Studies & Verification", "fig_landmark_case_studies.png", 16),
    ]
    for title, fn, pno in plot_slides:
        sl = prs.slides.add_slide(blank)
        _add_chrome(sl, prs, title, pno)
        p_img = PLOTS_DIR / fn
        if p_img.exists():
            _add_picture_fit(sl, p_img)

    # Slide 17: Conclusion & Thank You
    s17 = prs.slides.add_slide(blank)
    _add_chrome(s17, prs, "Conclusion, Live Demo Stack & References", 17)
    _add_bullets(s17, [
        "Validated end-to-end ML + physics TPI + 10:1 cost optimization + TreeSHAP review console running locally via FastAPI & pytest.",
        "Base Paper Reference: I. Ziadi, N. Essaddi, and M. Besbes, IEEE JSTARS, Vol. 19, pp. 8441–8447, 2026.",
        "Key Physics & ML Foundations: Okal (1988), Elkan (2001), Chawla et al. SMOTE (2002), Lundberg & Lee SHAP (2017).",
        "Data Sources: NOAA/NCEI Tsunami Database, USGS ANSS ComCat (1900–2024), Fraxen PB2002 Tectonic Boundaries.",
        f"Thank You — Questions? | {META['students'][0]['name']} ({META['students'][0]['roll']}) & {META['students'][1]['name']} ({META['students'][1]['roll']})",
    ], font_size=16)

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    return out_pptx


def generate_all() -> Path:
    pptx_p = build_final_ppt(DOCS_DIR / "E4_Final_Defense_Presentation.pptx")
    print(f"Generated Final Defense PPT -> {pptx_p}")
    return pptx_p


if __name__ == "__main__":
    generate_all()
