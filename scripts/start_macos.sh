#!/usr/bin/env bash
# Start MuleTrace India Backend (8000) and Frontend (5173) on macOS and verify both are healthy.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -x ".venv/bin/uvicorn" ]; then
  echo "ERROR: .venv not found. Run ./scripts/setup_macos.sh first."
  exit 1
fi
if [ ! -f "backend/.env" ]; then
  echo "ERROR: backend/.env not found. Run ./scripts/setup_macos.sh first."
  exit 1
fi

for port in 8000 5173; do
  if lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "ERROR: Port $port is already in use. Stop the process using port $port and retry."
    exit 1
  fi
done

(cd "$ROOT_DIR/backend" && "$ROOT_DIR/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000) &
BACK_PID=$!
(cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null || true" EXIT

HEALTHY=0
for _ in $(seq 1 30); do
  sleep 1
  if curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1 && curl -sf http://127.0.0.1:5173/ >/dev/null 2>&1; then
    HEALTHY=1
    break
  fi
done

if [ "$HEALTHY" -ne 1 ]; then
  echo "ERROR: Backend or Frontend failed health check within 30s."
  exit 1
fi

echo "==> Both services are healthy!"
echo "  App UI  : http://127.0.0.1:5173"
echo "  API Docs: http://127.0.0.1:8000/docs"
echo "  (Optional HTTPS proxy: caddy run --config Caddyfile -> https://localhost:8443)"
wait
