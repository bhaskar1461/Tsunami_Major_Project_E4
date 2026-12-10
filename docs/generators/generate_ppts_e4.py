"""
Generate ALL Batch E4 SNIST Major Project (9E888) Presentations:
  1. E4_Design_Presentation.pptx        (11.0 x 8.5 SNIST Design Seminar Deck — updated Guide & Roll No, clean diagrams)
  2. E4_Implementation_Presentation.pptx (11.0 x 8.5 SNIST Implementation Seminar Deck — code, API, UI, results, ablations, tests)
  3. E4_Final_Defense_Presentation.pptx (16:9 Defense Deck)
Plus automatic Microsoft PowerPoint COM PDF export when available on Windows.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from docs.generators.snist_common import (
    DIAGRAMS_DIR,
    DOCS_DIR,
    LOGO_PATH,
    META,
    PLOTS_DIR,
    load_artifacts,
)

BANNER_LOGO_PATH = Path(__file__).resolve().parent / "snist_banner_logo.png"
LIVE_UI_SCREENSHOT = DOCS_DIR / "_previews" / "live_console_1366.png"

NAVY = RGBColor(0x00, 0x20, 0x60)
SLATE = RGBColor(0x1E, 0x29, 0x3B)
TEXT_DARK = RGBColor(0x2D, 0x2A, 0x1F)
TEAL = RGBColor(0x0D, 0x94, 0x88)
CRIMSON = RGBColor(0xB9, 0x1C, 0x1C)
MUTED = RGBColor(0x52, 0x60, 0x71)
BORDER_GRAY = RGBColor(0xCB, 0xD5, 0xE1)
CARD_BG = RGBColor(0xF8, 0xFA, 0xFC)
SOFT_BLUE = RGBColor(0xEF, 0xF6, 0xFF)
SOFT_TEAL = RGBColor(0xF0, 0xFD, 0xFA)
SOFT_AMBER = RGBColor(0xFF, 0xFB, 0xEB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

W_169 = Inches(13.333)
H_169 = Inches(7.5)
W_STD = Inches(11.0)
H_STD = Inches(8.5)


def _add_picture_fit(slide, img_path: Path, box_left: float, box_top: float, box_w: float, box_h: float):
    with PILImage.open(img_path) as im:
        iw, ih = im.size
    ratio = min(box_w / float(iw), box_h / float(ih))
    w, h = iw * ratio, ih * ratio
    x = box_left + (box_w - w) / 2.0
    y = box_top + (box_h - h) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), Inches(w), Inches(h))


def _set_bg(slide, color: RGBColor = WHITE):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_box(slide, left: float, top: float, width: float, height: float, bg: RGBColor | None = None, border: RGBColor | None = None):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    if bg is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = bg
    else:
        shp.fill.background()
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(1.0)
    else:
        shp.line.fill.background()
    return shp


def _add_snist_cover_slide(prs: Presentation, seminar_label: str):
    """Build exact SNIST 11x8.5 official seminar cover slide."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, WHITE)

    banner = BANNER_LOGO_PATH if BANNER_LOGO_PATH.exists() else LOGO_PATH
    if banner.exists():
        _add_picture_fit(slide, banner, 3.0, 0.22, 5.0, 0.72)

    tb_hdr = slide.shapes.add_textbox(Inches(0.5), Inches(1.00), Inches(10.0), Inches(1.30))
    tf_hdr = tb_hdr.text_frame
    tf_hdr.word_wrap = True
    p0 = tf_hdr.paragraphs[0]
    p0.alignment = PP_ALIGN.CENTER
    r0 = p0.add_run()
    r0.text = META["college_upper"]
    r0.font.name = "Times New Roman"
    r0.font.size = Pt(23)
    r0.font.bold = True
    r0.font.color.rgb = TEXT_DARK

    for txt, sz, bd in [
        ("(An Autonomous Institution, Approved by UGC) Yamnampet, Ghatkesar,", 15.5, False),
        ("R.R. District - 501 301 · Department of", 15.5, False),
        (META["dept_upper"], 18.0, True),
    ]:
        p = tf_hdr.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_before = Pt(3)
        rn = p.add_run()
        rn.text = txt
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(sz)
        rn.font.bold = bd
        rn.font.color.rgb = TEXT_DARK

    # Thin divider
    _add_box(slide, 1.2, 2.48, 8.6, 0.025, bg=NAVY)

    tb_mid = slide.shapes.add_textbox(Inches(0.65), Inches(2.60), Inches(9.7), Inches(2.25))
    tf_mid = tb_mid.text_frame
    tf_mid.word_wrap = True
    mid_lines = [
        (seminar_label, 16.5, False, False, TEXT_DARK, 8),
        (META["title"].upper(), 17.5, True, False, NAVY, 6),
        (META["subtitle"], 12.5, True, True, RGBColor(0x32, 0x32, 0x32), 10),
        (f"{META['course']}  •  BATCH NO: {META['batch_no']}", 13.5, True, False, TEAL, 6),
        ("Submitted by", 14.0, True, False, TEXT_DARK, 2),
    ]
    for idx, (txt, sz, bd, it, col, sa) in enumerate(mid_lines):
        p = tf_mid.paragraphs[0] if idx == 0 else tf_mid.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(sa)
        rn = p.add_run()
        rn.text = txt
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(sz)
        rn.font.bold = bd
        rn.font.italic = it
        rn.font.color.rgb = col

    # Student pair rows (clean two-column centered grid)
    s1, s2 = META["students"][0], META["students"][1]
    tb_st_l = slide.shapes.add_textbox(Inches(2.3), Inches(5.05), Inches(3.2), Inches(1.05))
    tf_sl = tb_st_l.text_frame
    tf_sl.word_wrap = True
    for idx, name in enumerate([s1["name"], s2["name"]]):
        p = tf_sl.paragraphs[0] if idx == 0 else tf_sl.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(8)
        rn = p.add_run()
        rn.text = name
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(17.5)
        rn.font.bold = True
        rn.font.color.rgb = SLATE

    tb_st_r = slide.shapes.add_textbox(Inches(6.5), Inches(5.05), Inches(2.5), Inches(1.05))
    tf_sr = tb_st_r.text_frame
    tf_sr.word_wrap = True
    for idx, roll in enumerate([s1["roll"], s2["roll"]]):
        p = tf_sr.paragraphs[0] if idx == 0 else tf_sr.add_paragraph()
        p.alignment = PP_ALIGN.RIGHT
        p.space_after = Pt(8)
        rn = p.add_run()
        rn.text = roll
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(17.5)
        rn.font.bold = True
        rn.font.color.rgb = NAVY

    _add_box(slide, 0.75, 6.45, 9.5, 0.02, bg=BORDER_GRAY)

    # Bottom 3-column guide / coordinator / HOD block with 'Department of CSE' on the line below
    cols = [
        ("Project Guide", META["guide"]["name"], "Associate Professor", "Department of CSE"),
        ("Project Coordinator", META["coordinator"]["name"], "Assistant Professor", "Department of CSE"),
        ("Head of the Department", META["hod"]["name"], "Professor & HOD", "Department of CSE"),
    ]
    for ci, (role, person, desig, dept_line) in enumerate(cols):
        tb_c = slide.shapes.add_textbox(Inches(0.65 + ci * 3.25), Inches(6.54), Inches(3.15), Inches(1.65))
        tf_c = tb_c.text_frame
        tf_c.word_wrap = True
        for ri, (txt, sz, bd, col) in enumerate([
            (role, 14.5, True, TEXT_DARK),
            (person, 13.5, True, NAVY),
            (desig, 12.0, False, MUTED),
            (dept_line, 12.0, True, SLATE),
        ]):
            p = tf_c.paragraphs[0] if ri == 0 else tf_c.add_paragraph()
            p.alignment = PP_ALIGN.CENTER
            p.space_after = Pt(2.5)
            rn = p.add_run()
            rn.text = txt
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(sz)
            rn.font.bold = bd
            rn.font.color.rgb = col
    return slide


def _add_std_chrome(slide, title_text: str, page_num: int, seminar_tag: str):
    _set_bg(slide, WHITE)
    _add_box(slide, 0.0, 0.0, 11.0, 0.12, bg=NAVY)
    tb = slide.shapes.add_textbox(Inches(0.35), Inches(0.28), Inches(10.30), Inches(0.54))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    rn = p.add_run()
    rn.text = title_text
    rn.font.name = "Times New Roman"
    rn.font.size = Pt(18.0 if len(title_text) > 42 else 21.0)
    rn.font.bold = True
    rn.font.color.rgb = NAVY

    _add_box(slide, 0.60, 0.92, 9.80, 0.025, bg=TEAL)

    ft = slide.shapes.add_textbox(Inches(0.60), Inches(8.05), Inches(9.80), Inches(0.32))
    p2 = ft.text_frame.paragraphs[0]
    p2.alignment = PP_ALIGN.LEFT
    s1, s2 = META["students"][0], META["students"][1]
    r2 = p2.add_run()
    r2.text = (
        f"SNIST • Dept. of CSE • {META['course']} • Batch {META['batch_no']} • {seminar_tag}  |  "
        f"{s1['name']} ({s1['roll']}) & {s2['name']} ({s2['roll']})"
    )
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = MUTED

    pg_tb = slide.shapes.add_textbox(Inches(9.65), Inches(8.05), Inches(0.75), Inches(0.32))
    p3 = pg_tb.text_frame.paragraphs[0]
    p3.alignment = PP_ALIGN.RIGHT
    r3 = p3.add_run()
    r3.text = f"Slide {page_num}"
    r3.font.name = "Times New Roman"
    r3.font.size = Pt(9.5)
    r3.font.bold = True
    r3.font.color.rgb = NAVY


def _add_std_bullets(slide, bullets: list[str], left=0.75, top=1.20, width=9.50, height=6.45, font_size=16.0, bold_prefix=True, line_spacing=1.28, space_after=12):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for i, text in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if bold_prefix and ": " in text and not text.startswith("[") and "http" not in text.split(": ", 1)[0]:
            head, tail = text.split(": ", 1)
            r_b = p.add_run()
            r_b.text = f"• {head}:"
            r_b.font.name = "Times New Roman"
            r_b.font.size = Pt(font_size)
            r_b.font.bold = True
            r_b.font.color.rgb = NAVY
            r_t = p.add_run()
            r_t.text = f" {tail}"
            r_t.font.name = "Times New Roman"
            r_t.font.size = Pt(font_size)
            r_t.font.color.rgb = SLATE
        else:
            r = p.add_run()
            r.text = f"• {text}" if not text.startswith("[") else text
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)
            r.font.color.rgb = SLATE


def _add_thank_you_slide(prs: Presentation, page_num: int, seminar_tag: str, include_live_links: bool = False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, WHITE)
    _add_box(slide, 0.0, 0.0, 11.0, 0.14, bg=NAVY)
    _add_box(slide, 0.0, 8.36, 11.0, 0.14, bg=TEAL)

    tb = slide.shapes.add_textbox(Inches(0.9), Inches(1.85), Inches(9.2), Inches(4.9))
    tf = tb.text_frame
    tf.word_wrap = True
    s1, s2 = META["students"][0], META["students"][1]
    rows = [
        ("Thank You", 46, True, NAVY, 10),
        ("Questions & Live Demonstration Discussion" if include_live_links else "Questions & Discussion", 22, True, TEAL, 20),
        (f"{META['course']}  •  Batch {META['batch_no']}  •  {seminar_tag}", 15, True, SLATE, 10),
        (f"{s1['name']} ({s1['roll']})   •   {s2['name']} ({s2['roll']})", 16, True, NAVY, 12),
        (f"Internal Guide: {META['guide']['name']} ({META['guide']['title']})", 14.5, True, TEXT_DARK, 6),
        (f"{META['dept']}, {META['college']}", 14, False, MUTED, 14),
    ]
    if include_live_links:
        rows.append(("Live Production Console: https://www.proofsy.tech   |   GitHub: bhaskar1461/Tsunami_Major_Project_E4", 13.5, True, CRIMSON, 4))

    for i, (txt, sz, bd, col, sa) in enumerate(rows):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(sa)
        rn = p.add_run()
        rn.text = txt
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(sz)
        rn.font.bold = bd
        rn.font.color.rgb = col

    ft = slide.shapes.add_textbox(Inches(0.60), Inches(8.02), Inches(9.80), Inches(0.28))
    p_f = ft.text_frame.paragraphs[0]
    p_f.alignment = PP_ALIGN.RIGHT
    r_f = p_f.add_run()
    r_f.text = f"Slide {page_num}"
    r_f.font.name = "Times New Roman"
    r_f.font.size = Pt(9.5)
    r_f.font.bold = True
    r_f.font.color.rgb = NAVY


def build_design_ppt(out_pptx: Path) -> Path:
    """Build updated 13-slide SNIST Design Seminar Presentation (11.0 x 8.5)."""
    prs = Presentation()
    prs.slide_width = W_STD
    prs.slide_height = H_STD
    blank = prs.slide_layouts[6]

    # Slide 1
    _add_snist_cover_slide(prs, "A Major Project Design Seminar on")

    # Slide 2: Contents
    s2 = prs.slides.add_slide(blank)
    _add_std_chrome(s2, "CONTENTS", 2, "Design Seminar")
    contents = [
        "ABSTRACT",
        "INTRODUCTION & PROBLEM MOTIVATION",
        "SYSTEM ARCHITECTURE",
        "DATA FLOW DIAGRAM (LEVEL 1)",
        "USE CASE DIAGRAM",
        "CLASS DIAGRAM",
        "SEQUENCE DIAGRAM",
        "ACTIVITY DIAGRAM",
        "CONCLUSION",
        "REFERENCES",
    ]
    _add_std_bullets(s2, contents, left=1.6, top=1.45, width=7.8, height=5.9, font_size=19, bold_prefix=False, space_after=14)

    # Slide 3: Abstract
    s3 = prs.slides.add_slide(blank)
    _add_std_chrome(s3, "ABSTRACT", 3, "Design Seminar")
    _add_std_bullets(
        s3,
        [
            "Problem Context: Tsunami-generating earthquakes pose a severe threat to coastal communities worldwide, making rapid and accurate classification vital within the critical 10-minute window before waves reach nearby coasts. Traditional numerical hydrodynamic wave propagation solvers are computationally demanding, while simplistic magnitude thresholds fail to account for hypocentral depth and faulting mechanism coupling.",
            "Proposed Physics-Informed AI Framework: This project develops an end-to-end classification framework integrating over a century (1900–2024) of merged historical seismic catalogs from NOAA/NCEI and USGS ANSS ComCat (N=4,604 events). We engineer a scalar Tsunami Potential Index (TPI = 10^[1.5(Mw - 5)] · exp(-h/70) · W_mech) combining seismic potency, depth attenuation, and Aki–Richards mechanism weighting.",
            "Cost-Sensitive Explainable Triage: Incorporating leak-free inside-fold SMOTE, Isotonic probability calibration, an asymmetric 10:1 expected-loss threshold (tau* = 0.100), and TreeSHAP explainability with a [0.35, 0.65) human-in-the-loop analyst review gate delivers sub-second, highly reliable, auditable early warnings.",
        ],
        font_size=16.5,
        space_after=16,
    )

    # Slide 4: Introduction
    s4 = prs.slides.add_slide(blank)
    _add_std_chrome(s4, "INTRODUCTION", 4, "Design Seminar")
    _add_std_bullets(
        s4,
        [
            "Rapid Post-Rupture Screening Imperative: Catastrophic historical events such as the 2004 Indian Ocean tsunami and the 2011 Tohoku disaster demonstrate that tsunami hazard is determined within minutes of fault rupture, long before offshore buoys or coastal tide gauges record wave arrivals.",
            "Physical Nuance Beyond Magnitude: Not every large earthquake triggers a tsunami; vertical seafloor water displacement strongly depends on shallow focal depth (< 70 km), proximity to convergent PB2002 subduction trenches, and dip-slip/thrust faulting rather than deep intraplate (e.g., 1994 M8.2 Bolivia at 631 km depth) or strike-slip ruptures.",
            "Asymmetric Warning Economics: Missing a lethal tsunami (False Negative) incurs catastrophic loss of life, whereas a precautionary verification advisory (False Positive) has far lower cost—motivating our 10:1 cost-sensitive calibration and human-in-the-loop uncertainty gate.",
        ],
        font_size=16.5,
        space_after=16,
    )

    # Slides 5..10: 6 Crisp Architectural & UML Diagrams (zero background overlap)
    diag_slides = [
        ("SYSTEM ARCHITECTURE", "Fig - i : Five-Layer System Architecture", "fig1_architecture.png", 5),
        ("DATA FLOW DIAGRAM", "Fig - ii : Level-1 Data Flow Diagram (DFD)", "fig2_dfd.png", 6),
        ("USE CASE DIAGRAM", "Fig - iii : Operator & Analyst Use Case Diagram", "fig3_usecase.png", 7),
        ("CLASS DIAGRAM", "Fig - iv : Modular Software & Pipeline Class Diagram", "fig4_class.png", 8),
        ("SEQUENCE DIAGRAM", "Fig - v : Real-Time Scoring & Triage Sequence Diagram", "fig5_sequence.png", 9),
        ("ACTIVITY DIAGRAM", "Fig - vi : Asymmetric Cost Gate & Review Activity Diagram", "fig6_activity.png", 10),
    ]
    for title, cap, fn, pno in diag_slides:
        sl = prs.slides.add_slide(blank)
        _add_std_chrome(sl, title, pno, "Design Seminar")
        img_p = DIAGRAMS_DIR / fn
        if img_p.exists():
            _add_picture_fit(sl, img_p, 0.65, 1.12, 9.70, 6.20)
        cap_tb = sl.shapes.add_textbox(Inches(1.0), Inches(7.42), Inches(9.0), Inches(0.42))
        p_c = cap_tb.text_frame.paragraphs[0]
        p_c.alignment = PP_ALIGN.CENTER
        r_c = p_c.add_run()
        r_c.text = cap
        r_c.font.name = "Times New Roman"
        r_c.font.size = Pt(14)
        r_c.font.bold = True
        r_c.font.color.rgb = NAVY

    # Slide 11: Conclusion
    s11 = prs.slides.add_slide(blank)
    _add_std_chrome(s11, "CONCLUSION", 11, "Design Seminar")
    _add_std_bullets(
        s11,
        [
            "Physics-Informed Architecture Design: Designed a modular five-layer pipeline fusing NOAA/NCEI tsunami records and USGS ComCat earthquakes with UtIG PB2002 subduction boundaries to overcome heavy hydrodynamic latency.",
            "Three Coupled Novelties: Integrated (1) the scalar Tsunami Potential Index (TPI) capturing potency, exponential depth attenuation, and fault mechanism uplift; (2) fold-safe SMOTE with Isotonic calibration and a 10:1 Bayes cost cutoff; and (3) TreeSHAP local feature explanations with a [0.35, 0.65) human review gate.",
            "Foundation for Full Implementation: All software interfaces, UML specifications, data schemas, and model calibration boundaries defined in this design seminar directly drive our implementation and web console deployment.",
        ],
        font_size=16.5,
        space_after=16,
    )

    # Slide 12: References
    s12 = prs.slides.add_slide(blank)
    _add_std_chrome(s12, "REFERENCES", 12, "Design Seminar")
    _add_std_bullets(
        s12,
        [
            "[1] I. Ziadi, N. Essaddi, and M. Besbes, 'AI-Driven Classification of Tsunami-Generating Earthquakes: Harnessing Random Forest, SVM, and Logistic Regression for Early Detection,' IEEE JSTARS, vol. 19, pp. 8441–8447, 2026.",
            "[2] L. Breiman, 'Random forests,' Machine Learning, vol. 45, no. 1, pp. 5–32, 2001.",
            "[3] C. Cortes and V. Vapnik, 'Support-vector networks,' Machine Learning, vol. 20, no. 3, pp. 273–297, 1995.",
            "[4] S. M. Lundberg and S.-I. Lee, 'A unified approach to interpreting model predictions,' Proc. NeurIPS, pp. 4765–4774, 2017.",
            "[5] E. A. Okal, 'Seismic parameters controlling far-field tsunami amplitudes,' Pure Appl. Geophys., vol. 126, pp. 175–198, 1988.",
            "[6] C. Elkan, 'The foundations of cost-sensitive learning,' Proc. IJCAI, pp. 973–978, 2001.",
            "[7] P. Bird, 'An updated digital model of plate boundaries,' Geochem. Geophys. Geosyst., vol. 4, no. 3, 1027, 2003.",
            "[8] NOAA/NCEI Global Historical Tsunami Database & USGS ANSS Comprehensive Earthquake Catalog (ComCat).",
        ],
        font_size=14.0,
        bold_prefix=False,
        space_after=9,
    )

    # Slide 13: Thank You (Clean unclipped centered layout)
    _add_thank_you_slide(prs, 13, "Design Seminar", include_live_links=False)

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    return out_pptx


def build_implementation_ppt(out_pptx: Path) -> Path:
    """Build complete 16-slide SNIST Implementation Seminar Presentation (11.0 x 8.5)."""
    metrics, cases = load_artifacts()
    ds = metrics["dataset_summary"]
    comp = metrics["comparative_table"]
    a5 = metrics["ablation_a5_calibration"]
    a6 = metrics["ablation_a6_uncertainty_gate"]
    stat = metrics["statistical_tests"]

    prop_rf = next(r for r in comp if r["model"] == "Proposed (RF + TPI)")
    prop_svm = next(r for r in comp if r["model"] == "Proposed (SVM + TPI)")
    prop_lr = next(r for r in comp if r["model"] == "Proposed (LR + TPI)")
    b1 = next(r for r in comp if r["model"] == "B1: RF raw")
    loss_red_pct = ((b1["expected_loss"] - prop_rf["expected_loss"]) / b1["expected_loss"]) * 100.0

    prs = Presentation()
    prs.slide_width = W_STD
    prs.slide_height = H_STD
    blank = prs.slide_layouts[6]

    # Slide 1: Exact SNIST Seminar Cover Slide
    _add_snist_cover_slide(prs, "A Major Project Implementation Seminar on")

    # Slide 2: Contents (2-column structured agenda)
    s2 = prs.slides.add_slide(blank)
    _add_std_chrome(s2, "CONTENTS", 2, "Implementation Seminar")
    agenda_l = [
        "01. ABSTRACT & PROBLEM MOTIVATION",
        "02. LITERATURE GAP (ZIADI ET AL., 2026)",
        "03. DATA FUSION & PB2002 PIPELINE",
        "04. PHYSICS ENGINE (TPI) & 10 FEATURES",
        "05. SMOTE, CALIBRATION & 10:1 GATE",
        "06. FASTAPI BACKEND & REST TELEMETRY",
    ]
    agenda_r = [
        "07. LIVE CONSOLE UI & CARTOGRAPHY",
        "08. HELD-OUT TEST RESULTS & ROC/PR",
        "09. CONFUSION MATRICES & ABLATIONS",
        "10. TREESHAP & LANDMARK VALIDATION",
        "11. AUTOMATED TESTING & CLOUD DEPLOY",
        "12. CONCLUSION, FUTURE WORK & REFS",
    ]
    _add_std_bullets(s2, agenda_l, left=0.75, top=1.45, width=4.65, height=5.8, font_size=15.5, bold_prefix=False, space_after=18)
    _add_std_bullets(s2, agenda_r, left=5.65, top=1.45, width=4.65, height=5.8, font_size=15.5, bold_prefix=False, space_after=18)

    # Slide 3: Abstract & Implemented System Snapshot
    s3 = prs.slides.add_slide(blank)
    _add_std_chrome(s3, "ABSTRACT", 3, "Implementation Seminar")
    _add_std_bullets(
        s3,
        [
            f"End-to-End Implementation: Implemented and deployed an explainable, physics-informed tsunami source classifier extending Ziadi et al. (2026) across N={ds.get('total_merged_events')} merged NOAA/NCEI and USGS ComCat earthquakes (1900–2024, Mw >= 6.5; {ds.get('tsunami_positive_count')} positive, {ds.get('tsunami_positive_pct')}%).",
            "Implemented Feature & Physics Engine: Computes minimum great-circle Haversine distance to 1,129 UTIG PB2002 subduction segments plus our Tsunami Potential Index (TPI = 10^[1.5(Mw - 5)] · exp(-max(0,h)/70) · W_mech) with Aki–Richards rake angles.",
            f"Calibrated Cost-Sensitive Triage: Inside-fold SMOTE + Isotonic calibration + 10:1 cost optimization (tau*={metrics['operating_threshold']:.3f}) raises held-out RF recall from {b1['recall']:.4f} to {prop_rf['recall']:.4f} and reduces expected warning loss by {loss_red_pct:.1f}% ({b1['expected_loss']:.0f} -> {prop_rf['expected_loss']:.0f}).",
            "Live Production Deployment: Containerized in Python 3.11-slim + FastAPI + TreeSHAP, verified across 25 automated tests, and deployed live at https://www.proofsy.tech with interactive Natural Earth 1:50m cartography.",
        ],
        font_size=15.5,
        space_after=14,
    )

    # Slide 4: Base Paper Gaps & Implemented Solutions
    s4 = prs.slides.add_slide(blank)
    _add_std_chrome(s4, "MOTIVATION & RESEARCH GAPS ADDRESSED", 4, "Implementation Seminar")
    tbl4 = s4.shapes.add_table(5, 2, Inches(0.65), Inches(1.25), Inches(9.70), Inches(5.95)).table
    tbl4.columns[0].width = Inches(4.50)
    tbl4.columns[1].width = Inches(5.20)
    g_rows = [
        ("Limitation in Existing / Baseline Systems [1]", "What Our Implementation Built & Solved"),
        ("Symmetric 0.50 cutoff under 15.07% tsunami imbalance misses >52% of real tsunamis (raw RF recall 47.83%, FN=72).", "Fold-safe inside-CV SMOTE + Elkan 10:1 cost optimization (tau*=0.100) raising test recall to 89.86% (FN reduced 72 -> 14)."),
        ("Raw earthquake coordinates lack water-displacement physics and subduction proximity context.", "Engineered scalar TPI (potency × depth attenuation × mechanism uplift) + Haversine distance to 1,129 PB2002 trench steps."),
        ("SMOTE oversampling distorts posterior risk probabilities, hurting alert reliability.", "Cross-validated Isotonic calibration cutting held-out test log-loss from 0.3666 to 0.2863 without test leakage."),
        ("Black-box binary outputs lack physical auditability or uncertain-case operator routing.", "Per-request TreeSHAP feature attributions + 4-branch [0.35, 0.65) human review queue persisted atomically in FastAPI."),
    ]
    for r_i, (c0, c1) in enumerate(g_rows):
        for c_i, val in enumerate((c0, c1)):
            cell = tbl4.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r_i == 0 else (CARD_BG if r_i % 2 == 1 else SOFT_BLUE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            rn = p.add_run()
            rn.text = val
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(14 if r_i == 0 else 13.5)
            rn.font.bold = (r_i == 0 or c_i == 1)
            rn.font.color.rgb = WHITE if r_i == 0 else SLATE

    # Slide 5: Implemented Data Pipeline & Catalog Fusion
    s5 = prs.slides.add_slide(blank)
    _add_std_chrome(s5, "DATA FUSION & PB2002 PIPELINE (fetch_catalogs, preprocess)", 5, "Implementation Seminar")
    _add_std_bullets(
        s5,
        [
            f"Dual Authoritative Archives (1900–2024): Acquired {ds.get('noaa_total_records')} NOAA/NCEI tsunami entries (filtered to {ds.get('noaa_validated_eq_tsunamis')} validated earthquake-caused tsunamis, cause 1 or 3, validity >= 3) and {ds.get('usgs_raw_features')} USGS ComCat Mw >= 6.5 earthquakes.",
            f"Deterministic Cleaning & Deduplication: Dropped 45 malformed entries lacking valid hypocentral depth/magnitude and merged 5 near-duplicate records within 120 s / 25 km, producing N={ds.get('total_merged_events')} clean unique events.",
            f"Spatio-Temporal Labeling & Rakes: Positive matches (<= 120 min, <= 200 km) yielded {ds.get('tsunami_positive_count')} tsunamigenic ({ds.get('tsunami_positive_pct')}%) and {ds.get('non_tsunami_count')} non-tsunamigenic ({ds.get('non_tsunami_pct')}%) records; moment-tensor rakes decoded across {ds.get('known_mechanism_count')} catalog events ({ds.get('known_mechanism_pct')}%).",
            f"Subduction Geometry & Leak-Free Split: Extracted 1,129 convergent PB2002 SUB steps (Fraxen/Bird 2003); withheld 9 iconic landmark earthquakes BEFORE stratified 60/20/20 partitioning (Train 2,757 / Val 919 / Test 919).",
        ],
        top=1.18,
        height=6.5,
        font_size=15.0,
        space_after=14,
    )

    # Slide 6: Physics Engine & 10-Feature Vector
    s6 = prs.slides.add_slide(blank)
    _add_std_chrome(s6, "PHYSICS ENGINE: TPI FORMULA & 10-FEATURE VECTOR (tpi.py)", 6, "Implementation Seminar")
    # Equation card
    _add_box(s6, 0.70, 1.15, 9.60, 0.92, bg=SOFT_BLUE, border=NAVY)
    eq_tb = s6.shapes.add_textbox(Inches(0.85), Inches(1.22), Inches(9.30), Inches(0.80))
    p_eq = eq_tb.text_frame.paragraphs[0]
    p_eq.alignment = PP_ALIGN.CENTER
    r_eq = p_eq.add_run()
    r_eq.text = "TPI = 10^[1.5 · (Mw - 5)] · exp(-max(0, h) / 70 km) · W_mech"
    r_eq.font.name = "Times New Roman"
    r_eq.font.size = Pt(20)
    r_eq.font.bold = True
    r_eq.font.color.rgb = NAVY
    p_eq2 = eq_tb.text_frame.add_paragraph()
    p_eq2.alignment = PP_ALIGN.CENTER
    r_eq2 = p_eq2.add_run()
    r_eq2.text = f"Full-Catalog Median TPI — Tsunamigenic: {ds.get('median_tpi_positive'):.2f}   vs.   Non-Tsunamigenic Controls: {ds.get('median_tpi_negative'):.2f}"
    r_eq2.font.name = "Times New Roman"
    r_eq2.font.size = Pt(13)
    r_eq2.font.bold = True
    r_eq2.font.color.rgb = TEAL

    tbl6 = s6.shapes.add_table(7, 3, Inches(0.70), Inches(2.25), Inches(9.60), Inches(4.90)).table
    tbl6.columns[0].width = Inches(2.70)
    tbl6.columns[1].width = Inches(3.30)
    tbl6.columns[2].width = Inches(3.60)
    f_rows = [
        ("Feature / Module", "Domain Definition & Physics", "Operational / Modeling Role"),
        ("tpi", "10^[1.5(Mw-5)] · exp(-h/70) · W_mech", "#1 Global TreeSHAP driver (mean |SHAP| = 0.1465)"),
        ("magnitude (Mw)", "Pydantic bounded [4.0 .. 10.0]", "Drives seismic energy proxy across source spectrum"),
        ("depth_km (h)", "Hypocentral depth [0.0 .. 700.0] km", "Attenuates deep events (e.g., 1994 Bolivia 631 km)"),
        ("dist_to_subduction_km", "Min Haversine distance to 1,129 PB2002 SUB steps", "Identifies convergent oceanic trench proximity"),
        ("latitude, longitude", "WGS84 epicenter [-90..90], [-180..180]", "Captures regional trench geometry & coastal basins"),
        ("mech_thrust / normal / strike_slip / unknown", "Aki–Richards rake weights: 1.0 / 0.6 / 0.2 / 0.5", "Models vertical seafloor uplift efficiency"),
    ]
    for r_i, row in enumerate(f_rows):
        for c_i, val in enumerate(row):
            cell = tbl6.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r_i == 0 else (CARD_BG if r_i % 2 == 1 else WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            rn = p.add_run()
            rn.text = val
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(12.5 if r_i == 0 else 12)
            rn.font.bold = (r_i == 0 or c_i == 0)
            rn.font.color.rgb = WHITE if r_i == 0 else (NAVY if c_i == 0 else SLATE)

    # Slide 7: Training, Calibration & 4-Branch Decision Gate
    s7 = prs.slides.add_slide(blank)
    _add_std_chrome(s7, "TRAINING, CALIBRATION & 4-BRANCH TRIAGE GATE", 7, "Implementation Seminar")
    _add_std_bullets(
        s7,
        [
            "Leak-Free Cross-Validation & Oversampling: 5-fold Stratified GridSearchCV wraps StandardScaler + SMOTE inside imblearn Pipelines so synthetic minority samples never touch validation or held-out test partitions.",
            f"Probability Calibration Selection (Ablation A5): Non-parametric Isotonic regression outperformed Platt Sigmoid on validation log-loss (0.2958 vs. 0.3030), cutting uncalibrated RF test log-loss from {a5[0]['test_logloss']:.4f} to {a5[1]['test_logloss']:.4f}.",
            f"Elkan 10:1 Cost Thresholding: Under operational cost ratio L = 10·FN + 1·FP, theoretical threshold is 1/(1+10)=0.0909; empirical validation locks tau*={metrics['operating_threshold']:.3f}.",
        ],
        top=1.15,
        height=2.85,
        font_size=14.0,
        space_after=10,
    )
    tbl7 = s7.shapes.add_table(5, 3, Inches(0.70), Inches(4.15), Inches(9.60), Inches(3.20)).table
    tbl7.columns[0].width = Inches(2.25)
    tbl7.columns[1].width = Inches(2.55)
    tbl7.columns[2].width = Inches(4.80)
    gate_rows = [
        ("Decision Tier", "Calibrated Trigger Condition", "Automated System & Analyst Action"),
        ("HIGH_ALERT", "P >= 0.65", "Auto-broadcast tsunami warning advisory immediately (high confidence)."),
        ("ESCALATE_REVIEW", "0.35 <= P < 0.65 and TPI >= 200", "Margin-band risk paired with high physical TPI — urgent analyst escalation."),
        ("REVIEW_QUEUE", "0.35 <= P < 0.65 (TPI<200) or 0.100 <= P < 0.35", "Routed atomically to Duty Analyst Queue with TreeSHAP feature drivers."),
        ("STAND_DOWN", "P < 0.100 (below 10:1 cutoff)", "Log telemetry event and archive without siren alarm."),
    ]
    for r_i, row in enumerate(gate_rows):
        for c_i, val in enumerate(row):
            cell = tbl7.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r_i == 0 else (SOFT_AMBER if "ESCALATE" in row[0] else (CARD_BG if r_i % 2 == 1 else WHITE))
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            rn = p.add_run()
            rn.text = val
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(12.5)
            rn.font.bold = (r_i == 0 or c_i == 0)
            rn.font.color.rgb = WHITE if r_i == 0 else (CRIMSON if row[0] == "HIGH_ALERT" and c_i == 0 else (TEAL if row[0] == "STAND_DOWN" and c_i == 0 else SLATE))

    # Slide 8: Backend Implementation + Runtime Sequence Diagram
    s8 = prs.slides.add_slide(blank)
    _add_std_chrome(s8, "FASTAPI BACKEND & RUNTIME SEQUENCE (server.py, inference.py)", 8, "Implementation Seminar")
    tbl8 = s8.shapes.add_table(6, 2, Inches(0.60), Inches(1.15), Inches(5.30), Inches(5.90)).table
    tbl8.columns[0].width = Inches(2.05)
    tbl8.columns[1].width = Inches(3.25)
    api_rows = [
        ("Endpoint", "Implemented Engineering Role"),
        ("POST /api/predict", "Pydantic v2 HTTP 422 bounds, single-thread n_jobs=1 RF scoring, TPI, TreeSHAP & ring-buffer log."),
        ("POST /api/sensitivity", "8-depth [10..300 km] × 4-mechanism counterfactual sweep for live analyst slider tests."),
        ("GET /api/system-status", "Model readiness, calibration mode, tau*=0.100, gate [0.35, 0.65], 1,129 PB2002 segments."),
        ("GET /api/live-usgs", "Real-time USGS M6.0+ ComCat stream with deterministic 3.0 s offline cache failover."),
        ("GET /api/audit-log & /review-queue", "Thread-safe 50-slot latency ring buffer + RLock & atomic os.replace() JSON persistence."),
    ]
    for r_i, (c0, c1) in enumerate(api_rows):
        for c_i, val in enumerate((c0, c1)):
            cell = tbl8.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r_i == 0 else (CARD_BG if r_i % 2 == 1 else SOFT_BLUE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            rn = p.add_run()
            rn.text = val
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(12 if r_i == 0 else 11.5)
            rn.font.bold = (r_i == 0 or c_i == 0)
            rn.font.color.rgb = WHITE if r_i == 0 else (NAVY if c_i == 0 else SLATE)

    seq_p = DIAGRAMS_DIR / "fig5_sequence.png"
    if seq_p.exists():
        _add_picture_fit(s8, seq_p, 6.00, 1.25, 4.45, 5.75)

    # Slide 9: Live Web Telemetry Console Screenshot + UI Features
    s9 = prs.slides.add_slide(blank)
    _add_std_chrome(s9, "IMPLEMENTED CONSOLE & MAP UI (https://www.proofsy.tech)", 9, "Implementation Seminar")
    if LIVE_UI_SCREENSHOT.exists():
        _add_picture_fit(s9, LIVE_UI_SCREENSHOT, 0.60, 1.10, 9.80, 5.45)
    _add_std_bullets(
        s9,
        [
            "Cartography & Readability: Embeds Web Mercator Natural Earth 1:50m landmasses, 1:110m country boundaries, and 1,129 PB2002 subduction zones with decoded 39-plate names, plain-English TPI tiers (potency, depth retention %, uplift weight), and a built-in '? HOW TO READ' glossary.",
            "Zero-Reload Operational Views: 5 segmented hardware tabs — Scoring Telemetry, 9-Case Landmark Archive, Thread-Safe Analyst Queue, 300-DPI Benchmarks & Ablations, and Real-Time Audit Log — built with zero external build tools.",
        ],
        left=0.65,
        top=6.62,
        width=9.70,
        height=1.35,
        font_size=12.0,
        space_after=4,
        line_spacing=1.15,
    )

    # Slide 10: Held-Out Test Comparison Table + ROC/PR Curves
    s10 = prs.slides.add_slide(blank)
    _add_std_chrome(s10, "HELD-OUT TEST RESULTS & CURVES (n = 919)", 10, "Implementation Seminar")
    tbl10 = s10.shapes.add_table(len(comp) + 1, 8, Inches(0.60), Inches(1.12), Inches(9.80), Inches(2.90)).table
    widths10 = [2.60, 0.85, 0.90, 0.90, 0.95, 0.95, 1.20, 1.45]
    for ci, w in enumerate(widths10):
        tbl10.columns[ci].width = Inches(w)
    hdr10 = ["Configuration", "Tau", "Acc", "Prec", "Recall", "F2", "PR-AUC", "10:1 Loss"]
    for ci, h in enumerate(hdr10):
        cell = tbl10.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        rn = p.add_run()
        rn.text = h
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(11.5)
        rn.font.bold = True
        rn.font.color.rgb = WHITE

    for ri, r in enumerate(comp, start=1):
        is_prop = "Proposed (RF" in r["model"]
        vals = [r["model"], f"{r['threshold']:.3f}", f"{r['accuracy']:.3f}", f"{r['precision']:.3f}", f"{r['recall']:.3f}", f"{r['f2']:.3f}", f"{r['pr_auc']:.3f}", f"{r['expected_loss']:.0f}"]
        for ci, v in enumerate(vals):
            cell = tbl10.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = SOFT_TEAL if is_prop else (CARD_BG if ri % 2 == 1 else WHITE)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            rn = p.add_run()
            rn.text = v
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(11)
            rn.font.bold = is_prop
            rn.font.color.rgb = NAVY if is_prop else SLATE

    roc_p = PLOTS_DIR / "fig_roc_pr_curves.png"
    if roc_p.exists():
        _add_picture_fit(s10, roc_p, 0.70, 4.18, 9.60, 3.60)

    # Slide 11: Confusion Matrices & Ablation Suite
    s11 = prs.slides.add_slide(blank)
    _add_std_chrome(s11, "CONFUSION MATRICES & ABLATION SUITE (A1–A6)", 11, "Implementation Seminar")
    cm_p = PLOTS_DIR / "fig_confusion_matrices.png"
    if cm_p.exists():
        _add_picture_fit(s11, cm_p, 0.65, 1.10, 9.70, 2.35)
    tpi_ab_p = PLOTS_DIR / "fig_tpi_ablation.png"
    cf_p = PLOTS_DIR / "fig_cost_frontier.png"
    if tpi_ab_p.exists():
        _add_picture_fit(s11, tpi_ab_p, 0.65, 3.60, 4.75, 2.45)
    if cf_p.exists():
        _add_picture_fit(s11, cf_p, 5.60, 3.60, 4.75, 2.45)

    r5 = stat["repeated_5_splits"]
    mc1 = stat["mcnemar_proposed_vs_b1_raw"]
    _add_std_bullets(
        s11,
        [
            f"Test Error Reduction: Proposed RF+TPI achieves TP={prop_rf['tp']}, FN={prop_rf['fn']}, TN={prop_rf['tn']}, FP={prop_rf['fp']} — recovering 58 historical tsunamis missed by raw B1 (FN=72 -> 14).",
            f"Statistical Robustness & Gate Impact: 5-split Wilcoxon recall p={r5['wilcoxon_recall_p']:.5f}; McNemar chi^2={mc1['statistic']:.1f} (p < 10^-6 vs. B1). Default [0.35, 0.65) gate routes {a6[1]['review_queue_pct']}% of triggers while absorbing {a6[1]['error_absorption_pct']}% of baseline errors.",
        ],
        left=0.65,
        top=6.25,
        width=9.70,
        height=1.50,
        font_size=12.5,
        space_after=5,
        line_spacing=1.18,
    )

    # Slide 12: TreeSHAP & Landmark Validation (n=9)
    s12 = prs.slides.add_slide(blank)
    _add_std_chrome(s12, "TREESHAP EXPLAINABILITY & LANDMARK VALIDATION (n = 9)", 12, "Implementation Seminar")
    shap_p = PLOTS_DIR / "fig_shap_summary.png"
    cs_p = PLOTS_DIR / "fig_landmark_case_studies.png"
    if shap_p.exists():
        _add_picture_fit(s12, shap_p, 0.60, 1.15, 4.75, 3.55)
    if cs_p.exists():
        _add_picture_fit(s12, cs_p, 5.55, 1.15, 4.85, 3.55)

    # Compact landmark highlights table below
    tbl12 = s12.shapes.add_table(6, 5, Inches(0.65), Inches(4.85), Inches(9.70), Inches(2.90)).table
    for ci, w in enumerate([3.10, 1.25, 1.65, 1.25, 2.45]):
        tbl12.columns[ci].width = Inches(w)
    lm_hdr = ["Withheld Landmark Event", "Mw / Depth", "Computed TPI", "Calibrated P", "Action Tier (True Tsunami)"]
    for ci, h in enumerate(lm_hdr):
        cell = tbl12.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        rn = cell.text_frame.paragraphs[0].add_run()
        rn.text = h
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(11)
        rn.font.bold = True
        rn.font.color.rgb = WHITE

    key_keys = ["2004_sumatra", "2011_tohoku", "2010_maule", "1994_bolivia", "2015_hindu_kush"]
    sel_cases = [next(c for c in cases if c["landmark_key"] == k) for k in key_keys]
    for ri, c in enumerate(sel_cases, start=1):
        true_lbl = "Yes" if c["historical_tsunami"] == 1 else "No (Control)"
        row_v = [c["landmark_name"], f"M{c['magnitude']:.1f} / {c['depth_km']:.0f}km", f"{c['tpi']:,.1f}", f"{c['calibrated_probability']:.4f}", f"{c['action_tier']} ({true_lbl})"]
        for ci, v in enumerate(row_v):
            cell = tbl12.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = SOFT_TEAL if c["historical_tsunami"] == 1 else CARD_BG
            rn = cell.text_frame.paragraphs[0].add_run()
            rn.text = v
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(11)
            rn.font.bold = (ci in (0, 4))
            rn.font.color.rgb = SLATE

    # Slide 13: Testing & Production Cloud Deployment
    s13 = prs.slides.add_slide(blank)
    _add_std_chrome(s13, "SOFTWARE TESTING & CLOUD DEPLOYMENT (25 / 25 PASSED)", 13, "Implementation Seminar")
    tbl13 = s13.shapes.add_table(6, 3, Inches(0.65), Inches(1.20), Inches(9.70), Inches(4.45)).table
    for ci, w in enumerate([2.80, 4.70, 2.20]):
        tbl13.columns[ci].width = Inches(w)
    test_rows = [
        ("Verification Suite", "Automated Test Coverage (tests/test_pipeline.py)", "Measured Outcome"),
        ("Physics & Rake Integrity", "TPI monotonicity across depth/magnitude + Aki–Richards boundaries + 231 km depth check.", "3 / 3 PASSED"),
        ("API Schema & Strict Bounds", "11 Pydantic v2 HTTP 422 checks (depth, Mw, lat, lon, rake, bool type safety) + telemetry.", "12 / 12 PASSED"),
        ("Sensitivity, Audit & Offline", "/api/sensitivity (8x4), /api/system-status, 50-slot /api/audit-log, 3s USGS failover.", "3 / 3 PASSED"),
        ("Concurrency & Cloud Specs", "8-thread parallel review-queue integrity + VERCEL=1 /tmp fallback + pinned runtime deps.", "4 / 4 PASSED"),
        ("Docs & Identity Audit", "Exact guide name ('Dr. Devarapu Sreenivasrao') & student roll enforcement across all outputs.", "100% ENFORCED"),
    ]
    for r_i, row in enumerate(test_rows):
        for c_i, val in enumerate(row):
            cell = tbl13.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r_i == 0 else (CARD_BG if r_i % 2 == 1 else WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c_i == 2 else PP_ALIGN.LEFT
            rn = p.add_run()
            rn.text = val
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(12.5)
            rn.font.bold = (r_i == 0 or c_i != 1)
            rn.font.color.rgb = WHITE if r_i == 0 else (TEAL if c_i == 2 else (NAVY if c_i == 0 else SLATE))

    _add_std_bullets(
        s13,
        [
            "Production Container Deployment: Packaged with Dockerfile.vercel (Python 3.11-slim), in-memory n_jobs=1 RF leaf acceleration, and custom domain routing at https://www.proofsy.tech (HTTP 308 apex canonicalization from proofsy.tech; sub-200 ms end-to-end live latency including TreeSHAP).",
        ],
        left=0.70,
        top=5.90,
        width=9.60,
        height=1.70,
        font_size=14.0,
    )

    # Slide 14: Conclusion & Future Scope
    s14 = prs.slides.add_slide(blank)
    _add_std_chrome(s14, "CONCLUSION & FUTURE ENHANCEMENTS", 14, "Implementation Seminar")
    _add_std_bullets(
        s14,
        [
            f"Safety-First Early Warning Implementation: Coupling Okal's TPI excitation physics with fold-safe SMOTE, Isotonic calibration, Elkan 10:1 thresholding (tau*=0.100), and TreeSHAP review triage elevates held-out tsunami recall from {b1['recall']:.4f} to {prop_rf['recall']:.4f} while lowering expected warning loss by {loss_red_pct:.1f}%.",
            "Production Operational Readiness: Validated on 9 withheld landmark historical events and deployed publicly via FastAPI container runtime with sub-200 ms live scoring, interactive PB2002 trench cartography, counterfactual sensitivity sweeps, and atomic queue persistence.",
            "Observed Limitations: Archival USGS moment-tensor availability covers 13.9% of pre-2024 historical M>=6.5 events; point-source scalars omit finite-fault slip complexity and nearshore bathymetry amplification (causing conservative HIGH_ALERT warnings on rare M8.6 oceanic strike-slip earthquakes like 2012 Wharton Basin).",
            "Future Scope: Integrate real-time Global CMT W-phase moment tensors, finite-fault slip distributions, and continental shelf bathymetry run-up regression.",
        ],
        font_size=15.0,
        space_after=14,
    )

    # Slide 15: References
    s15 = prs.slides.add_slide(blank)
    _add_std_chrome(s15, "REFERENCES", 15, "Implementation Seminar")
    _add_std_bullets(
        s15,
        [
            "[1] I. Ziadi, N. Essaddi, and M. Besbes, 'AI-Driven Classification of Tsunami-Generating Earthquakes: Harnessing Random Forest, SVM, and Logistic Regression for Early Detection,' IEEE JSTARS, vol. 19, pp. 8441–8447, 2026.",
            "[2] L. Breiman, 'Random forests,' Machine Learning, vol. 45, no. 1, pp. 5–32, 2001.",
            "[3] C. Cortes and V. Vapnik, 'Support-vector networks,' Machine Learning, vol. 20, no. 3, pp. 273–297, 1995.",
            "[4] S. M. Lundberg and S.-I. Lee, 'A unified approach to interpreting model predictions,' Proc. NeurIPS, pp. 4765–4774, 2017.",
            "[5] E. A. Okal, 'Seismic parameters controlling far-field tsunami amplitudes,' Pure Appl. Geophys., vol. 126, pp. 175–198, 1988.",
            "[6] N. V. Chawla et al., 'SMOTE: Synthetic minority over-sampling technique,' J. Artif. Intell. Res., vol. 16, pp. 321–357, 2002.",
            "[7] C. Elkan, 'The foundations of cost-sensitive learning,' Proc. IJCAI, pp. 973–978, 2001.",
            "[8] A. Niculescu-Mizil and R. Caruana, 'Predicting good probabilities with supervised learning,' Proc. ICML, pp. 625–632, 2005.",
            "[9] P. Bird, 'An updated digital model of plate boundaries (PB2002),' Geochem. Geophys. Geosyst., vol. 4, no. 3, 2003.",
            "[10] NOAA/NCEI Global Historical Tsunami Database; USGS ANSS ComCat; Natural Earth 1:50m Vector Data; FastAPI.",
        ],
        font_size=13.0,
        bold_prefix=False,
        space_after=7,
        line_spacing=1.18,
    )

    # Slide 16: Thank You
    _add_thank_you_slide(prs, 16, "Implementation Seminar", include_live_links=True)

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    return out_pptx


def _add_chrome_169(slide, title_text: str, page_num: int):
    _set_bg(slide, RGBColor(0xF8, 0xFA, 0xFC))
    hdr = slide.shapes.add_textbox(Inches(0.55), Inches(0.32), Inches(12.2), Inches(0.62))
    p = hdr.text_frame.paragraphs[0]
    r = p.add_run()
    r.text = title_text
    r.font.name = "Times New Roman"
    r.font.size = Pt(24)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)

    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.05), Inches(12.2), Inches(0.32))
    p2 = ft.text_frame.paragraphs[0]
    s1, s2 = META["students"][0], META["students"][1]
    r2 = p2.add_run()
    r2.text = f"SNIST • Dept. of CSE • {META['course']} • Batch {META['batch_no']} ({s1['name']} & {s2['name']})                    Slide {page_num}"
    r2.font.name = "Calibri"
    r2.font.size = Pt(10.5)
    r2.font.color.rgb = MUTED


def build_final_ppt(out_pptx: Path) -> Path:
    """Build 16:9 Final Defense Presentation."""
    metrics, _ = load_artifacts()
    ds = metrics["dataset_summary"]
    comp = metrics["comparative_table"]
    stat = metrics["statistical_tests"]
    prop_rf = next(r for r in comp if r["model"] == "Proposed (RF + TPI)")
    b1 = next(r for r in comp if r["model"] == "B1: RF raw")

    prs = Presentation()
    prs.slide_width = W_169
    prs.slide_height = H_169
    blank = prs.slide_layouts[6]

    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, RGBColor(0xF8, 0xFA, 0xFC))
    if LOGO_PATH.exists():
        _add_picture_fit(s1, LOGO_PATH, 5.5, 0.35, 2.3, 0.95)
    tb = s1.shapes.add_textbox(Inches(0.7), Inches(1.4), Inches(11.9), Inches(5.7))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = [
        (f"{META['college']}\n{META['dept']}\n{META['course']}  •  BATCH {META['batch_no']} FINAL DEFENSE", 16, True, SLATE),
        (f"\n{META['title']}", 26, True, RGBColor(0x1B, 0x36, 0x5D)),
        (f"{META['subtitle']}\n", 15, False, TEAL),
        (f"Students: {META['students'][0]['name']} ({META['students'][0]['roll']})   |   {META['students'][1]['name']} ({META['students'][1]['roll']})", 15, True, SLATE),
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

    # Compact slides 2..17
    s2 = prs.slides.add_slide(blank)
    _add_chrome_169(s2, "Presentation Contents", 2)
    _add_std_bullets(
        s2,
        [
            "Introduction, Motivation & Problem Statement",
            "Literature Survey & Gaps Identified (Ziadi et al., IEEE JSTARS 2026)",
            "Proposed Novelties: TPI, 10:1 Cost-Sensitive Thresholding & TreeSHAP Review Queue",
            "System Architecture & Engineering UML/DFD Diagrams",
            f"Merged Dataset Construction ({ds.get('total_merged_events')} NOAA/NCEI + USGS ComCat Events)",
            "Comparative Experimental Results, Confusion Matrices & ROC/PR Curves",
            "Ablations (A1–A6), Statistical Tests & Historical Case Studies",
            "Live FastAPI Console Demo (https://www.proofsy.tech), Automated Tests & Conclusion",
        ],
        left=0.65,
        top=1.15,
        width=12.0,
        height=5.5,
        font_size=17,
        bold_prefix=False,
    )

    s3 = prs.slides.add_slide(blank)
    _add_chrome_169(s3, "Problem Statement & Three Proposed Novelties", 3)
    _add_std_bullets(
        s3,
        [
            "Problem: Rapidly classify submarine earthquakes (Mw >= 6.5) as tsunamigenic within seconds before wave propagation solvers finish, minimizing missed tsunamis above false alarms.",
            "Novelty 1 — Tsunami Potential Index (TPI): TPI = 10^[1.5(Mw - 5)] · exp(-h/70) · W_mech encoding moment potency, focal depth attenuation, and faulting mechanism weights.",
            f"Novelty 2 — Cost-Sensitive Calibration: Post-hoc Isotonic calibration + 10:1 FN:FP expected-loss threshold optimization (tau* = {metrics['operating_threshold']:.3f}).",
            "Novelty 3 — TreeSHAP & Human-in-the-Loop Triage: Every alert carries ranked physical feature attributions; uncertain events ([0.35, 0.65)) route to an analyst review queue.",
        ],
        left=0.65,
        top=1.15,
        width=12.0,
        height=5.5,
        font_size=16,
    )

    for title, fn, pno in [
        ("System Architecture (5 Cooperating Layers)", "fig1_architecture.png", 4),
        ("Data Flow Diagram (Level 1)", "fig2_dfd.png", 5),
        ("Use Case Diagram", "fig3_usecase.png", 6),
        ("Class Diagram", "fig4_class.png", 7),
        ("Sequence Diagram", "fig5_sequence.png", 8),
        ("Activity Diagram (Cost Gate & HITL Review)", "fig6_activity.png", 9),
    ]:
        sl = prs.slides.add_slide(blank)
        _add_chrome_169(sl, title, pno)
        p_img = DIAGRAMS_DIR / fn
        if p_img.exists():
            _add_picture_fit(sl, p_img, 0.6, 1.08, 12.1, 5.75)

    s10 = prs.slides.add_slide(blank)
    _add_chrome_169(s10, "Experimental Results — Test Partition Comparison", 10)
    rows_t = [["Configuration", "Thr", "Acc", "Prec", "Recall", "F2", "ROC-AUC", "PR-AUC", "Exp. Loss"]]
    for r in comp:
        rows_t.append([r["model"], f"{r['threshold']:.3f}", f"{r['accuracy']:.3f}", f"{r['precision']:.3f}", f"{r['recall']:.3f}", f"{r['f2']:.3f}", f"{r['roc_auc']:.3f}", f"{r['pr_auc']:.3f}", f"{r['expected_loss']:.0f}"])
    tbl = s10.shapes.add_table(len(rows_t), 9, Inches(0.55), Inches(1.2), Inches(12.2), Inches(3.8)).table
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
    _add_std_bullets(
        s10,
        [
            f"Dataset: {ds.get('total_merged_events')} fused NOAA+USGS events ({ds.get('tsunami_positive_count')} positive), {metrics['split_sizes']['withheld_landmarks']} landmark earthquakes withheld.",
            f"Proposed RF+TPI increases tsunami recall from {b1['recall']:.3f} (Raw RF) to {prop_rf['recall']:.3f} and slashes 10:1 expected loss from {b1['expected_loss']:.0f} to {prop_rf['expected_loss']:.0f}.",
            f"Statistical significance across 5 stratified splits: Wilcoxon recall p={stat['repeated_5_splits']['wilcoxon_recall_p']}, expected-loss p={stat['repeated_5_splits']['wilcoxon_loss_p']}.",
        ],
        left=0.6,
        top=5.15,
        width=12.1,
        height=1.7,
        font_size=13.5,
        bold_prefix=True,
        space_after=6,
    )

    for title, fn, pno in [
        ("ROC & Precision-Recall Performance", "fig_roc_pr_curves.png", 11),
        ("Confusion Matrix Comparison (Missed Tsunamis vs. False Alarms)", "fig_confusion_matrices.png", 12),
        ("Ablation A1 — Impact of Physics-Informed TPI", "fig_tpi_ablation.png", 13),
        ("Ablation A4 — Cost Ratio Recall/Precision Frontier", "fig_cost_frontier.png", 14),
        ("Global TreeSHAP Attribution Ranking", "fig_shap_summary.png", 15),
        ("Withheld Historical Case Studies & Verification", "fig_landmark_case_studies.png", 16),
    ]:
        sl = prs.slides.add_slide(blank)
        _add_chrome_169(sl, title, pno)
        p_img = PLOTS_DIR / fn
        if p_img.exists():
            _add_picture_fit(sl, p_img, 0.6, 1.08, 12.1, 5.75)

    s17 = prs.slides.add_slide(blank)
    _add_chrome_169(s17, "Conclusion, Live Demo Stack & References", 17)
    _add_std_bullets(
        s17,
        [
            "Validated end-to-end ML + physics TPI + 10:1 cost optimization + TreeSHAP review console live at https://www.proofsy.tech via FastAPI & 25/25 pytest.",
            "Base Paper Reference: I. Ziadi, N. Essaddi, and M. Besbes, IEEE JSTARS, Vol. 19, pp. 8441–8447, 2026.",
            "Key Physics & ML Foundations: Okal (1988), Elkan (2001), Chawla et al. SMOTE (2002), Lundberg & Lee SHAP (2017), Bird PB2002 (2003).",
            f"Thank You — Questions? | {META['students'][0]['name']} ({META['students'][0]['roll']}) & {META['students'][1]['name']} ({META['students'][1]['roll']}) | Guide: {META['guide']['name']}",
        ],
        left=0.65,
        top=1.15,
        width=12.0,
        height=5.5,
        font_size=16,
    )

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    return out_pptx


def export_pptx_to_pdf(pptx_path: Path, pdf_path: Path) -> bool:
    """Convert .pptx -> .pdf using Microsoft PowerPoint COM automation on Windows."""
    ps_script = (
        f"$ppt = New-Object -ComObject PowerPoint.Application; "
        f"try {{ "
        f"$pres = $ppt.Presentations.Open('{pptx_path.resolve()}', $true, $false, $false); "
        f"$pres.SaveAs('{pdf_path.resolve()}', 32); "
        f"$pres.Close(); "
        f"}} finally {{ $ppt.Quit() }}"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
    return res.returncode == 0 and pdf_path.exists()


def generate_all() -> dict[str, Path]:
    design_pptx = build_design_ppt(DOCS_DIR / "E4_Design_Presentation.pptx")
    impl_pptx = build_implementation_ppt(DOCS_DIR / "E4_Implementation_Presentation.pptx")
    final_pptx = build_final_ppt(DOCS_DIR / "E4_Final_Defense_Presentation.pptx")

    design_pdf = DOCS_DIR / "E4_Design_Presentation.pdf"
    impl_pdf = DOCS_DIR / "E4_Implementation_Presentation.pdf"
    export_pptx_to_pdf(design_pptx, design_pdf)
    export_pptx_to_pdf(impl_pptx, impl_pdf)

    # Also mirror clean copies to Desktop\powerlifting logo where previous Design PPT lived
    pl_dir = DOCS_DIR.parent.parent / "powerlifting logo"
    if pl_dir.exists():
        shutil.copy2(design_pptx, pl_dir / "E4 - Design Presentation.pptx")
        if design_pdf.exists():
            shutil.copy2(design_pdf, pl_dir / "E4 - Design Presentation.pdf")
        shutil.copy2(impl_pptx, pl_dir / "E4 - Implementation Presentation.pptx")
        if impl_pdf.exists():
            shutil.copy2(impl_pdf, pl_dir / "E4 - Implementation Presentation.pdf")

    print(
        f"Generated PPTs -> Design: {design_pptx.name} (+PDF={design_pdf.exists()}), "
        f"Implementation: {impl_pptx.name} (+PDF={impl_pdf.exists()}), Final: {final_pptx.name}"
    )
    return {
        "design_pptx": design_pptx,
        "design_pdf": design_pdf,
        "implementation_pptx": impl_pptx,
        "implementation_pdf": impl_pdf,
        "final_pptx": final_pptx,
    }


if __name__ == "__main__":
    generate_all()
