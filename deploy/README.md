# Linux VPS / Server Edition

Supported target: Ubuntu 22.04/24.04 x86_64 (Python 3.10+), Docker Engine,
a VPS with /dev/net/tun and NET_ADMIN support. No Docker Desktop, WSL2,
PyQt5, X server or nested virtualization required. Existing Windows entry point is unchanged.

## Installation

Install Docker Engine using https://docs.docker.com/engine/install/ubuntu/.
Install Git, Python and venv:

```sh
sudo apt update
sudo apt install git python3 python3-venv
docker info
ls -l /dev/net/tun
git clone https://github.com/thangtm82/c2v-proxy.git
cd c2v-proxy
bash deploy/setup-linux.sh
bash run_server.sh
```

Run setup as the intended service user with access to Docker, not as an
unrelated root account. Membership of the Docker group is effectively root access.
The installer builds a separate local image from source and generates a random
API key and proxy password only if .env does not exist. For an existing .env,
set API_KEY to a random secret of at least 24 characters, ALLOW_LAN=false,
SERVER_PROXY_BIND=127.0.0.1 and a strong DEFAULT_PROXY_PASS before starting.
Protect the project and .env (mode 600), including SQLite and backups:
credentials are not encrypted at rest.

## Remote dashboard from Windows

Keep API port 8765 and proxy ports closed to the public internet.
From your Windows PC, use OpenSSH (replace user and VPS_IP):

```powershell
ssh -N -L 8765:127.0.0.1:8765 -L 30001:127.0.0.1:30001 -L 40001:127.0.0.1:40001 user@VPS_IP
```

Open http://127.0.0.1:8765 and enter the API_KEY from the VPS .env.
Import a trusted, self-contained OpenVPN config (inline certificates/keys),
select the provider, save manual VPN credentials and create/start a proxy.
Use Check IP after the tunnel connects. API docs: http://127.0.0.1:8765/docs.
The dashboard uses the API key only in page memory. Re-enter after reload.
The API is administrative and may return credentials; do not share access.

SOCKS5 defaults to 30001; HTTP defaults to 40001 (SOCKS5 + 10000).
Forward additional ports with additional -L flags. Use the generated
proxy authentication credentials from .env (or the individual proxy response).
Example verification using curl (fill placeholders with generated credentials):

```sh
curl --proxy socks5h://USER:PASSWORD@127.0.0.1:30001 https://api.ipify.org
curl --proxy http://USER:PASSWORD@127.0.0.1:40001 https://api.ipify.org
```

For direct access over a protected private network only, set SERVER_PROXY_BIND
to the VPS's specific private IPv4 address and Allow LAN on the desired proxy
using PATCH /api/proxies/{id}; restart the affected containers. Do not use
0.0.0.0 or expose Docker's socket/API. Firewall rules must account for Docker
port publishing. API stays on localhost. No direct public access is recommended.

Catalog folders remain under the project root as documented in the main README.
Upload individual configs through the dashboard or copy a provider folder using
SCP. Custom OpenVPN is supported with per-proxy credentials; WireGuard is not.

## systemd (optional)

For a dedicated installation at /opt/c2v-proxy, create the service account
and grant access to Docker. Example for a clean VPS, as administrator:

```sh
sudo useradd --system --create-home --shell /bin/bash c2v
sudo usermod -aG docker c2v
sudo git clone https://github.com/thangtm82/c2v-proxy.git /opt/c2v-proxy
sudo chown -R c2v:c2v /opt/c2v-proxy
sudo chmod 700 /opt/c2v-proxy
sudo -u c2v bash /opt/c2v-proxy/deploy/setup-linux.sh
sudo cp /opt/c2v-proxy/deploy/c2v-proxy.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now c2v-proxy
sudo systemctl status c2v-proxy
sudo journalctl -u c2v-proxy -f
```

Adjust paths/user/group in the unit if installed elsewhere. Use a single API
worker because the scheduler and background job registry are process-local.
Existing containers retain their restart policy; Docker restarts them on boot.
Stopping the API service does not stop the VPN containers; stop proxies first
if desired. After updating the source run setup again to rebuild the image and
restart the service; restart individual proxies to use the new image.

## Limitations

Linux support does not yet add WireGuard or a verified VPN kill switch. Container
status alone is not confirmation that the VPN is up; use Check IP and do not
assume fail-closed behavior. Test with your own VPN credentials before using in
production. Do not import untrusted OpenVPN configurations (they can contain
executable directives). Use only authorized network connections.
