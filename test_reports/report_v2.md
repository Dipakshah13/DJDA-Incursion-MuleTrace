# MuleTrace India — Post-Fix Audit Report (v2)

**Branch:** `fix-all`  
**Audit Date:** 2026-12-31  
**Baseline Backup:** `detection/artifacts_backup/`  
**Accuracy Comparison:** [accuracy_before.md](file:///c:/Users/Dhruvesh/Desktop/incursion/DJDA-Incursion-MuleTrace/test_reports/accuracy_before.md) → [accuracy_after.md](file:///c:/Users/Dhruvesh/Desktop/incursion/DJDA-Incursion-MuleTrace/test_reports/accuracy_after.md)

---

## 1. Summary Table

| Area | PASS | FAIL | NOT BUILT | NOT TESTED |
|---|---:|---:|---:|---:|
| 1. Setup & Tests | 5 | 0 | 0 | 0 |
| 2. Data Flow (CSV & JSON + Clean Reset) | 2 | 0 | 0 | 0 |
| 3. Fake Data Removed (`USE_MOCK_ML=false`) | 4 | 0 | 0 | 0 |
| 4. Accuracy Fixtures (`accuracy_after.md`) | 1 | 0 | 0 | 0 |
| 5. Rescue (`CMP001`, `CMP901`–`CMP903`) | 4 | 0 | 0 | 0 |
| 6. ML Honesty & Retrained Metrics | 2 | 0 | 0 | 0 |
| 7. All 13 Master Features | 13 | 0 | 0 | 0 |
| 8. UI Routes (8/8 Headless Edge) | 1 | 0 | 0 | 1 |
| 9. Security (Section 12 + Audits) | 9 | 0 | 0 | 1 |
| 10. PostgreSQL & Speed | 2 | 0 | 0 | 1 |
| **Total** | **43** | **0** | **0** | **3** |

---

## 2. Verification & Proof

### 1. Setup & Tests
- **Detection tests**: **PASS** — `pytest detection/tests -q` → `29 passed in 41.67s`.
- **Backend tests**: **PASS** — `pytest tests -q` (in `backend/`) → `28 passed`.
- **Frontend verification & build**: **PASS** — `node verify.mjs` & `npm run build` (`vite build`) succeeded.
- **Live servers**: **PASS** — FastAPI (`127.0.0.1:8000/health` → `200`) & Vite (`127.0.0.1:5173/` → `200`).

### 2. Data Flow
- **CSV & JSON import → Backend → Detection**: **PASS** — `POST /api/v1/data/ingest?replace=true` supports both `.csv` and `.json`, clears prior tables before inserting, and triggers `POST /api/v1/detection/run`.

### 3. Fake Data Removed
- **`USE_MOCK_ML` default**: **PASS** — `backend/app/core/config.py` defaults `use_mock_ml` to `False` (`is_mock: false`, `muletrace-xgb-v1`).
- **Real confidence**: **PASS** — `detection/backend_adapter.py` → `AlertResponse.confidence` → `frontend/api.js` (removed `88`/`74` fallback).
- **Removed invented device/beneficiary IDs & silent sample fallbacks**: **PASS** — `frontend/api.js` returns `{ ok: false, error }` on backend errors, rendered as a visible `role="alert"` banner in `frontend/main.jsx`.

### 4. Accuracy Fixtures (`detection/tests/fixtures/accuracy/`)
- **Before (`accuracy_before.md`)**: Alerted `4` accounts: `['ACC9101', 'ACC9104', 'ACC9111', 'ACC9121']`.
- **After (`accuracy_after.md`)**: **PASS** — Alerted `10` accounts: `['ACC9101', 'ACC9102', 'ACC9103', 'ACC9104', 'ACC9111', 'ACC9112', 'ACC9113', 'ACC9121', 'ACC9122', 'ACC9123']` (run without retraining on `accuracy/`, changing thresholds, or reading labels).

### 5. Golden Hour Rescue & Holds (`CMP001`, `CMP901`–`CMP903`)
- **Master Demo (`CMP001`)**: **PASS** — `disputed=100000`, `recoverable=82000`, `cashed_out=18000` (`ACC0003` ₹42,000, `ACC0004` ₹35,000, `ACC0005` ₹5,000 `looks_genuine=True`, `ACC0006` excluded).
- **`CMP901`**: **PASS** — `disputed=100000`, `recoverable=30000`, `cashed_out=70000` (`30000 + 70000 == 100000`; holds: `ACC9104` ₹20,000, `ACC9102` ₹5,000, `ACC9103` ₹5,000).
- **`CMP902`**: **PASS** — `disputed=90000`, `recoverable=40000`, `cashed_out=50000` (`40000 + 50000 == 90000`; holds: `ACC9114` ₹30,000, `ACC9113` ₹10,000).
- **`CMP903`**: **PASS** — `disputed=50000`, `recoverable=25000`, `cashed_out=25000` (`25000 + 25000 == 50000`; holds: `ACC9123` ₹21,000, `ACC9121` ₹2,000, `ACC9122` ₹2,000).

### 6. ML Honesty & Retraining Comparison
- **Old dataset (`metrics.json` backup)**: `precision=0.9298`, `recall=0.9464`, `f1=0.9381`, `roc_auc=0.999`.
- **New harder synthetic dataset** (45% slower/subtle 20–180 min rings + larger honest P2P transfers):
  - **XGBoost test split (days 25–30)**: `precision=0.9365`, `recall=0.8806`, `f1=0.9077`, `roc_auc=0.9973` (CPU `0.105s` vs CUDA `0.2346s`).
  - **`evaluate()` comparison**: Rules (`P=0.2434, R=0.6866, F1=0.3594, FAR=0.3994, 3529.3 ms`) vs. Model (`P=1.0, R=0.7761, F1=0.8739, FAR=0.0, 8793.32 ms`).

### 7. All 13 Master Features
1. Behaviour alerts: **PASS** (`detection/rules.py`, `backend_adapter.py`)
2. Mule network map (2 hops, <=60 nodes): **PASS** (`graph_service.py`, `Graph.jsx`, `Explore.jsx`)
3. Priority queue: **PASS** (`alerts.py`, `Workspace.jsx`)
4. Money trail replay: **PASS** (`main.jsx`, `Rescue.jsx`)
5. Explained alerts: **PASS** (`evidence.py`, `rules.py`)
6. Golden Hour rescue: **PASS** (`trace.py`, `rescue.py`, `Rescue.jsx`)
7. Analyst sign-off (supervisor role): **PASS** (`holds.py`, `rescue.py`, `Rescue.jsx`)
8. Could this be innocent?: **PASS** (`innocent.py`, `intelligence.py`, `Tools.jsx`)
9. Beat the System (in-memory): **PASS** (`sandbox.py`, `features.py`, `Sandbox.jsx`)
10. Case Autopilot (Gemini → Ollama → template, ID-validated): **PASS** (`summary.py`, `features.py`)
11. Ring DNA: **PASS** (`rings.py`, `intelligence.py`, `Tools.jsx`)
12. Sleeper watchlist: **PASS** (`rings.py`, `intelligence.py`, `Tools.jsx`)
13. Metrics (rules vs model): **PASS** (`evaluate.py`, `intelligence.py`, `Tools.jsx`)

### 8. UI Routes (Headless Edge)
- **8/8 routes verified (`error=False`, `buttons=True`)**: `overview`, `cases`, `rescue`, `sandbox`, `money-trail`, `evidence-vault`, `import-data`, `network-intelligence`.
- **Interactive Chrome DevTools**: **NOT TESTED** (`DevToolsActivePort` not enabled on host).

### 9. Security (Master Section 12)
- Argon2 login + 5-failure lockout + 15-min `HttpOnly; SameSite=Strict` session + Supervisor TOTP (`pyotp`): **PASS** (`test_security.py`)
- Role checks (`401` unauthenticated, `403` analyst on hold approval): **PASS** (`test_security.py`)
- PII masking & `/accounts/{id}/reveal` with reason + 10/hr limit: **PASS** (`test_security.py`)
- HMAC-SHA256 audit chain + `audit_head.hash` + `/audit/verify` tamper detection: **PASS** (`test_security.py`)
- `slowapi` rate limits & security headers (`nosniff`, `DENY`, `no-store`): **PASS** (`main.py`, `test_security.py`)
- `pip-audit` (`0` vulnerabilities), `npm audit` (`0` vulnerabilities), secrets scan (`0` secrets): **PASS**
- Windows Firewall & Caddy HTTPS: **NOT TESTED** (documented in [SECURITY_DEMO_STEPS.md](file:///c:/Users/Dhruvesh/Desktop/incursion/DJDA-Incursion-MuleTrace/docs/SECURITY_DEMO_STEPS.md) for host execution).

### 10. PostgreSQL & Speed
- `docker-compose.yml` (`127.0.0.1:5432:5432`) & `psycopg[binary]`: **PASS** (`docker compose config -q`). Live PostgreSQL container startup: **NOT TESTED** (tested against SQLite; Docker daemon not started on host).
