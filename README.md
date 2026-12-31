# MuleTrace India

**MuleTrace India** is an end-to-end financial crime investigation and **Golden Hour** money-rescue platform. It helps investigators uncover coordinated mule-account rings, protect legitimate busy merchants (**Legit Shield**), trace stolen funds across hops using FIFO accounting, review explainable ML risk drivers, and place supervisor-approved holds before funds are cashed out.

> **Why It Matters:** India saw **28 lakh** NCRP-reported digital payment frauds in 2025 involving **₹22,931 crore** (*RBI discussion paper, Apr 2026*). Fraudsters split, hop, and cash out stolen funds across mule rings in minutes—far faster than manual record-stitching.

- **Live Demo:** https://djda-incursion-muletrace.onrender.com/
- **API Docs (Swagger):** https://djda-incursion-muletrace.onrender.com/docs
- **Health Check:** https://djda-incursion-muletrace.onrender.com/health
- **Features, Impact & Benefits:** [docs/FEATURES.md](docs/FEATURES.md)
- **In-Depth Architecture & Guide:** [docs/ARCHITECTURE_AND_GUIDE.md](docs/ARCHITECTURE_AND_GUIDE.md)
- **Backend Documentation:** [backend/README.md](backend/README.md)

> **Responsible AI & Privacy Note:** All accounts, transactions, and complaints in this prototype are **100% synthetic**. ML risk scores represent **investigation priority**, not proof of fraud, and account PII is masked by default behind an HMAC-verified audit log.

---

## 60-Second Judge's Quick Tour

1. **Security & Login (`/#security`):** Visit https://djda-incursion-muletrace.onrender.com/#security, click **Use Analyst** → **Sign in** (`analyst` / `Analyst@2027`) to see masked accounts, reveal an account with a reason (logged in the HMAC audit chain), and verify analysts cannot approve holds (`403`). *(With `DEMO_NO_TOTP=true`, **Use Supervisor** also signs in with 1 click—no TOTP code needed.)*
2. **Import Data (`/#import-data`):** Click **Load Demo Dataset (1-Click)** (or drop any CSV/JSON). It loads a connected **350-transfer slice** from `data/generated/transactions.csv`, runs ML detection, seeds complaints `CMP001`–`CMP015`, and renders an interactive Cytoscape graph (capped at 45 transfers for clarity—click any account or arrow for `₹` context).
3. **Cases, Money Trail & Case Autopilot (`/#cases` & `/#money-trail`):** Open any flagged case, inspect the 2-hop mule network graph with per-account `₹` totals and SHAP drivers, click **Case Autopilot** for an evidence-grounded summary (`Gemini → Ollama → template` fallback), or export a **PDF Report**.
4. **Golden Hour Rescue (`/#rescue`):** Select **`CMP001`** (from `CMP001`–`CMP015`) or file a new one via **Lodge a Victim Complaint**. Inspect **Disputed**, **Can still be held**, **Cashed out**, and **Linked to Complaint**, then switch to **`supervisor`** (`/#security`) and approve a hold.
5. **Beat the System (`/#sandbox`) & Audit Verify (`/#security`):** Drag the sliders on `/#sandbox` to watch metrics and the **live Cytoscape graph** update in real time (in-memory only), then click **Verify Chain** on `/#security` to confirm HMAC audit log integrity.

---

## Tech Stack

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend_API-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-Frontend-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-ORM-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-ML_Detector-FF6600?style=for-the-badge)
![Cytoscape](https://img.shields.io/badge/Cytoscape.js-Network_Graph-F7B500?style=for-the-badge)

---

## 1. System Architecture

When `SERVE_FRONTEND=true` (used in production on Render), FastAPI serves **both** the built React UI (`frontend/dist`) and the `/api/v1/*` REST API on a single domain—preventing CORS and cookie issues.

```mermaid
flowchart LR
    USER["Investigator / Judge\n(Browser)"]
    UI["React + Vite Frontend\n(Cytoscape.js, Recharts, Framer Motion)"]
    API["FastAPI Backend\n(/api/v1/* + CORS + Rate Limiter)"]

    subgraph Core["Backend Services & ML"]
        ING["Ingestion Service\n(CSV / JSON Validation)"]
        DET["ML Pipeline\n(Rules + Isolation Forest + XGBoost + SHAP)"]
        FIFO["Golden Hour Rescue\n(FIFO Money Tracer & Holds)"]
        SEC["Security & Audit\n(Argon2, TOTP, PII Masking, HMAC Chain)"]
        SBX["Beat the System\n(In-Memory Simulator)"]
    end

    DB[("PostgreSQL 16\n(Accounts, Txns, Alerts, Complaints, Holds, Audit)")]

    USER <-->|"HTTPS"| UI
    UI <-->|"REST JSON + Session Cookie"| API
    API --> ING
    API --> DET
    API --> FIFO
    API --> SEC
    API --> SBX
    ING --> DB
    DET --> DB
    FIFO --> DB
    SEC --> DB
```

---

## 2. End-to-End Investigation Flow

```mermaid
sequenceDiagram
    actor User as Investigator
    participant UI as React UI
    participant API as FastAPI + ML
    participant DB as PostgreSQL 16

    User->>UI: 1. Sign in (#security)
    UI->>API: POST /api/v1/auth/login
    API-->>UI: Session cookie (analyst or supervisor)

    User->>UI: 2. Upload synthetic CSV (#import-data)
    UI->>API: POST /api/v1/data/ingest
    API->>DB: Save Accounts & Transactions
    API->>API: Run ML Detection & SHAP
    API->>DB: Save Alerts & Evidence

    User->>UI: 3. Inspect Cases & Graph (#cases / #money-trail)
    UI->>API: GET /api/v1/alerts & /graph/{account_id}
    API-->>UI: Risk scores, signals, Cytoscape nodes & edges

    User->>UI: 4. Lodge Complaint & Trace (#rescue)
    UI->>API: POST /api/v1/complaints & GET /rescue/{id}
    API-->>UI: Disputed, Holdable, Cashed-out, Hold suggestions

    User->>UI: 5. Test What-If Scenarios (#sandbox)
    UI->>API: POST /api/v1/sandbox/simulate
    API-->>UI: Caught/Missed counts & live graph (in-memory)
```

---

## 3. Key Features at a Glance

| Section / Route | What It Does | Who Can Use It |
| --- | --- | --- |
| **Security & Audit** (`/#security`) | Role-based login, PII masking, reason-logged account reveal, and HMAC audit chain verification | `analyst`, `supervisor`, `auditor` |
| **Import Data** (`/#import-data`) | Drag-and-drop CSV/JSON upload with validation, deduplication, and automatic ML scoring | Authenticated / Demo |
| **Cases & Evidence** (`/#cases`, `/#evidence`) | Ranked alerts, SHAP risk drivers, **Case Autopilot** summary, and PDF report export | `analyst`, `supervisor` |
| **Money Trail Graph** (`/#money-trail`) | Interactive Cytoscape.js graph showing `₹` flow, pass-through hubs, click-context cards, and zoom/spread layouts | `analyst`, `supervisor` |
| **Golden Hour Rescue** (`/#rescue`) | Lodge a victim complaint, run FIFO tracing (`Disputed` / `Can still be held` / `Cashed out`), and approve holds | `supervisor` (holds) |
| **Beat the System** (`/#sandbox`) | Live slider-driven, in-memory mule-ring simulator with real-time Cytoscape graph | Everyone |

### Standout USPs (Built on One Evidence Thread)
- **USP 01 — Mule Ring DNA (`detection/rings.py`):** Fingerprints each coordinated network by shape, size, and shared device/beneficiary links.
- **USP 02 — Network Storyboard (`Explore.jsx`, `api.js`):** Turns raw transfers into a visual `Receive → Split → Hop → Merge` trail with per-account `₹` totals.
- **USP 03 — Case Autopilot (`services/summary.py`):** Generates plain-English case summaries grounded strictly in stored IDs (`Gemini → Ollama → template` fallback).
- **Legit Shield & Calibrated Confidence (`detection/innocent.py`, `scoring.py`):** Protects consistently busy genuine merchants from false alerts while scoring both risk (`0–100`) and evidence confidence.

---

## 4. Quick Demo Credentials

For testing and judging on the `#security` page (one-click fill buttons are built into the UI):

| Role | Username | Password | Permissions |
| --- | --- | --- | --- |
| **Analyst** | `analyst` | `Analyst@2027` | View masked accounts, reveal PII with reason, inspect cases & graphs |
| **Supervisor** | `supervisor` | `Supervisor@2027` | Everything Analyst can do + **Approve / Reject fund holds** + view audit log |

*(When `DEMO_NO_TOTP=true` is set in the environment, Supervisor login works without a 6-digit Authenticator code.)*

---

## 5. Local Setup (Windows & macOS)

> **Prerequisites:** Python 3.12+, Node.js 20+, and **PostgreSQL 16** running on `127.0.0.1:5432`.

### Windows (PowerShell)
```powershell
git clone https://github.com/Dipakshah13/DJDA-Incursion-MuleTrace.git
cd DJDA-Incursion-MuleTrace
.\scripts\setup_windows.ps1
.\scripts\start_windows.ps1
```

### macOS (Terminal)
```bash
git clone https://github.com/Dipakshah13/DJDA-Incursion-MuleTrace.git
cd DJDA-Incursion-MuleTrace
chmod +x scripts/setup_macos.sh scripts/start_macos.sh
./scripts/setup_macos.sh
./scripts/start_macos.sh
```

- **Local UI:** `http://localhost:5173`
- **Local API Docs:** `http://127.0.0.1:8000/docs`

---

## 2. Demo Flow (5 Minutes)
1. **Security & Login (`#security`):** Sign in as `analyst` (password printed by setup) to see masked accounts, reveal an account with a reason (logged in the HMAC audit chain), and verify that an analyst cannot approve holds (`403`). Sign out and sign in as `supervisor` using your TOTP authenticator code.
2. **Import Data (`#import-data`):** Drop a synthetic CSV or JSON file (e.g., `backend/sample_data/synthetic_transactions.csv` or a full JSON bundle). Old data is replaced cleanly and the ML detection pipeline runs automatically.
3. **Cases & Case Autopilot (`#cases`):** Open any flagged case, inspect the 2-hop mule network graph, SHAP drivers, and click **Case Autopilot** to generate an evidence-grounded summary (`Gemini -> Ollama -> template` fallback).
4. **Golden Hour Rescue (`#rescue`):** Select a complaint (e.g., `CMP901`), inspect `Disputed`, `Can still be held`, `Cashed out`, and the **Linked to Complaint** list (every account the money passed through, separate from model alerts), then approve a hold as `supervisor`.
5. **Beat the System (`#sandbox`) & Audit Verify (`#security`):** Test adversarial simulations in-memory on `#sandbox`, and click **Verify Chain** on `#security` to confirm HMAC audit log integrity.

```text
├── backend/              # FastAPI app, SQLAlchemy PostgreSQL models, FIFO rescue, security & tests
│   ├── app/              # Routes, services, schemas, database models
│   ├── sample_data/      # synthetic_transactions.csv (15-row demo dataset)
│   └── tests/            # Pytest + HTTPX test suite
├── data/                 # Synthetic dataset generator (data/generate.py) & generated CSVs
├── detection/            # ML pipeline (features, rules, Isolation Forest, XGBoost, SHAP)
├── docs/                 # In-depth project guide & demo security docs
├── frontend/             # React + Vite + Cytoscape.js investigator workspace
├── scripts/              # Automated Windows & macOS setup/start scripts
├── requirements.txt      # Root Python dependencies (backend + ML)
├── Caddyfile             # Optional local HTTPS reverse proxy (https://localhost:8443)
└── docker-compose.yml    # Optional Docker PostgreSQL 16 service
```

For a detailed feature-by-feature walkthrough, API breakdown, and deployment guide, see **[docs/ARCHITECTURE_AND_GUIDE.md](docs/ARCHITECTURE_AND_GUIDE.md)**.
