#!/usr/bin/env bash
# Explicit opt-in, run as root after stopping any foreground server.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo" >&2; exit 1; }
cd "$(dirname "$(realpath "$0")")/.."
project="$PWD"
service_user="${C2V_SERVICE_USER:-${SUDO_USER:-root}}"
[[ "$project" =~ ^/[a-zA-Z0-9_./-]+$ ]] || { echo "Use a project path without spaces/special characters" >&2; exit 1; }
[[ "$service_user" =~ ^[a-zA-Z0-9_-]+$ ]] && id "$service_user" >/dev/null
[[ -x .venv/bin/python && -f .env ]] || { echo "Run setup-linux.sh first" >&2; exit 1; }
runuser -u "$service_user" -- test -r "$project/.env"
runuser -u "$service_user" -- docker info >/dev/null
if [[ "$service_user" == root ]]; then
    echo "WARNING: service runs as root. A dedicated Docker-enabled account is preferred." >&2
fi
cat > /etc/systemd/system/c2v-proxy.service <<UNIT
[Unit]
Description=C2V Proxy Linux Server
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$service_user
WorkingDirectory=$project
ExecStart=/bin/bash $project/run_server.sh
Restart=on-failure
RestartSec=5
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable c2v-proxy
systemctl restart c2v-proxy
systemctl status c2v-proxy --no-pager
