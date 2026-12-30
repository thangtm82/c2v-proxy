#!/usr/bin/env bash
# Synthetic VPN interface, no provider credentials. Requires Docker + NET_ADMIN.
# Tests public-bind replies and fail-closed worker egress separately from OpenVPN.
set -euo pipefail
name=c2v-routing-test
net=c2v-routing-test-net
host_ip=$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<NF;i++) if($i=="src") print $(i+1)}')
[[ -n "$host_ip" ]]
server_pid=''
cleanup() {
    docker logs "$name" 2>/dev/null || true
    docker rm -f "$name" >/dev/null 2>&1 || true
    docker network rm "$net" >/dev/null 2>&1 || true
    [[ -z "$server_pid" ]] || kill "$server_pid" 2>/dev/null || true
}
trap cleanup EXIT
docker network create "$net" >/dev/null
gateway=$(docker network inspect -f '{{(index .IPAM.Config 0).Gateway}}' "$net")
python -m http.server 41337 --bind "$gateway" >/tmp/c2v-routing-http.log 2>&1 &
server_pid=$!
docker run -d --name "$name" --network "$net" --cap-add NET_ADMIN \
  --device /dev/net/tun:/dev/net/tun \
  --sysctl net.ipv4.conf.all.rp_filter=2 --sysctl net.ipv4.conf.default.rp_filter=2 \
  -p "$host_ip:41001:3128" -p "$host_ip:31001:1080" \
  --entrypoint bash vpn-proxy-pool:linux-v2 -ec '
    source /server-network.sh
    capture_bridge
    ip tuntap add dev c2vtest0 mode tun
    ip link set c2vtest0 up
    ip route replace default dev c2vtest0
    TUN_IF=c2vtest0 SOCKS_PORT=1080 HTTP_PORT=3128
    setup_server_network
    runuser -u nobody -- microsocks -i 0.0.0.0 -p 1080 -u test -P testpass &
    printf "%s\n" "User nobody" "Group nogroup" "Port 3128" "Listen 0.0.0.0" "Allow 0.0.0.0/0" "BasicAuth test testpass" > /tmp/test.conf
    exec tinyproxy -d -c /tmp/test.conf
  ' >/dev/null
code=''
for _ in $(seq 1 15); do
    code=$(curl --noproxy "" --max-time 2 -s -o /dev/null -w '%{http_code}' -x "http://$host_ip:41001" http://example.invalid || true)
    [[ "$code" == 407 ]] && break
    sleep 1
done
[[ "$code" == 407 ]]
python - "$host_ip" <<'PY'
import socket, sys
with socket.create_connection((sys.argv[1], 31001), timeout=5) as s:
    s.sendall(b"\x05\x01\x02")
    assert s.recv(2) == b"\x05\x02"
    s.sendall(b"\x01\x04test\x08testpass")
    assert s.recv(2) == b"\x01\x00"
PY
docker exec "$name" ip -4 route get 1.1.1.1 | grep 'dev c2vtest0'
docker exec "$name" ip -4 route get "$host_ip" mark 0x435256 | grep 'dev eth0'
docker exec "$name" curl --noproxy '*' -fsS --max-time 5 "http://$gateway:41337/" >/dev/null
if docker exec "$name" runuser -u nobody -- curl --noproxy '*' -fsS --max-time 3 "http://$gateway:41337/" >/dev/null; then
    echo 'Proxy worker could bypass VPN via bridge' >&2
    exit 1
fi
echo 'Synthetic routing and worker egress tests passed'
