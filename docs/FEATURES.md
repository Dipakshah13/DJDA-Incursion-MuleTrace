# MuleTrace India — Features, Impact & Benefits

This document explains every feature of **MuleTrace India** in simple language: **what it does**, **how it works behind the scenes**, **why it has real-world impact**, and **who benefits**.

---

## 1. Golden Hour FIFO Money Rescue (`#rescue`)

### What it does
When a fraud victim reports a scam, **MuleTrace India** traces the stolen money forward through every downstream bank account using **FIFO (First-In, First-Out)** accounting and tells investigators exactly how much money is **Disputed**, **Can still be held**, and already **Cashed out**.

### How it works
- Investigators pick an existing complaint (`CMP001`–`CMP015`) or file a new one via the **Lodge a Victim Complaint** form.
- Starting from the victim's disputed transaction (`txn_id`), the backend walks chronologically through all outgoing transfers from each receiving account.
- It verifies an accounting invariant (`recoverable + cashed_out == disputed`) and generates **Hold Suggestions** for accounts still holding part of the stolen funds.
- Only a **`supervisor`** can approve or reject a hold (`analyst` gets `403 Forbidden`).

### Real-World Impact & Benefits
- **Speed during the Golden Hour:** Fraudsters cash out within 10–30 minutes; manual spreadsheet tracing takes hours. FIFO tracing gives exact freeze targets in seconds.
- **Zero Guesswork:** Separates *"accounts the stolen money actually touched"* from general ML alerts so banks don't accidentally freeze innocent accounts.

---

## 2. Hybrid ML Mule-Ring Detection, Legit Shield & SHAP (`#cases`)

### What it does
Automatically scans ingested accounts and transfers to score mule-account risk (`0–100`, `LOW / MEDIUM / HIGH`), groups coordinated accounts into **Mule Ring DNA** clusters, protects legitimate high-volume merchants (**Legit Shield**), and shows **why** each account was flagged.

### How it works
- **Feature Engineering (`detection/features.py`):** Computes velocity, fan-in/fan-out ratios, rapid pass-through timing, Baseline-vs-Now behavioural shifts, and shared device/beneficiary links.
- **Hybrid Scoring (`detection/anomaly.py`, `model.py`, `rules.py`):** Combines **deterministic rules**, **Isolation Forest** (unsupervised anomaly scores), and calibrated **XGBoost**.
- **Legit Shield (`detection/innocent.py`):** Separates consistently busy genuine accounts (such as merchants or payroll accounts) from sudden pass-through mule shifts to reduce false-alert overload.
- **Mule Ring DNA & Confidence (`detection/rings.py`, `scoring.py`):** Fingerprints ring structure and computes **Evidence Confidence** alongside the risk score, plus **SHAP** drivers and benchmark evaluation (`detection/evaluate.py` / `/api/v1/metrics/model`).

### Real-World Impact & Benefits
- **Catches Coordinated Rings, Not Just Single Outliers:** Detects splitting/layering patterns that simple threshold rules miss.
- **Fewer False Alerts on Genuine Merchants:** **Legit Shield** prevents alert fatigue on busy legitimate accounts.
- **Explainable & Compliant:** Risk scores are clearly framed as **review priority** (not proof of fraud), giving investigators transparent reasons they can defend.

---

## 3. Network Storyboard & Interactive Cytoscape Graph (`#money-trail` & `#import-data`)

### What it does
Turns raw transaction rows into an interactive **Network Storyboard** (`Receive → Split → Hop → Merge`) showing how money flows from victim → mule hubs → cash-out accounts.

### How it works
- Built with **Cytoscape.js** + **Framer Motion**.
- Offers **Spread** (force-directed), **Flow**, and **Orbit** layouts with smooth zoom/fit animations.
- Automatically highlights **pass-through hubs** (accounts with multiple inflows and outflows) and caps dense datasets at **45 transfers** in the preview so labels never overlap.
- **Click Context:** Clicking any account node shows total `₹` **Received**, `₹` **Sent**, and clickable neighbor chips; clicking any arrow shows `transaction_id`, `sender → receiver`, `₹ amount`, `channel`, and `timestamp`.

### Real-World Impact & Benefits
- **Instant Visual Clarity:** An investigator can understand a 10-account layering ring in 5 seconds instead of reading 50 rows of SQL/CSV output.

---

## 4. Case Autopilot & PDF Investigation Reports (`#cases` & `#evidence`)

### What it does
Generates a plain-English investigation summary for any alert in one click and lets investigators export a formatted **PDF Report**.

### How it works
- **Case Autopilot** (`POST /api/v1/cases/{alert_id}/summary`) pulls the alert's stored risk score, ML signals, and actual related transactions from PostgreSQL.
- Uses a resilient 3-tier fallback: **Gemini** (if `GEMINI_API_KEY` is configured) → **Local Ollama** → **Built-in Evidence Template** (`source: "template"`), ensuring it never invents transactions or breaks offline.
- **PDF Export** packages the case summary, risk drivers, and evidence trail for sharing with law enforcement or compliance teams.

### Real-World Impact & Benefits
- **Saves 20–30 Minutes per Case:** Eliminates repetitive report-writing while keeping every claim grounded in stored database records.

---

## 5. Beat the System — Real-Time Adversarial Simulator (`#sandbox`)

### What it does
Lets investigators and judges stress-test the detector by simulating fraud rings **in memory** using live sliders (**Amount**, **Splits**, **Hops**, **Delay**, **Cash-out %**, **Shared Device**).

### How it works
- Moving any slider triggers `POST /api/v1/sandbox/simulate` (debounced `280ms`).
- The backend builds a synthetic ring in memory, runs the real detection pipeline, and returns **Caught accounts**, **Missed accounts**, **Recoverable `₹`**, and **Graph nodes/edges**.
- Renders the live **Cytoscape graph** right below the metrics—never touching the real PostgreSQL database.

### Real-World Impact & Benefits
- **Proves Model Resilience Live:** Lets teams discover blind spots (e.g., *"What if a fraudster splits across 6 accounts with 60-minute delays and no shared device?"*) before real attackers exploit them.

---

## 6. 1-Click Demo Loader & Validated Ingestion (`#import-data`)

### What it does
Populates the entire platform in **1 click** using `POST /api/v1/data/load-demo`, or lets investigators upload their own CSV/JSON files (`POST /api/v1/data/ingest`).

### How it works
- **1-Click Demo:** Extracts a connected **350-transfer slice** from `data/generated/transactions.csv` centered around all 15 complaints in `data/generated/complaints.csv` (`CMP001`–`CMP015`), runs ML detection, and seeds the complaints automatically.
- **Custom Upload:** Validates required columns, rejects negative amounts or bad timestamps with row-level reasons, prevents duplicate `transaction_id` imports, and auto-creates missing `Account` rows.

### Real-World Impact & Benefits
- **Zero-Friction Judging & Testing:** Anyone opening the deployed link can experience the full platform in 1 click without needing local CSV files.

---

## 7. Privacy-First PII Masking, RBAC & HMAC Audit Chain (`#security`)

### What it does
Protects sensitive customer PII by masking account names/numbers by default, enforcing role permissions, and recording every sensitive action in a tamper-evident **HMAC audit chain**.

### How it works
- **Auth & Roles:** Uses **Argon2** password hashing (`argon2-cffi`), `HttpOnly` session cookies, and optional **TOTP 2FA** for `supervisor` (toggleable via `DEMO_NO_TOTP=true` for public demos).
- **Reason-Logged Reveal:** Analysts see masked PII (`****1234`) until they submit a valid investigation reason (`POST /api/v1/accounts/{id}/reveal`).
- **Tamper-Evident Audit:** Every login, reveal, and hold decision is chained with an HMAC hash (`AUDIT_KEY`). Clicking **Verify Chain** (`GET /api/v1/audit/verify`) confirms no audit row was altered.

### Real-World Impact & Benefits
- **Bank-Grade Governance:** Prevents insider snooping on customer PII and provides a cryptographically verifiable trail for RBI/compliance audits.

---

## Summary Impact Table

| Feature | Before MuleTrace India | With MuleTrace India |
| --- | --- | --- |
| **Tracing Stolen Funds** | Manual spreadsheet lookups (hours) | Instant **FIFO Golden Hour** trace + hold amounts (seconds) |
| **Mule Ring Detection** | Static rules with high false positives | **Hybrid XGBoost + Isolation Forest + SHAP** drivers |
| **Network Understanding** | Flat transaction tables | **Interactive Cytoscape graph** with `₹` click context |
| **Case Reporting** | Manual copy-paste into Word/PDF | **Case Autopilot** summary + 1-click **PDF Export** |
| **PII & Audit Safety** | Plaintext data, editable logs | **Masked PII**, RBAC holds, **HMAC-verified** audit chain |

