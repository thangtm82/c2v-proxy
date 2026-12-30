#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
umask 077
[[ "$(uname -s)" == Linux ]] || { echo "Linux required" >&2; exit 1; }
command -v docker >/dev/null || { echo "Install Docker Engine first: https://docs.docker.com/engine/install/" >&2; exit 1; }
docker info >/dev/null || { echo "Docker Engine unavailable or permission denied" >&2; exit 1; }
[[ -c /dev/net/tun ]] || { echo "VPS must support /dev/net/tun" >&2; exit 1; }
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-server.txt
if [[ ! -e .env ]]; then
  .venv/bin/python - <<'PY'
import secrets
from pathlib import Path
Path(".env").write_text(
    "API_KEY=" + secrets.token_urlsafe(36) + "\n"
    "DEFAULT_PROXY_USER=proxyuser\n"
    "DEFAULT_PROXY_PASS=" + secrets.token_hex(16) + "\n"
    "ALLOW_LAN=false\nSERVER_PROXY_BIND=127.0.0.1\nBASE_PORT=30001\n"
)
PY
fi
chmod 600 .env
docker build -t vpn-proxy-pool:linux-v2 docker/vpn-proxy
echo "Ready. Run: bash run_server.sh"
echo "Read API_KEY in .env locally (do not share it)."
