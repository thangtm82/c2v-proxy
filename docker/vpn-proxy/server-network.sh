#!/bin/bash
# Sourced by entrypoint in Linux server mode. All rules live in this container.
capture_bridge() {
    local default_route
    default_route=$(ip -4 route show default | head -n1)
    BRIDGE_IF=$(awk '{for(i=1;i<NF;i++) if($i=="dev") print $(i+1)}' <<< "$default_route")
    BRIDGE_GW=$(awk '{for(i=1;i<NF;i++) if($i=="via") print $(i+1)}' <<< "$default_route")
    [[ -n "$BRIDGE_IF" && -n "$BRIDGE_GW" ]] || {
        echo "[vpn-proxy] Cannot detect Docker bridge gateway" >&2; return 1;
    }
    BRIDGE_CIDR=$(ip -4 route show dev "$BRIDGE_IF" scope link | awk 'NR==1 {print $1}')
    BRIDGE_IP=$(ip -4 -o addr show dev "$BRIDGE_IF" scope global | awk 'NR==1 {split($4,a,"/"); print a[1]}')
    [[ -n "$BRIDGE_CIDR" && -n "$BRIDGE_IP" ]]
}

setup_server_network() {
    local mark=0x435256 table=200 priority=10000 proxy_uid
    proxy_uid=$(id -u nobody)
    [[ -n "$TUN_IF" && "$TUN_IF" != "$BRIDGE_IF" ]] || return 1

    # Only reply packets from the two published services, with the bridge
    # source address, may use the original gateway. Upstream connections
    # initiated by either proxy remain on the VPN routing table.
    ip -4 route replace "$BRIDGE_CIDR" dev "$BRIDGE_IF" scope link table "$table"
    ip -4 route replace default via "$BRIDGE_GW" dev "$BRIDGE_IF" table "$table"
    ip -4 rule del priority "$priority" fwmark "$mark" lookup "$table" 2>/dev/null || true
    ip -4 rule add priority "$priority" fwmark "$mark" lookup "$table"
    iptables -w -t mangle -I OUTPUT 1 -s "$BRIDGE_IP" -p tcp \
        -m multiport --sports "$SOCKS_PORT,$HTTP_PORT" \
        -m conntrack --ctstate ESTABLISHED --ctdir REPLY \
        -j MARK --set-mark "$mark"

    # Both proxy workers run as nobody. Allow their new outbound flows only
    # through the VPN; reject all other egress except marked client replies.
    # OpenVPN runs separately as root and retains its control connection.
    iptables -w -N C2V_PROXY_EGRESS
    iptables -w -A C2V_PROXY_EGRESS -o "$TUN_IF" -j ACCEPT
    iptables -w -A C2V_PROXY_EGRESS -o "$BRIDGE_IF" -s "$BRIDGE_IP" -p tcp \
        -m multiport --sports "$SOCKS_PORT,$HTTP_PORT" \
        -m conntrack --ctstate ESTABLISHED --ctdir REPLY \
        -m mark --mark "$mark" -j ACCEPT
    iptables -w -A C2V_PROXY_EGRESS -j REJECT
    iptables -w -I OUTPUT 1 -m owner --uid-owner "$proxy_uid" -j C2V_PROXY_EGRESS

    # IPv4-only proxy egress in server mode; fail startup if the IPv6 guard
    # cannot be installed on a namespace with IPv6 enabled.
    if [[ -e /proc/sys/net/ipv6/conf/all/disable_ipv6 ]] &&
       [[ "$(cat /proc/sys/net/ipv6/conf/all/disable_ipv6)" != 1 ]]; then
        ip6tables -w -I OUTPUT 1 -m owner --uid-owner "$proxy_uid" -j REJECT
    fi
    # Avoid Docker's embedded resolver forwarding DNS outside the tunnel.
    # Resolver traffic is subject to the same worker egress guard.
    printf 'nameserver %s\noptions timeout:2 attempts:2\n' "${VPN_DNS:-1.1.1.1}" > /etc/resolv.conf
    echo "[vpn-proxy] Server reply routing and proxy egress guard configured"
}
