FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    openvpn \
    microsocks \
    tinyproxy \
    curl \
    bash \
    iptables \
    iproute2 \
    util-linux \
    dnsutils \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY entrypoint.sh /entrypoint.sh
COPY server-network.sh /server-network.sh
RUN sed -i 's/\r$//' /entrypoint.sh /server-network.sh && chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
