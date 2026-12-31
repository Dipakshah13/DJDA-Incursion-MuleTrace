<#
.SYNOPSIS
  Start MuleTrace India Backend (8000) and Frontend (5173) on Windows and verify both are healthy.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not (Test-Path ".venv\Scripts\uvicorn.exe")) {
    Write-Host "ERROR: .venv not found. Run .\scripts\setup_windows.ps1 first." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path "backend\.env")) {
    Write-Host "ERROR: backend\.env not found. Run .\scripts\setup_windows.ps1 first." -ForegroundColor Red
    exit 1
}

function Test-PortInUse([int]$Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return ($null -ne $conn)
}

if (Test-PortInUse 8000) {
    Write-Host "ERROR: Port 8000 is already in use. Stop the process using port 8000 and retry." -ForegroundColor Red
    exit 1
}
if (Test-PortInUse 5173) {
    Write-Host "ERROR: Port 5173 is already in use. Stop the process using port 5173 and retry." -ForegroundColor Red
    exit 1
}

Write-Host "==> Starting Backend (http://127.0.0.1:8000) and Frontend (http://127.0.0.1:5173)..." -ForegroundColor Cyan
$backProc = Start-Process powershell -PassThru -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot\backend'; ..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"
$frontProc = Start-Process powershell -PassThru -ArgumentList "-NoExit", "-Command", "Set-Location '$RepoRoot\frontend'; npm run dev -- --host 127.0.0.1 --port 5173"

$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    try {
        $b = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 2
        $f = Invoke-WebRequest -Uri "http://127.0.0.1:5173/" -UseBasicParsing -TimeoutSec 2
        if ($b.StatusCode -eq 200 -and $f.StatusCode -eq 200) {
            $healthy = $true
            break
        }
    } catch {}
}

if (-not $healthy) {
    Write-Host "ERROR: Backend or Frontend failed health check within 30s. Check the opened terminal windows." -ForegroundColor Red
    exit 1
}

Write-Host "==> Both services are healthy!" -ForegroundColor Green
Write-Host "  App UI  : http://127.0.0.1:5173" -ForegroundColor Cyan
Write-Host "  API Docs: http://127.0.0.1:8000/docs" -ForegroundColor Cyan
Write-Host "  (Optional HTTPS proxy: caddy run --config Caddyfile -> https://localhost:8443)" -ForegroundColor DarkGray
