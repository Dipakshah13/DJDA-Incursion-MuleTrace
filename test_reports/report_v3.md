# MuleTrace India — End-to-End Verification Report (v3)

**Branch:** `fix-all` (not merged to `main`)  
**Database:** Local PostgreSQL `16.16` on `127.0.0.1:5432` (no Docker, no WSL)  
**Audit Date:** 2026-12-31

---

## 1. Summary Table

| Area | Status | Proof / Notes |
|---|---|---|
| 1. PostgreSQL 16 (`localhost` only, non-superuser `muletrace_app`, `muletrace` + `muletrace_test`, no SQLite fallback) | **PASS** | `SHOW listen_addresses` → `localhost`; `rolsuper` → `False`; `28/28` backend tests passed on `muletrace_test`; `7` alerts persisted across uvicorn restart |
| 2. Portability (Windows & macOS scripts, `README.md`, one-command model rebuild) | **PASS** (Windows) / **NOT TESTED** (macOS) | `scripts/setup_windows.ps1`, `scripts/start_windows.ps1`, `scripts/setup_macos.sh`, `scripts/start_macos.sh`, `README.md`; macOS not tested on Windows host |
| 3a. Auth, TOTP, Lockout, Logout, Expiry (Playwright visible browser) | **PASS** | Wrong password alert, 6th-attempt lockout (`locked`), analyst login, 15-min expiry (`401`), supervisor wrong/valid TOTP |
| 3b. JSON (`accuracy`) + CSV (`synthetic_transactions`) import with clean reset | **PASS** | DB count `298` after JSON import → `15` after CSV import (no mixing) |
| 3c. Rescue (`CMP901`–`CMP903` & `CMP001`) | **PASS** | `CMP001`: `82000/18000`; `CMP901`: `30000/70000`; `CMP902`: `40000/50000`; `CMP903`: `25000/25000` (`test_rescue.py`) |
| 3d. Role checks (Analyst `403`, Supervisor `200`) | **PASS** | Analyst direct API `/holds/H_TEST/decision` → `403`; Supervisor approves hold in `test_rescue.py` → `200` |
| 3e. PII Masking, Reveal, Audit Log & Tamper Check | **PASS** | Masked `/accounts`, Reveal with reason logs `REVEAL_PII`, Verify → `Chain intact`; tamper check → `valid: False, broken_at: 1` (`test_security.py`) |
| 3f. Beat the System (default + extreme `100%` cashout) | **PASS** | UI `Run simulation` → `Recoverable`; extreme `cashout_percent=100` → `recoverable=0` |
| 3g. Case Summary (`template` fallback & ID validation) | **PASS** | `POST /api/v1/cases/{id}/summary` → `source: template`; invented ID rejected in `test_sandbox_summary.py` |
| 3h. All 9 UI Routes, Search, Filter, Graph, 0 5xx errors | **PASS** | All 9 routes rendered in visible Chromium (`1366x768`) with `0` 5xx responses |
| 4. Metrics Consistency | **PASS** | Canonical `evaluate()` metrics (`Rules F1=0.3594` vs `Model F1=0.8739, FAR=0.0`) shown in app & explained below |
| 5a. Caddy HTTPS (`https://localhost:8443`) | **PASS** | Caddy running; Playwright loaded `https://localhost:8443/#security` cleanly |
| 5b. Windows Firewall Rules | **PASS** | Inbound TCP `8443` rule `"MuleTrace HTTPS Proxy"` active (`Enabled=True`, `Action=Allow`, `PrimaryStatus=OK`); Firewall enabled on Domain/Private/Public |

---

## 2. Metrics Consistency Explanation (Item 4)
`report_v2.md` showed two metric sets because:
1. **`detection/artifacts/metrics.json` (`model.py` raw `test_metrics`)**: `P=0.9365, R=0.8806, F1=0.9077, ROC-AUC=0.9973` — evaluates raw `XGBoost` calibrated probability `>= 0.50` across all 425 test-split accounts.
2. **`evaluate()` (`detection/evaluate.py`, canonical app metrics)**: `Rules (P=0.2434, R=0.6866, F1=0.3594, FAR=0.3994)` vs. **`Model (P=1.0, R=0.7761, F1=0.8739, FAR=0.0)`** — evaluates the full `run_detection()` pipeline (including the `in_count + out_count > 0` active-account gate that prevents zero-transaction accounts from being alerted).
- **Single canonical set displayed in the app (`/api/v1/metrics/model` → `Tools.jsx`)**: `evaluate()` (`Model F1 = 87.4%, FAR = 0.0%` vs `Rules F1 = 35.9%, FAR = 39.9%`).

---

## 3. How to Start & Demo Steps
1. **Start Backend & Frontend**:
   ```powershell
   .\scripts\start_windows.ps1
   ```
   *(Or on macOS: `./scripts/start_macos.sh`)*
2. **Start Caddy HTTPS** (optional):
   ```powershell
   caddy run --config Caddyfile
   ```
   Open `https://localhost:8443/` (or `http://127.0.0.1:5173/`).
3. **Demo Flow**:
   - `#import-data` → drop `synthetic_transactions.csv` or JSON → runs `detection/` on PostgreSQL 16.
   - `#overview` & `#cases` → inspect priority queue, risk, confidence, and ML/rule signals.
   - `#security` → sign in as `analyst` (see masked PII, reveal with reason) → sign out → sign in as `supervisor` with TOTP → verify HMAC audit chain (`Chain intact`).
   - `#rescue` → inspect FIFO Golden Hour recoverable amount & approve/reject holds.
   - `#sandbox` → run Beat the System simulation.
