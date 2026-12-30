# Caddy with the DuckDNS plugin, so it can get a real HTTPS certificate without opening anything to the internet.
FROM caddy:2-builder AS builder
RUN xcaddy build --with github.com/caddy-dns/duckdns

FROM caddy:2
COPY --from=builder /usr/bin/caddy /usr/bin/caddy
