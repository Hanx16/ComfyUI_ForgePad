#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
PY="${FORGEPAD_PYTHON:-python3}"
PORT="${FORGEPAD_PORT:-7865}"

echo "=== ComfyUI ForgePad ==="
echo "Local URL : http://127.0.0.1:${PORT}"
echo "Make sure your ComfyUI backend is running before generating."
echo ""

exec "$PY" "$ROOT/server.py"
