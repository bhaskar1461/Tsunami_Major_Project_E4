@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)
if not exist "artifacts\production_bundle.joblib" (
    echo Fetching data, training models, and generating plots...
    .venv\Scripts\python.exe -m src.fetch_catalogs
    .venv\Scripts\python.exe -m src.preprocess
    .venv\Scripts\python.exe -m src.train_and_evaluate
    .venv\Scripts\python.exe -m src.generate_plots
)
echo Launching Analyst Decision-Support Console on http://127.0.0.1:8000 ...
start "" "http://127.0.0.1:8000"
.venv\Scripts\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8000
