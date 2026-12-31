# MuleTrace India

End-to-end synthetic mule-ring detection, Golden Hour FIFO money tracing, supervisor hold sign-off, and investigator workspace.

---

## 1. Quick Setup (Windows & macOS)

> **Prerequisites:** Python 3.12+, Node.js 20+ (with `npm`), and **PostgreSQL 16** running locally on `127.0.0.1:5432`.
> Never commit `backend/.env`, API keys, passwords, or TOTP secrets.

### Windows (PowerShell)
```powershell
git clone https://github.com/Dhruvesh5779/DJDA-Incursion-MuleTrace.git
cd DJDA-Incursion-MuleTrace
git checkout fix-all
.\scripts\setup_windows.ps1
.\scripts\start_windows.ps1
```
- If PowerShell blocks script execution, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
- Setup checks Python, Node, and PostgreSQL 16, creates `.venv`, installs pinned dependencies from `requirements.txt`, builds `frontend/`, creates `muletrace` + `muletrace_test` databases, generates `backend/.env` with fresh random local secrets (never overwrites an existing `.env`), seeds demo users, and prints your local demo login & TOTP setup URI.

### macOS (Terminal)
```bash
git clone https://github.com/Dhruvesh5779/DJDA-Incursion-MuleTrace.git
cd DJDA-Incursion-MuleTrace
git checkout fix-all
chmod +x scripts/setup_macos.sh scripts/start_macos.sh
./scripts/setup_macos.sh
./scripts/start_macos.sh
```
- Setup checks Python, Node, PostgreSQL 16, and installs `libomp` via Homebrew (required by XGBoost on macOS).

Open **http://127.0.0.1:5173** in your browser (API docs: `http://127.0.0.1:8000/docs`).  
*Gemini API key (`GEMINI_API_KEY`) and Caddy HTTPS (`https://localhost:8443`) are optional—the app works locally without them.*

---

## 2. Demo Flow (5 Minutes)
1. **Security & Login (`#security`):** Sign in as `analyst` (password printed by setup) to see masked accounts, reveal an account with a reason (logged in the HMAC audit chain), and verify that an analyst cannot approve holds (`403`). Sign out and sign in as `supervisor` using your TOTP authenticator code.
2. **Import Data (`#import-data`):** Drop a synthetic CSV or JSON file (e.g., `backend/sample_data/synthetic_transactions.csv` or a full JSON bundle). Old data is replaced cleanly and the ML detection pipeline runs automatically.
3. **Cases & Case Autopilot (`#cases`):** Open any flagged case, inspect the 2-hop mule network graph, SHAP drivers, and click **Case Autopilot** to generate an evidence-grounded summary (`Gemini -> Ollama -> template` fallback).
4. **Golden Hour Rescue (`#rescue`):** Select a complaint (e.g., `CMP901`), inspect `Disputed`, `Can still be held`, `Cashed out`, and the **Linked to Complaint** list (every account the money passed through, separate from model alerts), then approve a hold as `supervisor`.
5. **Beat the System (`#sandbox`) & Audit Verify (`#security`):** Test adversarial simulations in-memory on `#sandbox`, and click **Verify Chain** on `#security` to confirm HMAC audit log integrity.

---

## 3. Repository Structure
```text
├── backend/              # FastAPI app, PostgreSQL models, FIFO rescue, security & tests
│   ├── .env.example      # Template for local backend/.env (never commit .env)
│   └── app/              # Routes, services (trace, holds, security, summary, ml_adapter)
├── data/                 # Synthetic dataset generator (data/generate.py) & generated CSVs
├── detection/            # ML pipeline: features, rules, Isolation Forest, XGBoost, SHAP, evaluate
│   └── artifacts/        # Included trained model (xgb_model.json, model_meta.json, metrics.json)
├── docs/                 # Project guides & security demo steps (SECURITY_DEMO_STEPS.md)
├── frontend/             # React + Vite investigator UI
├── scripts/              # setup_windows.ps1, start_windows.ps1, setup_macos.sh, start_macos.sh
├── test_reports/         # Audit reports, stress tests, and Playwright E2E suite
├── requirements.txt      # Pinned Python dependencies for detection + backend
├── Caddyfile             # Optional local HTTPS reverse proxy (https://localhost:8443)
└── docker-compose.yml    # Optional Docker PostgreSQL 16 service
```

---

## 4. Common Fixes
- **Port `8000` or `5173` already in use:** The start script exits with a clear error. Stop the existing `uvicorn`/`node` process or close the previous terminal window, then re-run `start_windows.ps1` / `start_macos.sh`.
- **PostgreSQL connection failed / password prompt:** Make sure the `postgresql-x64-16` service (Windows) or `brew services start postgresql@16` (macOS) is running on `127.0.0.1:5432`. If `backend/.env` has an old password, delete or edit `backend/.env` and re-run setup.
- **macOS XGBoost `libomp` error:** Run `brew install libomp`.
- **Rebuild synthetic data & model (one command):**
  - Windows: `.\.venv\Scripts\python.exe -m data.generate; .\.venv\Scripts\python.exe -m detection.model --device auto`
  - macOS: `.venv/bin/python -m data.generate && .venv/bin/python -m detection.model --device auto`
- **No `GEMINI_API_KEY` set:** Case Autopilot automatically falls back to local Ollama or the built-in template summary (`source: "template"`).
