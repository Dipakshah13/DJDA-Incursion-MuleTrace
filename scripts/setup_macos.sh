#!/usr/bin/env bash
# Idempotent macOS setup for MuleTrace India (safe to run multiple times).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

DB_NAME="${MULETRACE_DB:-muletrace}"
TEST_DB_NAME="${MULETRACE_TEST_DB:-muletrace_test}"
DB_USER="${MULETRACE_DB_USER:-muletrace_app}"
PG_HOST="${MULETRACE_PG_HOST:-127.0.0.1}"
PG_PORT="${MULETRACE_PG_PORT:-5432}"

echo "==> Checking prerequisites (Python 3.12+, Node.js, PostgreSQL 16, libomp)..."

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: Python 3.12+ not found. Install via Homebrew: brew install python@3.12"
  exit 1
fi
echo "  Python: $(python3 --version)"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "ERROR: Node.js / npm not found. Install via Homebrew: brew install node"
  exit 1
fi
echo "  Node: $(node -v)"

if ! command -v psql >/dev/null 2>&1; then
  echo "ERROR: PostgreSQL 16 not found. Install via Homebrew:"
  echo "  brew install postgresql@16 && brew services start postgresql@16"
  exit 1
fi
echo "  PostgreSQL: $(psql --version)"

if command -v brew >/dev/null 2>&1; then
  if ! brew list libomp >/dev/null 2>&1; then
    echo "==> Installing libomp (required by XGBoost on macOS)..."
    brew install libomp
  fi
fi

# Python venv + pinned deps
if [ ! -x ".venv/bin/python" ]; then
  echo "==> Creating Python virtual environment (.venv)..."
  python3 -m venv .venv
fi
VENV_PY="$REPO_ROOT/.venv/bin/python"
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r requirements.txt

# Frontend deps & build
echo "==> Installing frontend dependencies and building..."
(
  cd frontend
  if [ -f "package-lock.json" ]; then npm ci; else npm install; fi
  npm run build
)

# Model artifacts
if [ ! -f "detection/artifacts/xgb_model.json" ]; then
  echo "==> Model artifacts missing; generating synthetic data and training..."
  "$VENV_PY" -m data.generate
  "$VENV_PY" -m detection.model --device auto
else
  echo "==> Using included trained model in detection/artifacts/."
fi

# backend/.env (never overwrite)
ENV_PATH="$REPO_ROOT/backend/.env"
if [ -f "$ENV_PATH" ]; then
  echo "==> backend/.env already exists; leaving it untouched."
else
  echo "==> Creating PostgreSQL role/databases and generating backend/.env..."
  if [ -z "${PGPASSWORD:-}" ]; then
    read -r -s -p "Enter PostgreSQL superuser password (leave blank for local trust/peer): " PGPASSWORD_INPUT
    echo ""
    export PGPASSWORD="$PGPASSWORD_INPUT"
  fi
  PG_SUPER="${PGUSER:-$(whoami)}"
  if psql -U postgres -h "$PG_HOST" -p "$PG_PORT" -tAc "SELECT 1" >/dev/null 2>&1; then
    PG_SUPER="postgres"
  fi

  APP_PASS="$("$VENV_PY" -c "import secrets; print(secrets.token_urlsafe(16))")"
  AUDIT_KEY="$("$VENV_PY" -c "import secrets; print(secrets.token_hex(32))")"
  TOTP_SEC="$("$VENV_PY" -c "import pyotp; print(pyotp.random_base32())")"

  if [ "$(psql -U "$PG_SUPER" -h "$PG_HOST" -p "$PG_PORT" -tAc "SELECT 1 FROM pg_roles WHERE rolname='$DB_USER'")" != "1" ]; then
    psql -U "$PG_SUPER" -h "$PG_HOST" -p "$PG_PORT" -c "CREATE USER $DB_USER WITH PASSWORD '$APP_PASS' NOSUPERUSER NOCREATEDB NOCREATEROLE;"
  else
    psql -U "$PG_SUPER" -h "$PG_HOST" -p "$PG_PORT" -c "ALTER USER $DB_USER WITH PASSWORD '$APP_PASS';"
  fi

  for db in "$DB_NAME" "$TEST_DB_NAME"; do
    if [ "$(psql -U "$PG_SUPER" -h "$PG_HOST" -p "$PG_PORT" -tAc "SELECT 1 FROM pg_database WHERE datname='$db'")" != "1" ]; then
      psql -U "$PG_SUPER" -h "$PG_HOST" -p "$PG_PORT" -c "CREATE DATABASE $db OWNER $DB_USER;"
    fi
  done

  "$VENV_PY" - <<PY
from pathlib import Path
txt = Path("backend/.env.example").read_text(encoding="utf-8")
lines = []
for line in txt.splitlines():
    if line.startswith("DATABASE_URL="):
        lines.append("DATABASE_URL=postgresql+psycopg://${DB_USER}:${APP_PASS}@${PG_HOST}:${PG_PORT}/${DB_NAME}")
    elif line.startswith("TEST_DATABASE_URL="):
        lines.append("TEST_DATABASE_URL=postgresql+psycopg://${DB_USER}:${APP_PASS}@${PG_HOST}:${PG_PORT}/${TEST_DB_NAME}")
    elif line.startswith("AUDIT_KEY="):
        lines.append("AUDIT_KEY=${AUDIT_KEY}")
    elif line.startswith("DEMO_SUPERVISOR_TOTP_SECRET="):
        lines.append("DEMO_SUPERVISOR_TOTP_SECRET=${TOTP_SEC}")
    else:
        lines.append(line)
Path("backend/.env").write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
  echo "  Created backend/.env with fresh random local secrets."
fi

echo "==> Initializing database tables and seeding demo users..."
(
  cd backend
  "$VENV_PY" -c "from app.database.connection import init_db, SessionLocal; from app.services.security import seed_demo_users; init_db(); db=SessionLocal(); seed_demo_users(db); db.close(); print('DB initialized and demo users seeded.')"
)

echo ""
echo "==> Setup Complete! Local Demo Credentials:"
"$VENV_PY" - <<'PY'
from pathlib import Path
import pyotp
vals = {}
for line in Path("backend/.env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        vals[k.strip()] = v.strip()
sec = vals.get("DEMO_SUPERVISOR_TOTP_SECRET", "")
print("  Analyst   : username=analyst    password=" + vals.get("DEMO_ANALYST_PASS", "Analyst@2027") + " (no TOTP)")
print("  Supervisor: username=supervisor password=" + vals.get("DEMO_SUPERVISOR_PASS", "Supervisor@2027"))
if sec:
    print("  Supervisor TOTP URI (add to Authenticator app):")
    print("   ", pyotp.TOTP(sec).provisioning_uri(name="supervisor@muletrace.local", issuer_name="MuleTrace India"))
PY
echo ""
echo "Run ./scripts/start_macos.sh to start the app."
