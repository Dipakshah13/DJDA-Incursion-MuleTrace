# Start MuleTrace India Backend and Frontend on Windows
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$repoRoot\backend'; ..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$repoRoot\frontend'; npm run dev -- --host 127.0.0.1 --port 5173"
Write-Host "Started Backend (http://127.0.0.1:8000) and Frontend (http://127.0.0.1:5173)"
