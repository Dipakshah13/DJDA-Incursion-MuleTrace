# MuleTrace India — Backend Service

Welcome to the **MuleTrace India Backend**!  
This service is the engine behind MuleTrace India. It receives transaction CSV files, stores accounts and money transfers in a local SQLite database, connects to the Machine Learning (ML) detector to score suspicious accounts, builds money-flow network graphs for the React dashboard, and provides clear evidence explaining why an account was flagged.

> **Scope:** This README covers **only the backend** (`backend/`). It is written so any teammate, judge, or new developer can understand how everything connects and get it running in minutes.

---

## Tech Stack

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.170+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=for-the-badge&logo=pydantic&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-Data_Ingestion-150458?style=for-the-badge&logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-Analytics-013243?style=for-the-badge&logo=numpy&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-22_Tests_Passing-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Swagger](https://img.shields.io/badge/Swagger-OpenAPI_Docs-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)

| Layer | Technology | Role in Backend |
| --- | --- | --- |
| **Language** | Python 3.12+ | Core backend runtime |
| **Web API & Server** | FastAPI + Uvicorn | REST endpoints, CORS, and `/docs` Swagger UI |
| **Database & ORM** | SQLite + SQLAlchemy | Local relational storage for accounts, transfers, alerts, and evidence |
| **Validation** | Pydantic v2 | Strict request/response and ML contract validation |
| **Data Processing** | Pandas + NumPy | CSV parsing, column checks, and row-level validation |
| **Testing** | Pytest + HTTPX | Automated unit, integration, and end-to-end API tests |

---

## 1. How Everything Communicates (Architecture)

The backend is built as a **Modular Monolith** using FastAPI. Every request follows a clean, predictable path:  
**Routes** handle HTTP requests → **Services** run business logic → **Database / ML Adapter** stores or scores data.

```mermaid
flowchart LR
    FE["React Frontend\n(Dashboard & Cytoscape Graph)"]
    API["FastAPI Routes\n(/api/v1/* + CORS)"]
    
    subgraph Services["Service Layer (Business Logic)"]
        ING["Ingestion Service\n(CSV Validation & Dedup)"]
        DET["Detection Service\n(Orchestrates ML & Alerts)"]
        GR["Graph Service\n(BFS Network Builder)"]
        AL["Alert & Metrics Service\n(Queries & Evidence)"]
    end

    ML["ML Adapter\n(MockMLAdapter or ml.detector)"]
    DB[("SQLite Database\n(accounts, transactions, alerts, evidence)")]

    FE <-->|"REST JSON (HTTP)"| API
    API --> ING
    API --> DET
    API --> GR
    API --> AL

    ING --> DB
    GR --> DB
    AL --> DB
    DET --> DB
    DET <-->|"Input / Prediction JSON"| ML
```

### Why this design?
- **Thin Routes, Smart Services:** Route files (`app/routes/`) only validate inputs and return HTTP responses. All logic lives in `app/services/`, making the code easy to read and test.
- **Swappable ML Layer:** The backend never hardcodes ML model logic. It talks to `ml_adapter.py`, so the ML teammate can plug in their Python model without changing any API endpoints.
- **Zero-Setup Database:** SQLite (`muletrace.db`) is created automatically when the server starts—no external database server needed.

---

## 2. End-to-End Investigation Workflow

Here is how a typical investigation flows from uploading raw transactions to viewing a money-laundering network on screen:

```mermaid
sequenceDiagram
    actor Investigator as Investigator (React UI)
    participant API as FastAPI Backend
    participant DB as SQLite Database
    participant ML as ML Adapter

    Investigator->>API: 1. POST /api/v1/data/ingest (Upload CSV)
    API->>DB: Validate rows, skip duplicates, save Accounts & Transactions
    API-->>Investigator: Ingestion summary (valid, invalid, duplicates)

    Investigator->>API: 2. POST /api/v1/detection/run
    API->>DB: Fetch account transactions
    API->>ML: Send MLDetectionInput JSON
    ML-->>API: Return risk_score, risk_level, signals
    API->>DB: Update Account risk & save Alert + Evidence
    API-->>Investigator: Detection summary & predictions

    Investigator->>API: 3. GET /api/v1/alerts
    API->>DB: Query flagged alerts
    API-->>Investigator: Ranked list of alerts

    Investigator->>API: 4. GET /api/v1/graph/{account_id}
    API->>DB: Traverse connected transfers (BFS)
    API-->>Investigator: Cytoscape.js nodes & edges

    Investigator->>API: 5. GET /api/v1/evidence/{alert_id}
    API->>DB: Fetch signals & related transactions
    API-->>Investigator: Structured investigation evidence
```

---

## 3. Database Design (SQLite)

All data is stored in 4 linked tables inside `muletrace.db` (created automatically on startup):

```mermaid
erDiagram
    ACCOUNTS ||--o{ TRANSACTIONS : "sends / receives"
    ACCOUNTS ||--o{ ALERTS : "flagged in"
    ALERTS ||--o{ EVIDENCE : "supported by"

    ACCOUNTS {
        string account_id PK
        string account_holder
        string account_type
        string ifsc_code
        float risk_score
        string risk_level
        boolean is_flagged
        datetime created_at
    }

    TRANSACTIONS {
        string transaction_id PK
        string sender_account FK
        string receiver_account FK
        float amount
        datetime timestamp
        string channel
        string device_id
        string remarks
    }

    ALERTS {
        string alert_id PK
        string account_id FK
        string network_id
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
```

---

## 4. Folder Structure

```text
backend/
├── app/
│   ├── main.py                      # App entry point, CORS setup, startup DB init
│   ├── core/
│   │   └── config.py                # Reads settings from environment (.env)
│   ├── database/
│   │   ├── connection.py            # SQLite engine, session maker, get_db()
│   │   └── models.py                # SQLAlchemy table definitions
│   ├── schemas/                     # Pydantic models (API request/response shapes)
│   │   ├── account.py
│   │   ├── transaction.py
│   │   ├── alert.py
│   │   ├── detection.py
│   │   ├── graph.py
│   │   ├── ingestion.py
│   │   └── metrics.py
│   ├── routes/                      # HTTP endpoints grouped by feature
│   │   ├── data.py                  # CSV upload
│   │   ├── accounts.py              # Account search & details
│   │   ├── transactions.py          # Transaction listing & details
│   │   ├── detection.py             # Trigger ML & fetch results
│   │   ├── alerts.py                # Alert listing & details
│   │   ├── evidence.py              # Evidence for an alert
│   │   ├── graph.py                 # Cytoscape.js network graph
│   │   └── metrics.py               # Dashboard KPI counts
│   └── services/                    # Core business logic
│       ├── ingestion_service.py     # CSV parsing, validation, deduplication
│       ├── detection_service.py     # Calls ML adapter & creates alerts/evidence
│       ├── ml_adapter.py            # Switches between MockMLAdapter & real ML
│       ├── graph_service.py         # Builds bounded BFS graph from transactions
│       └── alert_service.py         # Queries for accounts, txs, alerts, metrics, evidence
├── sample_data/
│   └── synthetic_transactions.csv   # 15 fictional demo transactions for testing
├── tests/                           # Automated Pytest + HTTPX test suite (22 tests)
├── requirements.txt                 # Python dependencies
├── .env.example                     # Example environment configuration
└── README.md                        # You are here
```

---

## 5. Quick Start (Windows PowerShell)

### Step 1: Open the backend folder and activate the virtual environment
```powershell
cd d:\Muletrace-DJDA\DJDA-Incursion-MuleTrace\backend
.\venv\Scripts\Activate.ps1
```
*(If `venv` does not exist yet, create it first with `python -m venv venv`.)*

### Step 2: Install dependencies
```powershell
pip install -r requirements.txt
```

### Step 3: (Optional) Configure environment variables
Safe defaults work out of the box, or you can copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```

| Variable | Default | What it controls |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./muletrace.db` | Local SQLite database file |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Allowed React dev server URLs |
| `USE_MOCK_ML` | `true` | `true` uses `MockMLAdapter`; `false` loads `ml.detector` |

### Step 4: Start the FastAPI server
```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Once running:
- **Backend URL:** `http://127.0.0.1:8000`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health`

---

## 6. API Reference (For Frontend Integration)

All business endpoints use the `/api/v1` prefix.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | App info and links to `/docs` & `/health` |
| `GET` | `/health` | Health check (`{"status": "healthy", "application": "MuleTrace India"}`) |
| `POST` | `/api/v1/data/ingest` | Upload a CSV file (`multipart/form-data`, field name `file`) |
| `GET` | `/api/v1/accounts` | List accounts (`search`, `flagged_only`, `risk_level`, `limit`, `offset`) |
| `GET` | `/api/v1/accounts/{account_id}` | Get one account's profile and risk status |
| `GET` | `/api/v1/transactions` | List transactions (`account_id`, `limit`, `offset`) |
| `GET` | `/api/v1/transactions/{transaction_id}` | Get one transaction's details |
| `POST` | `/api/v1/detection/run` | Run ML detection (optional JSON body `{"account_id": "..."}`) |
| `GET` | `/api/v1/detection/results` | List alerts created by detection runs |
| `GET` | `/api/v1/alerts` | List alerts (`risk_level`, `status`, `account_id`, `limit`, `offset`) |
| `GET` | `/api/v1/alerts/{alert_id}` | Get one alert + linked `evidence_ids` |
| `GET` | `/api/v1/evidence/{alert_id}` | Get full evidence, ML signals, and related transactions |
| `GET` | `/api/v1/graph/{account_id}` | Get Cytoscape.js graph (`depth=1..3`, `max_edges=1..200`) |
| `GET` | `/api/v1/metrics` | Get live counts (`total_accounts`, `total_transactions`, `flagged_accounts`, etc.) |

### Example Responses

**CSV Ingestion (`POST /api/v1/data/ingest`)**
```json
{
  "status": "success",
  "total_records": 15,
  "valid_records": 15,
  "invalid_records": 0,
  "duplicate_records": 0,
  "accounts_created": 15,
  "errors": []
}
```

**Cytoscape.js Graph (`GET /api/v1/graph/SYNTH_ACC_002?depth=1`)**
```json
{
  "center_account_id": "SYNTH_ACC_002",
  "nodes": [
    {
      "data": {
        "id": "SYNTH_ACC_002",
        "label": "SYNTH_ACC_002",
        "type": "account",
        "risk_score": 85.0,
        "risk_level": "HIGH",
        "is_flagged": true,
        "is_center": true
      }
    }
  ],
  "edges": [
    {
      "data": {
        "id": "SYNTH_TX_001",
        "source": "SYNTH_ACC_001",
        "target": "SYNTH_ACC_002",
        "amount": 48500.0,
        "timestamp": "2026-12-29T09:10:00+00:00",
        "channel": "UPI"
      }
    }
  ]
}
```

**Standard Error Format (`400`, `404`, `502`, `503`)**
```json
{
  "detail": "Account 'ACC999' not found."
}
```

---

## 7. How the ML Integration Works

```mermaid
flowchart LR
    DS["Detection Service"] -->|"USE_MOCK_ML = true"| MOCK["MockMLAdapter\n(Temporary Integration Stub)"]
    DS -->|"USE_MOCK_ML = false"| REAL["ExternalMLAdapter\n(ml.detector.predict_account)"]
```

- **Temporary Mock (`MockMLAdapter`):** Marked with `is_mock: true` and `model_version: "mock-v1"`. It lets the frontend and backend teams test the entire flow before the ML model is ready.
- **Connecting the Real ML Model:**
  1. Create `ml/detector.py` with a function `predict_account(payload: dict) -> dict`.
  2. Accept `account_id` + `transactions` list and return:
     ```json
     {
       "account_id": "SYNTH_ACC_002",
       "risk_score": 87.0,
       "risk_level": "HIGH",
       "signals": ["Rapid pass-through transfer"],
       "model_version": "v1",
       "is_mock": false
     }
     ```
  3. Set `USE_MOCK_ML=false` in `.env` and restart the server.
  4. If the ML module fails or returns an invalid format, the backend returns HTTP `503` or `502` without crashing.

---

## 8. Running Automated Tests

Run the full test suite (`22` tests covering health, database, CSV ingestion, REST APIs, ML error handling, Cytoscape graph, evidence, and end-to-end flow):

```powershell
cd d:\Muletrace-DJDA\DJDA-Incursion-MuleTrace\backend
.\venv\Scripts\python.exe -m pytest -v
```

| Test File | What It Verifies |
| --- | --- |
| `tests/test_health.py` | Root, `/health`, Swagger `/docs`, and CORS headers |
| `tests/test_database.py` | Table creation, CRUD, and duplicate `transaction_id` rejection |
| `tests/test_ingestion.py` | Valid CSV, duplicate skipping, row errors, missing columns (`400`) |
| `tests/test_api.py` | Accounts, transactions, alerts, metrics, pagination, and `404`s |
| `tests/test_detection.py` | Prediction/alert persistence, bad ML schema (`502`), missing ML (`503`) |
| `tests/test_graph.py` | Cytoscape nodes/edges, isolated accounts, unknown (`404`), evidence |
| `tests/test_e2e_workflow.py` | Full 10-step prototype flow from CSV upload to metrics |
