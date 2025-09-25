#!/usr/bin/env bash
set -euo pipefail
# Simple startup script for Killercoda / containers
export PYTHONUNBUFFERED=1
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
: "${PORT:=8080}"

VENV_DIR=".venv"
if [ ! -d "$VENV_DIR" ]; then
	echo "[startup] Attempting to create virtual environment..." >&2
	if python3 -m venv "$VENV_DIR" 2>/dev/null; then
		echo "[startup] Virtual environment created." >&2
	else
		echo "[startup] WARN: venv creation failed (likely missing python3-venv). Proceeding with system environment." >&2
		VENV_DIR=""
	fi
fi
[ -n "$VENV_DIR" ] && [ -d "$VENV_DIR" ] && source "$VENV_DIR/bin/activate" || true

if ! command -v uvicorn >/dev/null 2>&1; then
	echo "[startup] Installing Python dependencies..." >&2
	pip install --no-cache-dir -r requirements.txt >/dev/null
fi

echo "[startup] Starting Trending News Feed on 0.0.0.0:$PORT" >&2
exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
