# AI-Based Classification of Tsunami-Generating Earthquakes Using Machine Learning

**SNIST Department of Computer Science and Engineering — Major Project (`9E888`) • Batch E4**

- **Students:** Sripad Kulkarni (`23311A05X5`), Bhaskar Sharma (`23311A05Y6`)
- **Internal Guide:** Dr. Devavarapu Sreenivasa Rao, Assoc. Professor, CSE
- **Project Coordinator:** Mrs. B. Vasundhara Devi, Asst. Professor, CSE
- **HOD, CSE:** Dr. K. Shirisha

---

## Core Architecture & Novelties
1. **Merged Real-World Catalog (`src/fetch_catalogs.py`, `src/preprocess.py`)**: Fuses NOAA/NCEI Global Historical Tsunami Database, USGS ANSS ComCat (`1900–2024`, `Mw >= 6.5`) with USGS focal-mechanism rake extraction, and Fraxen `PB2002` subduction boundary Haversine distances.
2. **Tsunami Potential Index (`src/tpi.py`)**:
   $$\text{TPI} = 10^{1.5(M_w - 5)} \cdot e^{-h / 70} \cdot W_{\text{mech}}$$
3. **Leak-Free Training, Calibration & 10:1 Cost Thresholding (`src/train_and_evaluate.py`)**: Grid-searched Random Forest, RBF SVM, and Logistic Regression with fold-safe SMOTE, cross-validated Isotonic/Platt probability calibration, optimal cost threshold $\tau^*$, full ablations (`A1–A6`), and McNemar/Wilcoxon significance tests.
4. **Explainable FastAPI Analyst Console (`app/server.py`, `app/static/index.html`)**: Sub-second event screening, TreeSHAP feature attribution explanations, and a Human-in-the-Loop Uncertainty Review Queue.

---

## Quick Start

```powershell
# 1. Create / activate venv & install dependencies
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 2. Fetch real NOAA/USGS/PB2002 catalogs, preprocess, train & plot
.\.venv\Scripts\python.exe -m src.fetch_catalogs
.\.venv\Scripts\python.exe -m src.preprocess
.\.venv\Scripts\python.exe -m src.train_and_evaluate
.\.venv\Scripts\python.exe -m src.generate_plots

# 3. Run automated verification tests
.\.venv\Scripts\pytest.exe -v

# 4. Launch Analyst Console on http://127.0.0.1:8000
.\.venv\Scripts\uvicorn.exe app.server:app --reload
```
*(Or double-click `run.bat` on Windows.)*

---

## Generated Academic Submission Packet (`docs/`)
- `E4_Major_Project_Abstract_4Pages.pdf` & `.docx` — Exact SNIST 4-page format (Page `-` Abstract Narrative, Page `15` PO/PSO Correlation with SNIST Emblem, Page `16` Nature of Project, Page `17` Domain of Project)
- `E4_IEEE_Research_Paper_Complete.pdf` & `.docx` — Complete 2-column IEEE paper populated with measured experimental results and 300-DPI figures
- `E4_Major_Project_Final_Report.pdf` & `.docx` — SNIST A22 formatted thesis report (`1.5"` Left margin, Times New Roman, Roman/Arabic numbering, Certificate/Declaration/Chapters 1–6/References/Viva Q&A)
- `E4_Final_Defense_Presentation.pptx` — 16:9 Viva-Voce deck
- `diagrams/fig1..6` — Clean 300-DPI Architecture, DFD, Use Case, Class, Sequence, Activity diagrams
