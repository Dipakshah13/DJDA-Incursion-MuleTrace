# MuleTrace India — Full Project Audit Report

**Audit Date:** 2026-12-31  
**Scope:** Full read-only audit against `00_MASTER_project_guide.md` (including Section 12 Security) across `detection/`, `backend/`, and `frontend/`. No source code, thresholds, or models were modified.

---

## 1. Summary Table

| Area | PASS | FAIL | NOT BUILT | NOT TESTED |
|---|---:|---:|---:|---:|
| 1. Setup & Tests | 4 | 0 | 0 | 0 |
| 2. Data Flow | 1 | 1 | 0 | 0 |
| 3. Fake / Hardcoded Data | 1 | 3 | 0 | 0 |
| 4. Detection (`accuracy/` fixtures) | 0 | 0 | 0 | 1 |
| 5. Rescue (`CMP901`–`CMP903`) | 0 | 0 | 1 | 0 |
| 6. ML Honesty & Metrics | 2 | 0 | 0 | 0 |
| 7. All 13 Master Features | 5 | 5 | 3 | 0 |
| 8. UI Routes & Rendering | 1 | 0 | 0 | 1 |
| 9. Security (Master Section 12) | 4 | 0 | 5 | 0 |
| 10. Speed Benchmarks | 5 | 0 | 0 | 0 |
| **Total** | **23** | **9** | **9** | **2** |

---

## 2. Detailed Results

### 1. Setup & Tests
- **Backend & SQLite DB (`http://127.0.0.1:8000/health`)**: **PASS** — `(Invoke-WebRequest http://127.0.0.1:8000/health).StatusCode` -> `200`.
- **Frontend (`http://127.0.0.1:5173/`)**: **PASS** — `(Invoke-WebRequest http://127.0.0.1:5173/).StatusCode` -> `200`.
- **Detection test suite**: **PASS** — `.\.venv\Scripts\python.exe -m pytest detection/tests -v --tb=short` -> `29 passed in 131.38s`.
- **Backend test suite**: **PASS** — `..\.venv\Scripts\python.exe -m pytest tests -v --tb=short` -> `22 passed in 8.66s`.
- **Frontend verification & build**: **PASS** — `node verify.mjs` passed all CSV/JSON/PDF/SVG/search/undo checks; `npm run build` (`vite build`) succeeded in `43.47s`.

### 2. Data Flow
- **CSV import → Backend → Detection Engine**: **PASS** — `TestClient` `POST /api/v1/data/ingest` (`200`, 15 valid records) → `run_detection(db, adapter=DetectionEngineAdapter())` (`status=success`, `alerts=7`, `is_mock=False`, `model_version=muletrace-xgb-v1`) → `GET /api/v1/alerts` (`200`, 7 items).
- **JSON import → Backend**: **FAIL** — `frontend/api.js:97` (`if (!file || !/\.csv$/i.test(file.name)) return null;`) skips backend sync for `.json` files; JSON imports remain in browser tab memory only.

### 3. Fake / Hardcoded Data (File & Line)
- **`frontend/data.js:4–30, 89–108`**: **FAIL** — Hardcoded fallback cases `MT-0248`, `MT-0247`, `MT-0246` with fixed amounts (`50000`, `120000`, `25000`), risk (`92`, `81`, `63`), confidence (`86`, `72`, `91`), devices, and beneficiaries.
- **`frontend/Tools.jsx:567`**: **FAIL** — Hardcoded placeholder text `"Precision, recall, F1 and false-alert rate are pending evaluation on"` instead of reading `/api/v1/metrics` or `detection.evaluate`.
- **`frontend/api.js:4–5, 67`**: **FAIL** — Placeholder `device` (`DV-7400+idx`), `beneficiary` (`BN-1000+idx`), and `confidence` (`risk_score >= 80 ? 88 : 74`) synthesized in the frontend because `AlertResponse` omits confidence and device IDs.
- **`backend/app/services/ml_adapter.py:22–70` & `backend/app/core/config.py:41–43`**: **PASS** (when `USE_MOCK_ML=false`) — `MockMLAdapter` is bypassed when `USE_MOCK_ML=false`, though `USE_MOCK_ML` defaults to `true` if unset.

### 4. Detection (`detection/tests/fixtures/accuracy/`)
- **Status**: **NOT TESTED** — `Test-Path detection\tests\fixtures\accuracy` returned `False`. The `accuracy/` fixture directory does not exist in the repository.

### 5. Rescue (`CMP901`, `CMP902`, `CMP903`)
- **Status**: **NOT BUILT** — `GET /api/v1/rescue/CMP901` returned `404`. `backend/app/routes/` has no `rescue.py` or `holds.py`, and `complaints` / `holds` tables are not built in `backend/`.

### 6. ML Honesty
- **Leakage & Feature Check (`detection/features.py:12–30`, `detection/model.py:67–129`)**: **PASS** — `FEATURE_COLUMNS` uses only 16 behavioral/account columns; `labels.csv`, `holder_name`, and `account_number` are excluded. Splits are disjoint by time (`train` days 1–20: 1,201 accounts / 122 mules; `calibrate` days 21–24: 382 / 23; `test` days 25–30: 417 / 56) with `as_of` gating.
- **Test-Split Metrics (`evaluate(load_data('data/generated'))`)**: **PASS**
  - **Rules**: `precision=0.2652`, `recall=0.8571`, `f1=0.4051`, `false_alert_rate=0.3684`, `latency_ms=4226.78`
  - **Model**: `precision=1.0`, `recall=0.9286`, `f1=0.963`, `false_alert_rate=0.0`, `latency_ms=9815.37`
  - *Note*: `roc_auc=0.999` in `detection/artifacts/metrics.json` indicates the synthetic data is cleanly separable.

### 7. All 13 Features (Master Section 3)
| # | Feature | Priority | Status | Evidence |
|---|---|---|---|---|
| 1 | Behaviour alerts | P0 | **PASS** | `detection/rules.py` + `detection/backend_adapter.py` |
| 2 | Mule network map | P0 | **PASS** | `backend/app/routes/graph.py` + `frontend/Graph.jsx` + `frontend/Explore.jsx` |
| 3 | Priority queue | P0 | **PASS** | `backend/app/routes/alerts.py` + `frontend/Workspace.jsx` |
| 4 | Money trail replay | P0 | **PASS** | `frontend/main.jsx` (`Replay`) + `check-components.jsx` (60 states) |
| 5 | Explained alerts | P0 | **PASS** | `backend/app/routes/evidence.py` + `detection/rules.py` (`txn_ids`) |
| 6 | Golden Hour rescue | P0 | **NOT BUILT** | `GET /api/v1/rescue/CMP901` → `404` |
| 7 | Analyst sign-off | P0 | **FAIL** | Frontend saves status/notes to `localStorage` only; no `/holds/{id}/decision` API |
| 8 | Could this be innocent? | P1 | **FAIL** | Built in `detection/innocent.py`, not wired to `backend/` or `frontend/` |
| 9 | Beat the System | P1 | **NOT BUILT** | `POST /api/v1/sandbox/simulate` → `404` |
| 10 | Case Autopilot | P1 | **FAIL** | `frontend/Tools.jsx` uses static template; no `/cases/{id}/summary` LLM endpoint |
| 11 | Ring DNA | P2 | **FAIL** | Built in `detection/rings.py`, but `frontend/Tools.jsx` uses 8-node placeholders |
| 12 | Sleeper watchlist | P2 | **FAIL** | Built in `detection/rings.py`, `GET /api/v1/watchlist` → `404` |
| 13 | Metrics | P0 | **FAIL** | `detection/evaluate.py` works, but `frontend/Tools.jsx:567` says `"pending evaluation"` |

### 8. UI
- **All routes & error/invalid-case states (Headless Edge)**: **PASS** — `overview`, `cases`, `cases/INVALID`, `money-trail`, `evidence-vault`, `import-data`, `network-intelligence` all rendered with `error=False` and `buttons=True`.
- **Interactive Chrome click-through**: **NOT TESTED** — Chrome remote debugging (`DevToolsActivePort`) is not enabled on this host.

### 9. Security (Master Section 12)
- **Login (`GET /api/v1/auth/me`)**: **NOT BUILT** (`404`)
- **Roles (analyst / supervisor / auditor)**: **NOT BUILT**
- **Masking & Reveal logging (`POST /accounts/{id}/reveal`)**: **NOT BUILT**
- **Audit tamper check (HMAC chain)**: **NOT BUILT**
- **Rate limits**: **NOT BUILT** (`0` rate-limiter matches in `backend/app/`)
- **Invalid uploads (`POST /api/v1/data/ingest` with bad CSV)**: **PASS** (`400 Bad Request`)
- **Secrets in git (`git ls-files` scan)**: **PASS** (`0` secrets, no `.env` tracked)
- **`pip-audit`**: **PASS** (`No known vulnerabilities found`)
- **`npm audit`**: **PASS** (`0 vulnerabilities` across 203 dependencies)

### 10. Speed
- `load_data('data/generated')` (2,000 accounts, 23,104 txns): **`143.62 ms`**
- `POST /api/v1/data/ingest` (15 rows): **`32.69 ms`**
- `run_detection` (2,000 accounts): **`11,025.12 ms` (11.03 s)**
- `evaluate` (2,000 accounts): Rules **`4,226.78 ms`**, Model **`9,815.37 ms`**
- Frontend HTML page load (`http://127.0.0.1:5173/`): **`91.93 ms`**

---

## 3. Top 10 Problems Ordered by Demo Risk

| Rank | Problem | Demo Risk | Owner Laptop |
|---:|---|---|---|
| 1 | **Golden Hour Rescue (`GET /api/v1/rescue/{id}` & FIFO hold suggestions) is `404` / not built** — core P0 demo feature | Critical | **Normal (Backend) + MacBook (Frontend)** |
| 2 | **Analyst sign-off / Hold approval (`POST /api/v1/holds/{id}/decision`) is `404`** — frontend only saves to `localStorage` | Critical | **Normal (Backend) + MacBook (Frontend)** |
| 3 | **Metrics UI (`frontend/Tools.jsx:567`) says `"pending evaluation"`** instead of showing real `evaluate()` precision/recall/F1 | High | **Normal (Backend) + MacBook (Frontend)** |
| 4 | **`USE_MOCK_ML` defaults to `True` in `backend/app/core/config.py:41`** — starting backend without env var silently uses mock rules | High | **Normal (Backend)** |
| 5 | **Auth, Roles, Masking & HMAC Audit Log (Section 12) are `404` / not built** | High | **Normal (Backend) + MacBook (Frontend)** |
| 6 | **"Could this be innocent?" (`detection/innocent.py`) is not exposed in backend API or frontend Case view** | Medium | **Normal (Backend) + MacBook (Frontend)** |
| 7 | **Beat the System (`POST /api/v1/sandbox/simulate`) is `404` / not built** | Medium | **Normal (Backend) + MacBook (Frontend)** |
| 8 | **Case Autopilot (`Tools.jsx`) uses static templates instead of `/api/v1/cases/{id}/summary` (Gemini/Ollama)** | Medium | **Normal (Backend) + MacBook (Frontend)** |
| 9 | **Sleeper Watchlist (`GET /api/v1/watchlist`) & Ring DNA (`detection/rings.py`) are not wired to backend/frontend** | Medium | **Normal (Backend) + MacBook (Frontend)** |
| 10 | **`detection/tests/fixtures/accuracy/` is missing & `roc_auc=0.999` synthetic data is slightly too easy** | Low-Med | **Gaming (Data & ML)** |
