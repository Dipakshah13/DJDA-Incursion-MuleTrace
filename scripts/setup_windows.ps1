<#
.SYNOPSIS
  Idempotent Windows setup for MuleTrace India (safe to run multiple times).
#>
param(
    [string]$DbName = "muletrace",
    [string]$TestDbName = "muletrace_test",
    [string]$DbUser = "muletrace_app",
    [string]$PgHost = "127.0.0.1",
    [int]$PgPort = 5432
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "==> Checking prerequisites (Python, Node.js, PostgreSQL 16)..." -ForegroundColor Cyan

# 1. Python 3.12+
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    Write-Host "ERROR: Python 3.12+ not found. Install via: winget install Python.Python.3.12" -ForegroundColor Red
    exit 1
}
$pyVer = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "  Python: $pyVer"

# 2. Node.js & npm
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $nodeCmd -or -not $npmCmd) {
    Write-Host "ERROR: Node.js / npm not found. Install via: winget install OpenJS.NodeJS.LTS" -ForegroundColor Red
    exit 1
}
Write-Host "  Node: $(& node -v)"

# 3. PostgreSQL 16
$psqlExe = $null
$psqlCmd = Get-Command psql -ErrorAction SilentlyContinue
if ($psqlCmd) {
    $psqlExe = $psqlCmd.Source
} elseif (Test-Path "C:\Program Files\PostgreSQL\16\bin\psql.exe") {
    $psqlExe = "C:\Program Files\PostgreSQL\16\bin\psql.exe"
} elseif (Test-Path "D:\PostgreSQL\16\bin\psql.exe") {
    $psqlExe = "D:\PostgreSQL\16\bin\psql.exe"
}
if (-not $psqlExe) {
    Write-Host "ERROR: PostgreSQL 16 not found. Install via (Admin PowerShell):" -ForegroundColor Red
    Write-Host "  winget install --id PostgreSQL.PostgreSQL.16 --source winget" -ForegroundColor Yellow
    exit 1
}
Write-Host "  PostgreSQL: $(& $psqlExe --version)"

# 4. Python virtual environment + pinned dependencies
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "==> Creating Python virtual environment (.venv)..." -ForegroundColor Cyan
    & python -m venv .venv
}
$venvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r requirements.txt

# 5. Frontend dependencies & build
Write-Host "==> Installing frontend dependencies and building..." -ForegroundColor Cyan
Push-Location frontend
if (-not (Test-Path "node_modules\.bin\vite.cmd")) {
    if (Test-Path "package-lock.json") {
        & npm ci
    } else {
        & npm install
    }
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Host "ERROR: npm install failed (if Vite is running, stop it and retry)." -ForegroundColor Red
        exit 1
    }
}
& npm run build
if ($LASTEXITCODE -ne 0) {
    Pop-Location
    Write-Host "ERROR: Frontend build failed." -ForegroundColor Red
    exit 1
}
Pop-Location

# 6. Model artifacts (included in repo; rebuild only if missing)
if (-not (Test-Path "detection\artifacts\xgb_model.json")) {
    Write-Host "==> Model artifacts missing; generating synthetic data and training..." -ForegroundColor Cyan
    & $venvPy -m data.generate
    & $venvPy -m detection.model --device auto
} else {
    Write-Host "==> Using included trained model in detection/artifacts/." -ForegroundColor Green
}

# 7. PostgreSQL databases & backend/.env (never overwrite existing .env)
$envPath = Join-Path $RepoRoot "backend\.env"
if (Test-Path $envPath) {
    Write-Host "==> backend/.env already exists; leaving it untouched." -ForegroundColor Green
} else {
    Write-Host "==> Creating PostgreSQL role/databases and generating backend/.env..." -ForegroundColor Cyan
    if (-not $env:PGPASSWORD) {
        $secPg = Read-Host "Enter PostgreSQL 'postgres' superuser password (to create $DbUser, $DbName, $TestDbName)" -AsSecureString
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secPg)
        $env:PGPASSWORD = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
    }

    $appPass = & $venvPy -c "import secrets; print(secrets.token_urlsafe(16))"
    $auditKey = & $venvPy -c "import secrets; print(secrets.token_hex(32))"
    $totpSecret = & $venvPy -c "import pyotp; print(pyotp.random_base32())"

    $roleExists = & $psqlExe -U postgres -h $PgHost -p $PgPort -tAc "SELECT 1 FROM pg_roles WHERE rolname='$DbUser'"
    if ($roleExists -ne "1") {
        & $psqlExe -U postgres -h $PgHost -p $PgPort -c "CREATE USER $DbUser WITH PASSWORD '$appPass' NOSUPERUSER NOCREATEDB NOCREATEROLE;"
    } else {
        & $psqlExe -U postgres -h $PgHost -p $PgPort -c "ALTER USER $DbUser WITH PASSWORD '$appPass';"
    }

    foreach ($db in @($DbName, $TestDbName)) {
        $dbExists = & $psqlExe -U postgres -h $PgHost -p $PgPort -tAc "SELECT 1 FROM pg_database WHERE datname='$db'"
        if ($dbExists -ne "1") {
            & $psqlExe -U postgres -h $PgHost -p $PgPort -c "CREATE DATABASE $db OWNER $DbUser;"
        }
    }

    $template = Get-Content (Join-Path $RepoRoot "backend\.env.example") -Raw
    $envContent = $template `
        -replace "DATABASE_URL=.*", "DATABASE_URL=postgresql+psycopg://${DbUser}:${appPass}@${PgHost}:${PgPort}/${DbName}" `
        -replace "TEST_DATABASE_URL=.*", "TEST_DATABASE_URL=postgresql+psycopg://${DbUser}:${appPass}@${PgHost}:${PgPort}/${TestDbName}" `
        -replace "AUDIT_KEY=.*", "AUDIT_KEY=$auditKey" `
        -replace "DEMO_SUPERVISOR_TOTP_SECRET=.*", "DEMO_SUPERVISOR_TOTP_SECRET=$totpSecret"

    Set-Content -Path $envPath -Value $envContent -Encoding UTF8
    Write-Host "  Created backend/.env with fresh random local secrets." -ForegroundColor Green
}

# 8. Create tables and seed demo users
Write-Host "==> Initializing database tables and seeding demo users..." -ForegroundColor Cyan
Push-Location backend
& $venvPy -c "from app.database.connection import init_db, SessionLocal; from app.services.security import seed_demo_users; init_db(); db=SessionLocal(); seed_demo_users(db); db.close(); print('DB initialized and demo users seeded.')"
Pop-Location

# 9. Show local demo login & TOTP setup
Write-Host ""
Write-Host "==> Setup Complete! Local Demo Credentials:" -ForegroundColor Green
& $venvPy -c "
from pathlib import Path
import pyotp
vals = {}
for line in Path('backend/.env').read_text(encoding='utf-8').splitlines():
    if '=' in line and not line.strip().startswith('#'):
        k, v = line.split('=', 1)
        vals[k.strip()] = v.strip()
sec = vals.get('DEMO_SUPERVISOR_TOTP_SECRET', '')
print('  Analyst   : username=analyst    password=' + vals.get('DEMO_ANALYST_PASS', 'Analyst@2027') + ' (no TOTP)')
print('  Supervisor: username=supervisor password=' + vals.get('DEMO_SUPERVISOR_PASS', 'Supervisor@2027'))
if sec:
    print('  Supervisor TOTP URI (add to Authenticator app):')
    print('   ', pyotp.TOTP(sec).provisioning_uri(name='supervisor@muletrace.local', issuer_name='MuleTrace India'))
"
Write-Host ""
Write-Host "Run .\scripts\start_windows.ps1 to start the app." -ForegroundColor Cyan
