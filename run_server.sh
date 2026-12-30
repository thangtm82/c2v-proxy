#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
umask 077
if [[ "$(uname -s)" != Linux ]]; then
  echo "Linux is required" >&2; exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  echo "Run bash deploy/setup-linux.sh first" >&2; exit 1
fi
export C2V_SERVER_MODE=true
export DOCKER_IMAGE="${DOCKER_IMAGE:-vpn-proxy-pool:linux-v1}"
# Single worker: scheduler and API jobs share process state.
exec .venv/bin/python -m uvicorn app.main:app --app-dir backend \
  --host 127.0.0.1 --port "${C2V_API_PORT:-8765}" --workers 1
