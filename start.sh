#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "Creating Python virtual environment..."
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

if [ ! -f "frontend/dist/index.html" ]; then
  echo "Building React dashboard..."
  (cd frontend && [ -d node_modules ] || npm install && npm run build)
fi

echo "Starting VoiceGuard on http://127.0.0.1:8000 ..."
exec .venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
