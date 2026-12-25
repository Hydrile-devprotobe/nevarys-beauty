# syntax=docker/dockerfile:1.7
# Caddy de NÉVARYS (seul service exposé). Même Caddy 2.11.9 que l'image officielle, recompilé avec Go 1.27.5 et les
# modules corrigés (go.mod / go.sum verrouillent chaque empreinte), sans distribution Linux dans l'image finale.
# Mise à jour : ajuster go.mod (go get), relancer govulncheck puis scripts/e02/verifier_acces_caddy.sh.

ARG GO_IMAGE=golang:1.27-alpine@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa
ARG CADDY_OFFICIEL=caddy:2.11-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0

FROM ${GO_IMAGE} AS construction
ENV CGO_ENABLED=0 GOTOOLCHAIN=local GOTELEMETRY=off
WORKDIR /src
COPY go.mod go.sum ./
# Autorité de certification facultative (proxy d'entreprise) : --secret id=ca_bundle,src=/chemin/ca.pem
RUN --mount=type=secret,id=ca_bundle,required=false \
    if [ -f /run/secrets/ca_bundle ]; then export SSL_CERT_FILE=/run/secrets/ca_bundle; fi; \
    go mod download && go mod verify
COPY main.go main_test.go ./
RUN go test -mod=readonly ./... \
    && go build -mod=readonly -trimpath -ldflags "-s -w" -o /caddy . \
    && mkdir -p /vide

# Fichiers non exécutables repris de l'image officielle : autorités de certification (ACME) et types MIME.
FROM ${CADDY_OFFICIEL} AS officiel

FROM scratch
COPY --from=officiel /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=officiel /etc/mime.types /etc/mime.types
COPY --from=construction /caddy /usr/bin/caddy
COPY --from=construction /vide /tmp
ENV XDG_CONFIG_HOME=/config XDG_DATA_HOME=/data
VOLUME ["/config", "/data"]
EXPOSE 80 443 443/udp
CMD ["/usr/bin/caddy", "run", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile"]
