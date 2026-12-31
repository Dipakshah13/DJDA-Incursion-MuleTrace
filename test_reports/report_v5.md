# MuleTrace India — Final Verification Report (`report_v5.md`)

**Branch:** `fix-all` (not merged into `main`)  
**Thresholds & Model:** Unchanged (no retraining or threshold tuning performed)  
**Database:** Local PostgreSQL 16.16 (`127.0.0.1:5432`, DB `muletrace` & test DB `muletrace_test`)

---

## 1. Complaint-Linked Cases (`backend/app/services/trace.py`, `holds.py`, `frontend/Rescue.jsx`)
- **PASS** — `trace_complaint()` tracks `disputed_inflow_by_account` and `disputed_order` for every internal account that disputed funds passed through, including accounts whose disputed funds were already sent on (`disputed_balance == 0`).
- **PASS** — `get_rescue_plan()` returns `complaint_linked_accounts` with `label: "Linked to complaint"` regardless of model risk score, keeps it completely separate from `Alert` rows and model metrics, marks non-flagged `merchant`/`payroll` accounts with `looks_genuine_merchant: true` and `review_status: "Review (likely genuine merchant/payroll)"`, and sets `max_hold_amount = disputed_balance` (never suggesting or approving a hold above the remaining disputed balance).
- **PASS** — `frontend/Rescue.jsx` renders the **Linked to Complaint** panel with the `"Linked to complaint"` badge, merchant review indicator, received/balance amounts, and max hold.
- **Proof:** `backend/tests/test_rescue.py::test_complaint_linked_accounts_and_merchant_review_separate_from_alerts` **PASSED** (3/3 rescue tests passed in `1.52s`).

---

## 2. Complaint Trace on Slow Mules & 7-Hop Chains (`test_reports/verify_complaint_trace.py`)
Executed on `muletrace_test` (`TEST_DATABASE_URL`):
- **Slow mules (6h–48h delays, 10 pairs = 20 true mules, seed 301):** `mules_reached=20/20`, `honest_listed=0`
- **7-hop chains (5 chains = 35 true mules, seed 302):** `mules_reached=35/35`, `honest_listed=0`

---

## 3. Accuracy Fixtures (`detection/tests/fixtures/accuracy/`)
Ran the existing model without tuning (`test_reports/run_accuracy_and_eval.py`, full table in `test_reports/accuracy_after.md`):
- **Alerted (`yes`):** `ACC9101` (`99`, `PASS_THROUGH`), `ACC9102` (`96`, `PASS_THROUGH,SHARED_DEVICE`), `ACC9103` (`95`, `PASS_THROUGH,SHARED_DEVICE`), `ACC9104` (`100`, `PASS_THROUGH,SHARED_DEVICE`), `ACC9111` (`99`, `PASS_THROUGH,FAN_OUT`), `ACC9112` (`95`, `PASS_THROUGH,SHARED_DEVICE`), `ACC9113` (`91`, `SHARED_DEVICE`), `ACC9121` (`99`, `PASS_THROUGH,SHIFT`), `ACC9122` (`97`, `PASS_THROUGH,SHIFT`), `ACC9123` (`87`, `SHIFT`).
- **Sleeper / Not alerted (`no`):** `ACC9114` (`4`, `SHARED_DEVICE`), `ACC9001`–`ACC9003` (`0`), `ACC9201`–`ACC9226` (`0`), `ACC9900` (`0`).
- **Review tier (`30 <= risk < 50`):** `0` accounts.

---

## 4. Current `evaluate()` Metrics & App Display
Ran `evaluate(load_data(Path("data/generated")))` and verified `GET http://127.0.0.1:8000/api/v1/metrics/model` (consumed by `frontend/Tools.jsx` `Model insights`):
- **Model:** Precision `1.0` (`100.0%`), Recall `0.7692` (`76.9%`), F1 `0.8696` (`87.0%`), False-alert rate `0.0` (`0.0%`)
- **Rules only:** Precision `0.1786` (`17.9%`), Recall `0.5769` (`57.7%`), F1 `0.2727` (`27.3%`), False-alert rate `0.3823` (`38.2%`)

---

## 5. Real-Browser Gemini Summary & Tampered Test DB Verify (`test_reports/e2e/test_browser_e2e.py::test_v5_gemini_ui_and_tamper_verify`)
- **PASS (`18.14s` in visible Chromium over `https://localhost:8443`):**
  1. Imported full accuracy JSON bundle on `#import-data`.
  2. Verified `Linked to Complaint` section on `#rescue`.
  3. Opened `#cases`, clicked `Open case`, clicked `Case Autopilot`, and observed `Source: gemini` in the UI (`POST /api/v1/cases/*/summary` returned HTTP `200`).
  4. Logged in as `supervisor` (with TOTP) on `#security`, tampered an `audit_log` row on `muletrace_test`, clicked **`Verify Chain`**, and observed **`Broken at entry`** in the UI before cleaning up `muletrace_test`.

---

## 6. Full Test Reruns
- **Detection suite (`.\.venv\Scripts\python.exe -m pytest detection/tests -v`):** **PASS** — `29 passed in 41.65s`.
- **Backend suite on `muletrace_test` (`.\.venv\Scripts\python.exe -m pytest tests -v`):** **PASS** — `29 passed in 31.70s`.
