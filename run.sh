#!/usr/bin/env bash
# Launch the Repo to Architecture Mapper.
#
# Env vars:
#   PORT     Port to listen on (default 8503).
#   PYTHON   Python interpreter (default: python3 on PATH).
set -euo pipefail

cd "$(dirname "$0")"

PORT="${PORT:-8503}"
PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "error: '$PYTHON' not found on PATH. Set PYTHON=/path/to/python3." >&2
  exit 1
fi

# Stop any previous run of THIS app, leaving other Streamlit apps alone.
pkill -f "streamlit run.*repo-architecture-mapper" 2>/dev/null || true

exec "$PYTHON" -m streamlit run app.py \
  --server.port "$PORT" \
  --server.headless true \
  --browser.gatherUsageStats false
