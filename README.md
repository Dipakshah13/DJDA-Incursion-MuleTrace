# MuleTrace India

End-to-end mule-ring detection, Golden Hour FIFO money tracing, hold sign-off, and investigator workspace.

## Prerequisites
- **Python 3.12+** (tested on Python 3.14.2 on Windows)
- **Node.js 20+ / 24+** and `npm`
- **PostgreSQL 16** running locally on `127.0.0.1:5432` (or optional `docker compose up -d`)

## Configuration (`backend/.env`)
Create `backend/.env` (never commit `.env`):
```env
DATABASE_URL=postgresql+psycopg://muletrace_app:YOUR_PASSWORD@127.0.0.1:5432/muletrace
TEST_DATABASE_URL=postgresql+psycopg://muletrace_app:YOUR_PASSWORD@127.0.0.1:5432/muletrace_test
USE_MOCK_ML=false
AUDIT_KEY=change-this-to-a-strong-local-hmac-key
```

## Setup & Start

### Windows (PowerShell)
```powershell
.\scripts\setup_windows.ps1
.\scripts\start_windows.ps1
```

### macOS (bash/zsh)
```bash
chmod +x scripts/setup_macos.sh scripts/start_macos.sh
./scripts/setup_macos.sh
./scripts/start_macos.sh
```

### Rebuild Synthetic Data & Model (One Command)
```powershell
.\.venv\Scripts\python.exe -m data.generate; .\.venv\Scripts\python.exe -m detection.model --device auto
```

### Optional Docker PostgreSQL
```powershell
docker compose up -d
```

### Local HTTPS (Caddy)
```powershell
caddy run --config Caddyfile
```
Then open `https://localhost:8443/`.
