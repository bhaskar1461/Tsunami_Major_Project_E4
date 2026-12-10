"""Shared SNIST Major Project (9E888) Batch E4 metadata and formatting helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
PLOTS_DIR = PROJECT_ROOT / "plots"
DOCS_DIR = PROJECT_ROOT / "docs"
DIAGRAMS_DIR = DOCS_DIR / "diagrams"
LOGO_PATH = Path(__file__).resolve().parent / "snist_logo.png"

META = {
    "college": "Sreenidhi Institute of Science and Technology",
    "college_upper": "SREENIDHI INSTITUTE OF SCIENCE AND TECHNOLOGY",
    "address": "Yamnampet, Ghatkesar, R.R. District, Hyderabad - 501301",
    "affiliation": "Affiliated to Jawaharlal Nehru Technological University Hyderabad - 500085",
    "dept": "Department of Computer Science and Engineering",
    "dept_upper": "DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING",
    "course": "MAJOR PROJECT (9E888)",
    "batch_no": "E4",
    "title": "AI-Based Classification of Tsunami-Generating Earthquakes Using Machine Learning",
    "subtitle": "Cost-Sensitive Learning with a Physically-Motivated Tsunami Potential Index and Explainable Decisions",
    "academic_year": "2026-27",
    "students": [
        {"roll": "23311A05X5", "name": "Sripad Kulkarni"},
        {"roll": "23311A05Y6", "name": "Bhaskar Sharma"},
    ],
    "guide": {"name": "Dr. Devarapu Sreenivasrao", "title": "Associate Professor, Department of CSE"},
    "coordinator": {"name": "Mrs. B. Vasundhara Devi", "title": "Assistant Professor, Department of CSE"},
    "hod": {"name": "Dr. K. Shirisha", "title": "Professor & HOD, Department of CSE"},
}


def load_artifacts() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    metrics = json.loads((ARTIFACTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))
    cases = json.loads((ARTIFACTS_DIR / "case_studies.json").read_text(encoding="utf-8"))
    return metrics, cases
