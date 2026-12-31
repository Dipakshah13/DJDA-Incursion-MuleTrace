#!/usr/bin/env bash
set -euo pipefail

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install pandas numpy networkx scikit-learn xgboost shap pytest pip-audit
.venv/bin/python -m pip install -r backend/requirements.txt

(cd frontend && npm ci && npm run build)

if [ ! -f "detection/artifacts/xgb_model.json" ]; then
  .venv/bin/python -m data.generate
  .venv/bin/python -m detection.model --device auto
fi

echo "Setup complete. Ensure backend/.env is configured with PostgreSQL DATABASE_URL."
