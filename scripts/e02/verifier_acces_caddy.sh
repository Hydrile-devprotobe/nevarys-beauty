#!/usr/bin/env bash
# E02-A — mode « restreint » du vrai Caddyfile : une source étrangère ne doit JAMAIS atteindre l'application.
# Local et CI : réseau Docker jetable, origine factice, AC interne, jeton fictif. Usage : verifier_acces_caddy.sh [Caddyfile]
set -euo pipefail
F="$(realpath "${1:-$(dirname "$0")/../../deploy/Caddyfile}")"
CADDY="localhost/nevarys-caddy:2.11.9-n1"  # même image que deploy/compose.prod.yml
CLIENT="alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf"  # client d'essai
docker build -q ${BUILD_SECRET:+--secret "$BUILD_SECRET"} -t "$CADDY" "$(dirname "$0")/../../deploy/caddy-image" >/dev/null
N="nevarys-acces-$$"; ECHECS=0
fin() { docker rm -f "$N-origine" "$N-caddy" >/dev/null 2>&1 || true; docker network rm "$N" >/dev/null 2>&1 || true; }
trap fin EXIT
docker network create --subnet 10.89.40.0/24 "$N" >/dev/null
docker run -d --name "$N-origine" --network "$N" --ip 10.89.40.8 "$CADDY" caddy respond --listen :8000 --body ORIGINE >/dev/null
docker run -d --name "$N-caddy" --network "$N" --ip 10.89.40.9 -v "$F:/etc/caddy/Caddyfile:ro" \
  -e NEVARYS_TLS_MODE=internal -e NEVARYS_BEAUTY_HOST=b.test -e NEVARYS_WORKSHOP_HOST=w.test -e NEVARYS_ACCES=restreint \
  -e NEVARYS_ACCES_IPS="10.89.40.50/32 10.89.40.51/32" -e NEVARYS_JETON_CONTROLE=jeton-fictif \
  -e NEVARYS_AMONT=10.89.40.8:8000 "$CADDY" >/dev/null
demander() { # source url [en-tête]
  docker run --rm --network "$N" --ip "$1" --add-host b.test:10.89.40.9 --add-host w.test:10.89.40.9 --entrypoint wget \
    "$CLIENT" -T 10 -qSO- --no-check-certificate ${3:+--header "$3"} "https://$2" 2>&1 || true
}
for _ in $(seq 1 20); do demander 10.89.40.50 b.test/ | grep -q "HTTP/" && break; sleep 0.5; done
verif() { # libellé attendu source url [en-tête]
  local r code; r="$(demander "$3" "$4" "${5:-}")"; code="$(grep -oE 'HTTP/1.1 [0-9]+' <<<"$r" | tail -1 | cut -d' ' -f2)"
  if [[ "$code" == "$2" ]] && { [[ "$2" == 200 ]] || ! grep -q ORIGINE <<<"$r"; }; then echo "OK    $1 : $code"
  else ECHECS=$((ECHECS + 1)); echo "ÉCHEC $1 : ${code:-aucune réponse}, attendu $2"; fi
}
for u in b.test/ w.test/ b.test/api/catalog b.test/static/css/nevarys.css b.test/application/ w.test/comptes/connexion/ b.test/healthz; do
  verif "source étrangère $u" 403 10.89.40.60 "$u"
done
verif "source étrangère, X-Forwarded-For falsifié" 403 10.89.40.60 w.test/ "X-Forwarded-For: 10.89.40.50"
verif "source étrangère, jeton faux" 403 10.89.40.60 b.test/ "X-Nevarys-Controle: faux"
verif "source autorisée 1" 200 10.89.40.50 b.test/
verif "source autorisée 2" 200 10.89.40.51 w.test/
verif "source autorisée : sonde toujours cachée" 404 10.89.40.50 b.test/healthz
verif "contrôle de l'exploitant (jeton juste)" 200 10.89.40.60 b.test/ "X-Nevarys-Controle: jeton-fictif"
[[ $ECHECS == 0 ]] && echo "Accès restreint : conforme" || { echo "$ECHECS échec(s)"; exit 1; }
