"""
Generate the EXACT 4-Page SNIST Abstract & PO/PSO/Nature/Domain Evaluation Packet
matching `SNIST_Helpdesk_Internship_Abstract_4Pages` & `23311A05Z5,23311A05T9.pdf`:
  - Page 1 (unnumbered): Abstract (centered title + 4 justified paragraphs)
  - Page 2 (page number '15'): 3) Correlation with POs/PSOs (Table 1 + H/M/L legend + 15-col matrix w/ SNIST logo + signatures)
  - Page 3 (page number '16'): 4) Domain & Nature of Project (Table 2 Nature of Project + signatures + Table 3 intro line)
  - Page 4 (page number '17'): Table 3 Domain of Project + signatures
"""

from __future__ import annotations

import os
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from docs.generators.snist_common import DOCS_DIR, LOGO_PATH, META, load_artifacts

PAGE_WIDTH, PAGE_HEIGHT = A4


class FourPageAbstractCanvas(canvas.Canvas):
    """Exact page numbering matching SNIST reference 4-page abstract packet: -, 15, 16, 17."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        pno = self._pageNumber
        if pno == 1:
            return
        elif pno == 2:
            text = "15"
        elif pno == 3:
            text = "16"
        elif pno == 4:
            text = "17"
        else:
            text = str(pno)
        self.saveState()
        self.setFont("Times-Roman", 11)
        self.drawCentredString(PAGE_WIDTH / 2.0, 45, text)
        self.restoreState()


def get_abstract_paragraphs() -> list[str]:
    metrics, _ = load_artifacts()
    ds = metrics.get("dataset_summary", {})
    n_total = ds.get("total_merged_events", "the fused multi-decade")
    n_pos = ds.get("tsunami_positive_count", "validated")
    prop_rf = next((r for r in metrics["comparative_table"] if r["model"] == "Proposed (RF + TPI)"), None)
    b1 = next((r for r in metrics["comparative_table"] if r["model"] == "B1: RF raw"), None)

    p1 = (
        f"This report presents a comprehensive technical account of the Major Project (9E888) on "
        f"\"{META['title']}\", carried out by Batch {META['batch_no']} within the {META['dept']} at "
        f"{META['college']} (SNIST). Tsunami-generating earthquakes pose a devastating threat to coastal communities "
        f"worldwide, making rapid and accurate source-side earthquake classification within the first critical minutes "
        f"essential for effective early warning systems. Traditional warning screening relies on coarse empirical magnitude "
        f"and depth rules or computationally expensive hydrodynamic wave propagation solvers, creating an operational gap "
        f"that this project bridges by comparing Random Forest, Support Vector Machine (RBF SVM), and Logistic Regression "
        f"classifiers over {n_total} historical earthquakes fused from the NOAA/NCEI Global Historical Tsunami Database "
        f"and the USGS ANSS Comprehensive Earthquake Catalog (1900–2024, yielding {n_pos} confirmed tsunamigenic sources)."
    )
    p2 = (
        "Beyond raw hypocentral parameters (magnitude, focal depth, latitude, longitude), the system introduces two engineered "
        "physical descriptors: the exact Haversine distance to the nearest Fraxen PB2002 tectonic subduction zone boundary and "
        "a novel physically-motivated Tsunami Potential Index (TPI = 10^[1.5(Mw - 5)] * exp(-h/70) * W_mech). The TPI term "
        "explicitly couples seismic moment potency, smooth exponential focal-depth water-column attenuation, and faulting-mechanism "
        "weights derived from USGS moment-tensor and focal-mechanism rake angles (1.0 for thrust/reverse, 0.6 for normal, 0.2 for "
        "strike-slip, and 0.5 for unknown). To preserve leak-free evaluation under severe tsunami class imbalance, catalog records "
        "missing depth or magnitude are excluded per policy, one-to-many matches are deduplicated, numeric features are standardized "
        "per fold, and Synthetic Minority Over-sampling (SMOTE) is executed strictly inside cross-validation training folds."
    )
    if prop_rf and b1:
        perf_clause = (
            f"across stratified held-out test evaluations, raising tsunami-detection recall from {b1['recall']:.3f} (Raw RF baseline) "
            f"to {prop_rf['recall']:.3f} (ROC-AUC {prop_rf['roc_auc']:.3f}, PR-AUC {prop_rf['pr_auc']:.3f}) while reducing asymmetric "
            f"expected decision loss from {b1['expected_loss']:.0f} to {prop_rf['expected_loss']:.0f}"
        )
    else:
        perf_clause = (
            "across stratified held-out test evaluations, improving tsunami-detection sensitivity and reducing expected warning loss"
        )
    p3 = (
        "Because missing a destructive tsunami carries catastrophic human cost compared with a precautionary false alarm, the "
        "framework replaces default 0.5 probability cutoffs with cross-validated probability calibration (Platt sigmoid vs. "
        "isotonic regression selected by log-loss) and threshold optimization under a 10:1 false-negative to false-positive cost "
        f"matrix {perf_clause}. A six-part experimental ablation program (A1–A6) and paired McNemar and Wilcoxon significance tests "
        "isolate the contributions of TPI, mechanism weights, depth decay scale, cost ratios, calibration, and uncertainty-band routing. "
        "Furthermore, TreeSHAP feature attributions and a three-tier Human-in-the-Loop Uncertainty Gate (High Alert, Analyst Review "
        "Queue, Stand Down) ensure that duty seismologists receive auditable physical explanations within an interactive FastAPI console."
    )
    p4 = (
        "Through end-to-end engineering, historical validation on withheld landmark earthquakes (including the 2004 Sumatra–Andaman, "
        "2011 Tohoku, 2010 Maule, 2021 Kermadec, 2015 Hindu Kush, 1994 deep Bolivia, and 2010 Haiti strike-slip events), and strict "
        "software verification via automated pytest suites and UML/DFD architectural specifications, the proposed system demonstrates "
        "sub-second operational tsunami risk screening on standard CPU hardware. The project bridges domain seismology, cost-sensitive "
        "machine learning, and explainable artificial intelligence, delivering a reproducible, modular decision-support platform ready "
        "for disaster risk mitigation research and early warning center workflows."
    )
    return [p1, p2, p3, p4]


def build_4page_abstract_pdf(out_path: Path) -> Path:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "RefBody", parent=styles["Normal"], fontName="Times-Roman", fontSize=11, leading=14.5, alignment=4, spaceAfter=12
    )
    body_bold = ParagraphStyle("RefBodyBold", parent=body_style, fontName="Times-Bold")
    h1_style = ParagraphStyle(
        "RefH1", parent=styles["Normal"], fontName="Times-Bold", fontSize=12, leading=15, alignment=0, spaceBefore=4, spaceAfter=6
    )
    center_title = ParagraphStyle(
        "RefCenterTitle", parent=styles["Normal"], fontName="Times-Bold", fontSize=16, leading=20, alignment=1, spaceAfter=18
    )

    story = []

    # PAGE 1: ABSTRACT
    story.append(Paragraph("Abstract", center_title))
    for p_txt in get_abstract_paragraphs():
        story.append(Paragraph(p_txt, body_style))
    story.append(PageBreak())

    # Student ID table shared on pages 2 & 3
    s1, s2 = META["students"][0], META["students"][1]
    st_table_data = [
        [Paragraph("<b>Roll No</b>", body_bold), Paragraph("<b>Name</b>", body_bold), Paragraph("<b>Title</b>", body_bold)],
        [
            Paragraph(s1["roll"], ParagraphStyle("S1R", parent=body_style, alignment=1, spaceAfter=0)),
            Paragraph(s1["name"], ParagraphStyle("S1N", parent=body_style, alignment=1, spaceAfter=0)),
            Paragraph(META["title"], ParagraphStyle("S1T", parent=body_style, alignment=1, fontSize=9.5, leading=12, spaceAfter=0)),
        ],
        [
            Paragraph(s2["roll"], ParagraphStyle("S2R", parent=body_style, alignment=1, spaceAfter=0)),
            Paragraph(s2["name"], ParagraphStyle("S2N", parent=body_style, alignment=1, spaceAfter=0)),
            Paragraph(META["title"], ParagraphStyle("S2T", parent=body_style, alignment=1, fontSize=9.5, leading=12, spaceAfter=0)),
        ],
    ]
    st_info_table = Table(st_table_data, colWidths=[95, 130, 260])
    st_info_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    # Signature block shared on pages 2, 3 & 4
    po_sig_data = [
        [
            Paragraph(
                f"<b>Students:</b><br/>{s1['name']}<br/>{s2['name']}",
                ParagraphStyle("StS", parent=body_style, fontSize=10, leading=14, alignment=0),
            ),
            Paragraph(
                f"<b>Project Coordinator</b><br/><br/>{META['coordinator']['name']}<br/>{META['coordinator']['title'].replace(', CSE', '')}",
                ParagraphStyle("CrdS", parent=body_style, alignment=1, fontSize=10, leading=14),
            ),
            Paragraph(
                f"<b>HOD-CSE</b><br/><br/>{META['hod']['name']}<br/>Professor",
                ParagraphStyle("HodS", parent=body_style, alignment=2, fontSize=10, leading=14),
            ),
        ]
    ]
    po_sig_table = Table(po_sig_data, colWidths=[175, 160, 150])
    po_sig_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    # PAGE 2 (Page 15): PO/PSO CORRELATION
    story.append(
        Paragraph(
            "<b>3) Correlation between the Major Project (9E888)<br/>and the Program Outcomes (POs), Program Specific<br/>Outcomes (PSOs)</b>",
            ParagraphStyle("POH", parent=h1_style, alignment=1, fontSize=12, leading=16, spaceAfter=14),
        )
    )
    story.append(st_info_table)
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>Table 1: Project correlation with appropriate POs/PSOs (Please specify level of Correlation, H/M/L against POs/PSOs)</b>",
            ParagraphStyle("Tbl1Cap", parent=body_style, fontSize=10, leading=13, spaceAfter=6),
        )
    )

    legend_data = [
        [
            Paragraph("<b>H</b>", ParagraphStyle("LH", parent=body_bold, alignment=1, spaceAfter=0)),
            Paragraph("High", ParagraphStyle("LHv", parent=body_style, alignment=1, spaceAfter=0)),
            Paragraph("<b>M</b>", ParagraphStyle("LM", parent=body_bold, alignment=1, spaceAfter=0)),
            Paragraph("Moderate", ParagraphStyle("LMv", parent=body_style, alignment=1, spaceAfter=0)),
            Paragraph("<b>L</b>", ParagraphStyle("LL", parent=body_bold, alignment=1, spaceAfter=0)),
            Paragraph("Low", ParagraphStyle("LLv", parent=body_style, alignment=1, spaceAfter=0)),
        ]
    ]
    leg_table = Table(legend_data, colWidths=[30, 80, 30, 80, 30, 80])
    leg_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(leg_table)
    story.append(Spacer(1, 8))

    if LOGO_PATH.exists():
        logo_cell = Image(str(LOGO_PATH), width=105, height=47)
    else:
        logo_cell = Paragraph("<b>SNIST</b>", body_bold)

    text_cell = Paragraph(
        "<b>SREENIDHI INSTITUTE OF SCIENCE AND TECHNOLOGY<br/>"
        "DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING<br/>"
        "Projects Correlation with POs/PSOs</b>",
        ParagraphStyle("HdrTxt", parent=body_bold, alignment=1, fontSize=8.5, leading=11),
    )

    po_cols = ["PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PO9", "PO10", "PO11", "PO12", "PSO1", "PSO2", "PSO3"]
    po_vals = ["H", "H", "H", "H", "H", "H", "M", "H", "H", "H", "M", "H", "H", "H", "H"]
    col_w = 485.0 / 15.0

    matrix_data = [
        [logo_cell] + [""] * 4 + [text_cell] + [""] * 9,
        [Paragraph(f"<b>{c}</b>", ParagraphStyle("PCH", parent=body_bold, alignment=1, fontSize=7.5, spaceAfter=0)) for c in po_cols],
        [Paragraph(f"<b>{v}</b>", ParagraphStyle("PCV", parent=body_style, alignment=1, fontSize=8, spaceAfter=0)) for v in po_vals],
    ]
    po_table = Table(matrix_data, colWidths=[col_w] * 15)
    po_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("SPAN", (0, 0), (4, 0)),
                ("SPAN", (5, 0), (14, 0)),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(po_table)
    story.append(Spacer(1, 70))
    story.append(po_sig_table)
    story.append(PageBreak())

    # PAGE 3 (Page 16): NATURE OF PROJECT
    story.append(
        Paragraph(
            "<b>4) DOMAIN OF PROJECT AND NATURE OF PROJECT</b>",
            ParagraphStyle("DomH", parent=h1_style, fontSize=12, leading=15, spaceAfter=14),
        )
    )
    story.append(st_info_table)
    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            "<b>Table 2: Nature of the Project work (Please tick √ Appropriate for your project)</b>",
            ParagraphStyle("Tbl2Cap", parent=body_style, fontSize=10, leading=13, spaceAfter=8),
        )
    )
    tbl2_data = [
        [Paragraph("<b>Title</b>", body_bold), Paragraph("<b>Nature of project</b>", body_bold), "", "", ""],
        [
            "",
            Paragraph("<b>Product</b>", ParagraphStyle("N1", parent=body_bold, alignment=1, spaceAfter=0)),
            Paragraph("<b>Application</b>", ParagraphStyle("N2", parent=body_bold, alignment=1, spaceAfter=0)),
            Paragraph("<b>Research</b>", ParagraphStyle("N3", parent=body_bold, alignment=1, spaceAfter=0)),
            Paragraph("<b>Others<br/>(Please specify)</b>", ParagraphStyle("N4", parent=body_bold, alignment=1, spaceAfter=0)),
        ],
        [
            Paragraph(META["title"], ParagraphStyle("T2T", parent=body_style, alignment=1, fontSize=9.5, leading=12, spaceAfter=0)),
            Paragraph("", body_style),
            Paragraph("√", ParagraphStyle("ChkA", parent=body_bold, alignment=1, fontSize=14, spaceAfter=0)),
            Paragraph("√", ParagraphStyle("ChkR", parent=body_bold, alignment=1, fontSize=14, spaceAfter=0)),
            Paragraph("", body_style),
        ],
    ]
    tbl2 = Table(tbl2_data, colWidths=[145, 85, 85, 85, 85])
    tbl2.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("SPAN", (0, 0), (0, 1)),
                ("SPAN", (1, 0), (4, 0)),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl2)
    story.append(Spacer(1, 70))
    story.append(po_sig_table)
    story.append(Spacer(1, 30))
    story.append(
        Paragraph(
            "<b>Table 3: Domain of the Project work (Please tick √ Appropriate</b>",
            ParagraphStyle("Tbl3CapPrelim", parent=body_style, fontSize=10, leading=13),
        )
    )
    story.append(PageBreak())

    # PAGE 4 (Page 17): DOMAIN OF PROJECT
    story.append(
        Paragraph(
            "<b>for your project)</b>",
            ParagraphStyle("Tbl3Cap", parent=body_style, fontSize=10, leading=13, spaceAfter=14),
        )
    )
    tbl3_data = [
        [Paragraph("<b>Title</b>", body_bold), Paragraph("<b>Domain of the project</b>", body_bold), "", "", "", ""],
        [
            "",
            Paragraph("<b>ARTIFICIAL<br/>INTELLIGENCE,<br/>MACHINE<br/>LEARNING,<br/>AND DEEP<br/>LEARNING</b>", ParagraphStyle("D1", parent=body_bold, fontSize=7.2, leading=9, alignment=1, spaceAfter=0)),
            Paragraph("<b>COMPUTER<br/>NETWORKS,<br/>INFORMATION<br/>SECURITY,<br/>CYBERSECURITY</b>", ParagraphStyle("D2", parent=body_bold, fontSize=7.0, leading=9, alignment=1, spaceAfter=0)),
            Paragraph("<b>DATA<br/>WAREHOUSING,<br/>DATA MINING,<br/>BIG DATA<br/>ANALYTICS</b>", ParagraphStyle("D3", parent=body_bold, fontSize=7.2, leading=9, alignment=1, spaceAfter=0)),
            Paragraph("<b>CLOUD<br/>COMPUTING,<br/>INTERNET OF<br/>THINGS</b>", ParagraphStyle("D4", parent=body_bold, fontSize=7.2, leading=9, alignment=1, spaceAfter=0)),
            Paragraph("<b>SOFTWARE<br/>ENGINEERING,<br/>IMAGE<br/>PROCESSING</b>", ParagraphStyle("D5", parent=body_bold, fontSize=7.2, leading=9, alignment=1, spaceAfter=0)),
        ],
        [
            Paragraph(META["title"], ParagraphStyle("T3Title", parent=body_style, alignment=1, fontSize=9, leading=11, spaceAfter=0)),
            Paragraph("√", ParagraphStyle("ChkAI", parent=body_bold, alignment=1, fontSize=14, spaceAfter=0)),
            Paragraph("", body_style),
            Paragraph("√", ParagraphStyle("ChkDM", parent=body_bold, alignment=1, fontSize=14, spaceAfter=0)),
            Paragraph("", body_style),
            Paragraph("√", ParagraphStyle("ChkSE", parent=body_bold, alignment=1, fontSize=14, spaceAfter=0)),
        ],
    ]
    tbl3 = Table(tbl3_data, colWidths=[95, 76, 86, 76, 76, 76])
    tbl3.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("SPAN", (0, 0), (0, 1)),
                ("SPAN", (1, 0), (5, 0)),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(tbl3)
    story.append(Spacer(1, 95))
    story.append(po_sig_table)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story, canvasmaker=FourPageAbstractCanvas)
    return out_path


def _set_cell_border(cell, **kwargs):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        edge_data = kwargs.get(edge)
        if edge_data:
            tag = f"w:{edge}"
            element = tcBorders.find(qn(tag))
            if element is None:
                element = OxmlElement(tag)
                tcBorders.append(element)
            for key, val in edge_data.items():
                element.set(qn(f"w:{key}"), str(val))


def build_4page_abstract_docx(out_path: Path) -> Path:
    doc = Document()
    for section in doc.sections:
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)
    normal_style.paragraph_format.line_spacing = 1.15
    normal_style.paragraph_format.space_after = Pt(6)

    border_spec = dict(val="single", sz=4)

    def add_student_tbl():
        s1, s2 = META["students"][0], META["students"][1]
        st_tbl = doc.add_table(rows=3, cols=3)
        st_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        st_headers = ["Roll No", "Name", "Title"]
        st_rows = [
            [s1["roll"], s1["name"], META["title"]],
            [s2["roll"], s2["name"], META["title"]],
        ]
        for c, h in enumerate(st_headers):
            cell = st_tbl.rows[0].cells[c]
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run(h).font.bold = True
            _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)
        for r, row in enumerate(st_rows):
            for c, val in enumerate(row):
                cell = st_tbl.rows[r + 1].cells[c]
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.add_run(val)
                _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    def add_sig_tbl(space_before_pt: int = 55):
        s1, s2 = META["students"][0], META["students"][1]
        p_sp = doc.add_paragraph()
        p_sp.paragraph_format.space_before = Pt(space_before_pt)
        sig_tbl = doc.add_table(rows=1, cols=3)
        sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        c0, c1, c2 = sig_tbl.rows[0].cells
        c0.paragraphs[0].add_run(f"Students:\n{s1['name']}\n{s2['name']}").font.bold = True
        c1.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c1.paragraphs[0].add_run(f"Project Coordinator\n\n{META['coordinator']['name']}\nAssistant Professor").font.bold = True
        c2.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        c2.paragraphs[0].add_run(f"HOD-CSE\n\n{META['hod']['name']}\nProfessor").font.bold = True

    # PAGE 1: ABSTRACT
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(18)
    r = p_title.add_run("Abstract")
    r.font.bold = True
    r.font.size = Pt(16)

    for p_txt in get_abstract_paragraphs():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(10)
        p.add_run(p_txt)
    doc.add_page_break()

    # PAGE 2 (15): PO / PSO
    p_h2 = doc.add_paragraph()
    p_h2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_h2.paragraph_format.space_after = Pt(12)
    r = p_h2.add_run("3) Correlation between the Major Project (9E888)\nand the Program Outcomes (POs), Program Specific\nOutcomes (PSOs)")
    r.font.bold = True
    r.font.size = Pt(12)

    add_student_tbl()

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("Table 1: Project correlation with appropriate POs/PSOs (Please specify level of Correlation, H/M/L against POs/PSOs)")
    r.font.bold = True
    r.font.size = Pt(10)

    leg_tbl = doc.add_table(rows=1, cols=6)
    leg_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, txt in enumerate(["H", "High", "M", "Moderate", "L", "Low"]):
        cell = leg_tbl.rows[0].cells[i]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rn = p.add_run(txt)
        if i % 2 == 0:
            rn.font.bold = True
        _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    po_cols = ["PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PO9", "PO10", "PO11", "PO12", "PSO1", "PSO2", "PSO3"]
    po_vals = ["H", "H", "H", "H", "H", "H", "M", "H", "H", "H", "M", "H", "H", "H", "H"]
    po_tbl = doc.add_table(rows=3, cols=15)
    po_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    cell_logo = po_tbl.rows[0].cells[0]
    for c in range(1, 5):
        cell_logo.merge(po_tbl.rows[0].cells[c])
    p_l = cell_logo.paragraphs[0]
    p_l.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if LOGO_PATH.exists():
        p_l.add_run().add_picture(str(LOGO_PATH), width=Inches(1.4))
    else:
        p_l.add_run("SNIST").font.bold = True
    _set_cell_border(cell_logo, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    cell_hdr = po_tbl.rows[0].cells[5]
    for c in range(6, 15):
        cell_hdr.merge(po_tbl.rows[0].cells[c])
    p_h = cell_hdr.paragraphs[0]
    p_h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rn = p_h.add_run("SREENIDHI INSTITUTE OF SCIENCE AND TECHNOLOGY\nDEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING\nProjects Correlation with POs/PSOs")
    rn.font.bold = True
    rn.font.size = Pt(8.5)
    _set_cell_border(cell_hdr, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    for c, col in enumerate(po_cols):
        cell = po_tbl.rows[1].cells[c]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rn = p.add_run(col)
        rn.font.bold = True
        rn.font.size = Pt(8)
        _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    for c, val in enumerate(po_vals):
        cell = po_tbl.rows[2].cells[c]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rn = p.add_run(val)
        rn.font.bold = True
        rn.font.size = Pt(8.5)
        _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    add_sig_tbl(space_before_pt=50)
    p_pno15 = doc.add_paragraph()
    p_pno15.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pno15.paragraph_format.space_before = Pt(24)
    p_pno15.add_run("15")
    doc.add_page_break()

    # PAGE 3 (16): NATURE
    p_h3 = doc.add_paragraph()
    p_h3.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_h3.paragraph_format.space_after = Pt(12)
    r = p_h3.add_run("4) DOMAIN OF PROJECT AND NATURE OF PROJECT")
    r.font.bold = True
    r.font.size = Pt(12)

    add_student_tbl()

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("Table 2: Nature of the Project work (Please tick √ Appropriate for your project)")
    r.font.bold = True
    r.font.size = Pt(10)

    tbl2 = doc.add_table(rows=3, cols=5)
    tbl2.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl2.rows[0].cells[0].merge(tbl2.rows[1].cells[0])
    tbl2.rows[0].cells[1].merge(tbl2.rows[0].cells[4])
    tbl2.rows[0].cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl2.rows[0].cells[0].paragraphs[0].add_run("Title").font.bold = True
    tbl2.rows[0].cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl2.rows[0].cells[1].paragraphs[0].add_run("Nature of project").font.bold = True
    for i, h in enumerate(["Product", "Application", "Research", "Others (Please specify)"]):
        p = tbl2.rows[1].cells[i + 1].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(h).font.bold = True
    tbl2.rows[2].cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl2.rows[2].cells[0].paragraphs[0].add_run(META["title"])
    for col_i in (2, 3):  # Application + Research
        p = tbl2.rows[2].cells[col_i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("√").font.bold = True
    for row in tbl2.rows:
        for cell in row.cells:
            _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    add_sig_tbl(space_before_pt=60)
    p_t3_pre = doc.add_paragraph()
    p_t3_pre.paragraph_format.space_before = Pt(24)
    r = p_t3_pre.add_run("Table 3: Domain of the Project work (Please tick √ Appropriate")
    r.font.bold = True
    r.font.size = Pt(10)

    p_pno16 = doc.add_paragraph()
    p_pno16.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pno16.paragraph_format.space_before = Pt(12)
    p_pno16.add_run("16")
    doc.add_page_break()

    # PAGE 4 (17): DOMAIN
    p_t3_post = doc.add_paragraph()
    p_t3_post.paragraph_format.space_after = Pt(10)
    r = p_t3_post.add_run("for your project)")
    r.font.bold = True
    r.font.size = Pt(10)

    tbl3 = doc.add_table(rows=3, cols=6)
    tbl3.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl3.rows[0].cells[0].merge(tbl3.rows[1].cells[0])
    tbl3.rows[0].cells[1].merge(tbl3.rows[0].cells[5])
    tbl3.rows[0].cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl3.rows[0].cells[0].paragraphs[0].add_run("Title").font.bold = True
    tbl3.rows[0].cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl3.rows[0].cells[1].paragraphs[0].add_run("Domain of the project").font.bold = True

    d_headers = [
        "ARTIFICIAL\nINTELLIGENCE,\nMACHINE\nLEARNING,\nAND DEEP\nLEARNING",
        "COMPUTER\nNETWORKS,\nINFORMATION\nSECURITY,\nCYBERSECURITY",
        "DATA\nWAREHOUSING,\nDATA MINING,\nBIG DATA\nANALYTICS",
        "CLOUD\nCOMPUTING,\nINTERNET OF\nTHINGS",
        "SOFTWARE\nENGINEERING,\nIMAGE\nPROCESSING",
    ]
    for i, h in enumerate(d_headers):
        p = tbl3.rows[1].cells[i + 1].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rn = p.add_run(h)
        rn.font.bold = True
        rn.font.size = Pt(8)
    tbl3.rows[2].cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    tbl3.rows[2].cells[0].paragraphs[0].add_run(META["title"])
    for col_i in (1, 3, 5):  # AI/ML/DL, Data Mining/Big Data, Software Engineering
        p = tbl3.rows[2].cells[col_i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("√").font.bold = True
    for row in tbl3.rows:
        for cell in row.cells:
            _set_cell_border(cell, top=border_spec, bottom=border_spec, left=border_spec, right=border_spec)

    add_sig_tbl(space_before_pt=80)
    p_pno17 = doc.add_paragraph()
    p_pno17.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pno17.paragraph_format.space_before = Pt(24)
    p_pno17.add_run("17")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path


def generate_all() -> tuple[Path, Path]:
    pdf_out = build_4page_abstract_pdf(DOCS_DIR / "E4_Major_Project_Abstract_4Pages.pdf")
    docx_out = build_4page_abstract_docx(DOCS_DIR / "E4_Major_Project_Abstract_4Pages.docx")
    print(f"Generated 4-page abstract packet -> {pdf_out} & {docx_out}")
    return pdf_out, docx_out


if __name__ == "__main__":
    generate_all()
