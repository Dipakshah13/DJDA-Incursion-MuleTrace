# MuleTrace India — Complete Project & Operations Guide

This guide explains **everything MuleTrace India does**, how each component works under the hood in simple terms, and how to operate or deploy the platform.

---

## 1. The Problem & Our Solution

### What happens in a real mule-account fraud?
1. A fraudster tricks a victim into sending money (via UPI, IMPS, or NEFT).
2. Within minutes, the stolen money is **split** across multiple "mule" bank accounts and **bounced across several hops** (layering) to confuse investigators.
3. Finally, the money is **cashed out** at an ATM or external account.

### How MuleTrace India solves it
MuleTrace India gives cybercrime and fraud teams a single workspace to:
- **Detect** coordinated mule rings using a hybrid ML pipeline (Rules + Isolation Forest + XGBoost + SHAP).
- **Visualize** how money moves between accounts with an interactive Cytoscape.js graph.
- **Trace & Rescue** stolen funds during the **Golden Hour** using FIFO (First-In, First-Out) tracing so supervisors can freeze remaining balances before cash-out.
- **Audit** every investigator action with PII masking and a tamper-evident HMAC audit log.

---

## 2. High-Level Architecture & Data Flow

```mermaid
flowchart TB
    subgraph Client["Frontend (React + Vite)"]
        SEC_UI["#security\nLogin, Masking & Audit"]
        IMP_UI["#import-data\nCSV/JSON Upload & Graph"]
        CASE_UI["#cases & #money-trail\nAlerts, Graph & Autopilot"]
        RES_UI["#rescue\nLodge Complaint & Holds"]
        SBX_UI["#sandbox\nBeat the System"]
    end

    subgraph Server["Backend (FastAPI)"]
        AUTH["Security Service\nArgon2 + Sessions + HMAC"]
        ING["Ingestion Service\nPandas Validation + Dedup"]
        ML_AD["ML Adapter\nExternalMLAdapter / Mock"]
        GRAPH["Graph Service\nBFS Network Builder"]
        HOLDS["Rescue & Holds\nFIFO Money Tracer"]
        SUMM["Case Autopilot\nGemini / Ollama / Template"]
    end

    subgraph ML["Detection Engine (detection/)"]
        FEAT["Feature Engineering\nVelocity, Fan-in/out, Shared Device"]
        MODEL["XGBoost + Isolation Forest\n+ SHAP Explanations"]
    end

    PG[("PostgreSQL 16\naccounts, transactions, alerts,\nevidence, complaints, holds, audit_log")]

    SEC_UI <--> AUTH
    IMP_UI <--> ING
    CASE_UI <--> GRAPH
    CASE_UI <--> SUMM
    RES_UI <--> HOLDS
    SBX_UI <--> ML_AD

    ING --> PG
    AUTH --> PG
    GRAPH --> PG
    HOLDS --> PG
    SUMM --> PG
    ML_AD <--> FEAT --> MODEL
```

---

## 3. Database Schema (PostgreSQL 16)

All data is persisted in PostgreSQL 16 via SQLAlchemy ORM models (`backend/app/database/models.py`):

```mermaid
erDiagram
    ACCOUNTS ||--o{ TRANSACTIONS : "sender / receiver"
    ACCOUNTS ||--o{ ALERTS : "flagged in"
    ALERTS ||--o{ EVIDENCE : "explained by"
    ACCOUNTS ||--o{ COMPLAINTS : "victim_account"
    COMPLAINTS ||--o{ HOLDS : "generates"

    ACCOUNTS {
        string account_id PK
        string account_holder
        string account_type
        string account_number
        float risk_score
        string risk_level
        boolean is_flagged
    }

    TRANSACTIONS {
        string transaction_id PK
        string sender_account FK
        string receiver_account FK
        float amount
        datetime timestamp
        string channel
        string device_id
    }

    ALERTS {
        string alert_id PK
        string account_id FK
        float risk_score
        string risk_level
        json signals
        string model_version
        string status
    }

    EVIDENCE {
        string evidence_id PK
        string alert_id FK
        string evidence_type
        json related_transaction_ids
        text description
    }

    COMPLAINTS {
        string complaint_id PK
        string victim_account FK
        string txn_id FK
        datetime reported_at
    }
```

---

## 4. Deep Dive Into Every Feature

### A. Security, PII Masking & HMAC Audit Chain (`#security`)
- **Password Hashing:** Uses `argon2-cffi` for strong password verification.
- **Role-Based Access Control (RBAC):**
  - `analyst`: Can inspect masked accounts, reveal PII (with a mandatory reason), view cases/graphs, and lodge complaints. Cannot approve or reject fund holds (`403 Forbidden`).
  - `supervisor`: Can do everything an analyst can do, **plus** approve/reject fund holds and view the audit log.
- **HMAC Audit Chain:** Every sensitive action (login, PII reveal, hold decision) is appended to `audit_log` with a cryptographic HMAC hash chained to the previous entry. Clicking **Verify Chain** recomputes every hash to prove no logs were tampered with.

### B. Data Ingestion & 1-Click Demo (`#import-data`)
- Accepts CSV or JSON transaction files (`POST /api/v1/data/ingest`), **or** populates the app in one click via `POST /api/v1/data/load-demo` (**Load Demo Dataset (1-Click)**).
- `load-demo` extracts a connected **350-transfer slice** from `data/generated/transactions.csv` centered around all 15 complaints in `data/generated/complaints.csv` (`CMP001`–`CMP015`), runs ML detection, and seeds the complaints automatically.
- Required CSV columns: `transaction_id` (`txn_id`), `sender_account` (`sender_id`), `receiver_account` (`receiver_id`), `amount`, `timestamp`.
- Validates every row (positive amount, valid timestamp, non-identical sender/receiver), skips duplicate `transaction_id`s, reports row-level errors clearly, and auto-creates missing `Account` rows.

### C. Hybrid ML Detection & Explainability (`detection/`)
- Computes graph and behavioral features (transaction velocity, fan-in/fan-out ratios, rapid pass-through timing, shared devices).
- Runs **XGBoost + Isolation Forest + Rule signals** and attaches **SHAP** drivers so investigators see *why* an account scored high (risk score = review priority, not proof of fraud).
- Controlled via `USE_MOCK_ML` (`false` = real trained XGBoost model; `true` = `MockMLAdapter` fallback).

### D. Interactive Money-Flow Graph (`#money-trail` & `#import-data`)
- Built with **Cytoscape.js** (`frontend/Explore.jsx`).
- Supports **Spread** (force-directed), **Flow**, and **Orbit** layouts with smooth animations and zoom controls.
- Highlights pass-through mule hubs and lets you click **any account node** (shows received/sent `₹` totals and clickable neighbor chips) or **any transfer arrow** (shows `transaction_id`, `sender → receiver`, `₹ amount`, `channel`, `timestamp`).

### E. Golden Hour FIFO Rescue & Holds (`#rescue`)
- Investigators can **Lodge a Complaint** directly in the UI (with a quick-fill dropdown from stored transactions) or via `POST /api/v1/complaints`.
- The backend runs **FIFO money tracing** from the disputed transaction forward in time and computes:
  - **Disputed:** Total amount stolen from the victim.
  - **Can still be held:** Funds still resting in downstream accounts.
  - **Cashed out:** Funds already withdrawn/exited.
  - **Invariant check:** Verifies `recoverable + cashed_out == disputed`.
- A `supervisor` can approve or reject suggested **holds** on linked accounts.

### F. Case Autopilot (`#cases` / `#evidence`)
- Generates an evidence-grounded investigation summary (`POST /api/v1/cases/{alert_id}/summary`) using **Gemini** (if `GEMINI_API_KEY` is set) → **Ollama** (if running locally) → **built-in template** fallback, plus one-click PDF report export.

### G. Beat the System (`#sandbox`)
- An **in-memory** adversarial simulator (`POST /api/v1/sandbox/simulate`).
- Moving any slider (**Amount**, **Splits**, **Hops**, **Delay**, **Cash-out %**, **Shared device**) automatically re-runs the detector in memory (`280ms` debounce) and updates both the **Caught / Missed / Recoverable** metrics and the live **Cytoscape graph** without modifying PostgreSQL.

---

## 5. Step-by-Step Operator Walkthrough (5-Minute Demo Flow)

1. **Security & Login (`#security`):** Click **Use Analyst** → **Sign in** (`analyst` / `Analyst@2027`) to see masked accounts, reveal an account with a mandatory reason (logged to the **HMAC audit chain**), and verify that an analyst cannot approve holds (`403`). *(With `DEMO_NO_TOTP=true`, **Use Supervisor** also signs in with 1 click; when `DEMO_NO_TOTP=false`, TOTP 2FA is enforced.)*
2. **Import Data (`#import-data`):** Click **Load Demo Dataset (1-Click)** (or drop any CSV/JSON). It loads a connected **350-transfer slice** from `data/generated/transactions.csv`, runs ML detection, seeds complaints `CMP001`–`CMP015`, and renders an interactive Cytoscape graph (capped at 45 transfers for clarity—click any account or arrow for `₹` context).
3. **Cases, Money Trail & Case Autopilot (`#cases` & `#money-trail`):** Open any flagged case, inspect the 2-hop mule network graph with per-account `₹` totals and SHAP drivers, click **Case Autopilot** for an evidence-grounded summary (`Gemini → Ollama → template` fallback), or export a **PDF Report**.
4. **Golden Hour Rescue (`#rescue`):** Pick **`CMP001`** (from `CMP001`–`CMP015`) or file a new one via **Lodge a Victim Complaint**. Inspect **Disputed**, **Can still be held**, **Cashed out**, and the **Linked to Complaint** list, then switch to **`supervisor`** and approve a hold.
5. **Beat the System (`#sandbox`) & Audit Verify (`#security`):** Drag the sliders on `#sandbox` to watch the **Caught / Missed / Recoverable** metrics and **live Cytoscape graph** update in real time (in-memory only), then click **Verify Chain** on `#security` to prove HMAC audit log integrity.

---

## 6. Production Deployment (Single-Service on Render)

When `SERVE_FRONTEND=true`, FastAPI serves `frontend/dist` at `/` and `/assets` alongside `/api/v1/*` on one URL:

| Setting | Value |
| --- | --- |
| **Build Command** | `pip install -r requirements.txt && cd frontend && npm install && npm run build` |
| **Start Command** | `cd backend && python -c "from app.database.connection import init_db, SessionLocal; from app.services.security import seed_demo_users; init_db(); db=SessionLocal(); seed_demo_users(db); db.close()" && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| **Key Env Vars** | `SERVE_FRONTEND=true`, `DEMO_NO_TOTP=true`, `USE_MOCK_ML=false`, `DATABASE_URL=...`, `AUDIT_KEY=...` |
| **Keep-Alive** | External 10-minute ping to `/health` via `cron-job.org` |

