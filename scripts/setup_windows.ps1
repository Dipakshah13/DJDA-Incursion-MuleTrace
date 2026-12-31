# Setup MuleTrace India on Windows (PowerShell)
$ErrorActionPreference = "Stop"

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install pandas numpy networkx scikit-learn xgboost shap pytest pip-audit
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Push-Location frontend
npm ci
npm run build
Pop-Location

if (-not (Test-Path "detection\artifacts\xgb_model.json")) {
    .\.venv\Scripts\python.exe -m data.generate
    .\.venv\Scripts\python.exe -m detection.model --device auto
}

Write-Host "Setup complete. Ensure backend/.env is configured with PostgreSQL DATABASE_URL."
