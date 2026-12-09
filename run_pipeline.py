"""One-command reproducible execution runner for the SNIST Batch E4 Major Project."""

from __future__ import annotations

from src.fetch_catalogs import fetch_all
from src.preprocess import run_preprocessing
from src.train_and_evaluate import run_training_pipeline
from src.generate_plots import generate_all_plots
from docs.generators import build_all_docs


def main() -> None:
    print("[1/5] Fetching NOAA/NCEI, USGS ComCat & Fraxen PB2002 datasets...")
    fetch_all(force=False)
    print("[2/5] Running catalog fusion, deduplication, PB2002 distances & TPI engineering...")
    run_preprocessing()
    print("[3/5] Training calibrated RF/SVM/LR, 10:1 cost thresholding & Ablations A1-A6...")
    run_training_pipeline()
    print("[4/5] Generating 300-DPI evaluation plots...")
    generate_all_plots()
    print("[5/5] Building 6 diagrams, 4-page abstract, IEEE paper, final report & PPT...")
    build_all_docs.main()
    print("All Major Project artifacts & submission documents built successfully!")


if __name__ == "__main__":
    main()
