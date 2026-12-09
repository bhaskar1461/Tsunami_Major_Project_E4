"""Build ALL Batch E4 diagrams, 4-page abstract packet, IEEE research paper, final thesis report, PPT, and preview PNGs."""

from __future__ import annotations

from pathlib import Path
import pymupdf

from docs.generators import (
    generate_4page_abstract_e4,
    generate_diagrams_e4,
    generate_final_report_e4,
    generate_ieee_paper_e4,
    generate_ppts_e4,
)
from docs.generators.snist_common import DOCS_DIR


def render_previews() -> None:
    prev_dir = DOCS_DIR / "_previews"
    prev_dir.mkdir(parents=True, exist_ok=True)
    # Render all 4 pages of the exact 4-page Abstract Packet + key pages of IEEE Paper & Final Report
    abs_pdf = pymupdf.open(DOCS_DIR / "E4_Major_Project_Abstract_4Pages.pdf")
    for i, pg in enumerate(abs_pdf):
        pg.get_pixmap(dpi=150).save(prev_dir / f"abstract_p{i+1}.png")

    ieee_pdf = pymupdf.open(DOCS_DIR / "E4_IEEE_Research_Paper_Complete.pdf")
    for i in range(len(ieee_pdf)):
        ieee_pdf[i].get_pixmap(dpi=140).save(prev_dir / f"ieee_p{i+1}.png")

    rep_pdf = pymupdf.open(DOCS_DIR / "E4_Major_Project_Final_Report.pdf")
    for idx in range(len(rep_pdf)):
        rep_pdf[idx].get_pixmap(dpi=120).save(prev_dir / f"report_p{idx+1}.png")

    print(f"Document pages -> Abstract: {len(abs_pdf)} pp | IEEE Paper: {len(ieee_pdf)} pp | Final Report: {len(rep_pdf)} pp")


def main() -> None:
    generate_diagrams_e4.generate_all()
    generate_4page_abstract_e4.generate_all()
    generate_ieee_paper_e4.generate_all()
    generate_final_report_e4.generate_all()
    generate_ppts_e4.generate_all()
    render_previews()


if __name__ == "__main__":
    main()
