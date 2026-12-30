# Linux VPS / Server Edition

Target: Ubuntu Linux x86_64 with Python 3.10+, Docker Engine,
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

## Remote endpoints and repeatable proxy creation

Edit the existing .env (do not overwrite it):

```ini
# Use the actual IPv4 of the VPS or a private VPN network interface.
SERVER_PROXY_BIND=192.0.2.10
ALLOW_LAN=true
# Optional cap on automatically allocated SOCKS ports.
BASE_PORT=30001
SERVER_PROXY_MAX_PORT=30100
# Dashboard defaults to loopback; choose a specific IP for direct access.
C2V_API_HOST=192.0.2.10
C2V_API_PORT=8765
# Recommended for remote administration: certificate and key trusted by clients.
# C2V_API_TLS_CERT=/path/to/fullchain.pem
# C2V_API_TLS_KEY=/path/to/privkey.pem
# Direct IPv4 DNS resolver used through the VPN by the proxy workers.
SERVER_VPN_DNS=1.1.1.1
```

192.0.2.10 is a documentation-only address; replace it with an address
assigned to your host. Use one strong DEFAULT_PROXY_USER / DEFAULT_PROXY_PASS
for new proxies, or change defaults in the authenticated dashboard. Existing
proxy passwords are stored individually and do not change when defaults change.
For a public bind, passwords must be at least 16 characters; server proxy
credentials use letters, digits, dots, underscores, tildes and hyphens.
The same imported .ovpn can be reused, but independent exit IPs are not guaranteed.

The linux-v2 image sets up policy routing every time a container starts:
only reply packets from the two proxy ports use the original Docker gateway.
Upstream connections use the VPN. Workers run as nobody, with a local egress
guard that permits tunnel traffic and marked replies, and blocks other
IPv4 egress and IPv6. An explicit IPv4 DNS resolver is used rather than Docker's
embedded DNS. Change SERVER_VPN_DNS if the provider blocks the chosen resolver.
This is defense in depth, not a guarantee of absence of leaks across every
provider/configuration. It assumes trusted OpenVPN configs and the normal
root OpenVPN process with no custom routing/firewall scripts. Validate
connectivity and tunnel-loss behavior with your own provider.

The dashboard can copy HTTP and SOCKS5 URLs even on non-secure HTTP through
a legacy fallback or a selectable dialog. Edit credentials per proxy with Sửa;
saving an auth/access change restarts that proxy. Click Check IP after startup.
If the dashboard is exposed, use TLS or a protected management network, and
allow only trusted admin source IPs to reach its TCP port. Plain HTTP and
ordinary SOCKS5 do not encrypt the proxy authentication itself. Prefer a private
network or protected transport for sensitive use; enabling access from arbitrary
internet addresses increases exposure.

For a bounded pool of 100 proxies (as in the example), preconfigure **TCP**
30001-30100 and 40001-40100 in the VPS provider firewall as needed, preferably
limited to trusted client networks. No automatic host firewall changes are made.
Docker-published ports can bypass UFW input rules: enforce the desired sources
at the provider firewall or using Docker-aware host forwarding rules.
Keep dashboard/SSH rules separate. Do not expose Docker's socket/API directly.

## Upgrade an existing PR #1 VPS

The new tag is `vpn-proxy-pool:linux-v2`. Existing containers and their data
remain unchanged until restarted; old containers do not gain routing or the
egress guard automatically. Run setup again after checking out the updated
branch to install dependencies and build the new tag. The server launcher uses
linux-v2 by default. If you explicitly override DOCKER_IMAGE, remove the old
override or select linux-v2.

Back up .env, data and any local edits before pulling. Stop the API service
(or Ctrl+C in the foreground terminal) before replacing code; stopping the API
does not remove active proxy containers. If your checkout has local edits to
run_server.sh (hard-coded host) or backend/requirements-server.txt (SQLAlchemy),
save those changes, then restore only those tracked files and pull the branch.
Use the C2V_API_HOST setting above instead of editing the launcher. Run:

```sh
git status --short
git fetch origin
git pull --ff-only origin feature/linux-server-edition
bash deploy/setup-linux.sh
bash run_server.sh
```

After starting the updated dashboard, restart one existing proxy and verify
both authentication and its VPN public IP from a client. Once verified, restart
the others one at a time. No need to re-import .ovpn or recreate database rows.
Never delete data/ or .env. If a rollback is needed, stop the API and use the
previous checkout/image tag; the old routing workaround is then needed again.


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

For an existing checkout at another absolute path, stop the foreground
server first and run `sudo bash deploy/install-service.sh` from the intended
account (or `bash deploy/install-service.sh` as root). This writes and enables a
unit using the actual checkout path and invoking user; set C2V_SERVICE_USER
explicitly if needed. A dedicated Docker-enabled account is preferred; an
installation under /root requires root access unless moved and migrated.
Inspect logs with `journalctl -u c2v-proxy -f`.

Adjust paths/user/group in the static unit if installed elsewhere. Use a single API
worker because the scheduler and background job registry are process-local.
Existing containers retain their restart policy; Docker restarts them on boot.
Stopping the API service does not stop the VPN containers; stop proxies first
if desired. After updating the source run setup again to rebuild the image and
restart the service; restart individual proxies to use the new image.

## Limitations

Linux support does not yet add WireGuard. Container status alone is not
confirmation that the VPN is up; use Check IP and independently test the worker
egress guard before relying on it. The synthetic CI test does not connect to a
real VPN provider. Test with your own VPN credentials before using in
production. Do not import untrusted OpenVPN configurations (they can contain
executable directives). Use only authorized network connections.
