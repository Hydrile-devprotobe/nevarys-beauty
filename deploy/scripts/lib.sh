#!/usr/bin/env bash
# Fonctions communes aux scripts d'exploitation NÉVARYS (sourcées, non exécutées).
set -Eeuo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NEVARYS_CONFIG="${NEVARYS_CONFIG:-/etc/nevarys}"
NEVARYS_ETAT="${NEVARYS_ETAT:-/var/lib/nevarys/etat}"
NEVARYS_SAUVEGARDES="${NEVARYS_SAUVEGARDES:-/var/lib/nevarys/sauvegardes}"
NEVARYS_PROJET="${NEVARYS_PROJET:-nevarys}"
COMPOSE_ENV="${NEVARYS_CONFIG}/compose.env"
# shellcheck disable=SC2034 # utilisé par les scripts qui sourcent lib.sh
RELEASES="${NEVARYS_CONFIG}/releases"
export NEVARYS_CONFIG NEVARYS_ETAT NEVARYS_PROJET

journal() { printf '%s [nevarys] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >&2; }
alerte() { journal "ALERTE : $*"; command -v logger >/dev/null && logger -p user.crit -t nevarys-alerte "$*" || true; }
echec() { journal "ÉCHEC : $*"; command -v logger >/dev/null && logger -p user.err -t nevarys "$*" || true; exit 1; }

compose() {
  docker compose -p "$NEVARYS_PROJET" -f "$DEPLOY_DIR/compose.prod.yml" --env-file "$COMPOSE_ENV" "$@"
}

valeur() { # valeur VARIABLE FICHIER
  grep -E "^$1=" "$2" | tail -1 | cut -d= -f2-
}

image_courante() { valeur IMAGE "$COMPOSE_ENV"; }

verifier_digest() {
  [[ "$1" =~ @sha256:[0-9a-f]{64}$ ]] || [[ "${NEVARYS_AUTORISER_TAG:-0}" == "1" ]] ||
    echec "image « $1 » : un digest @sha256:… est obligatoire (NEVARYS_AUTORISER_TAG=1 en recette locale seulement)."
}

remplacer_image() { # remplacer_image IMAGE : met à jour compose.env de façon atomique
  local tmp
  tmp="$(mktemp "${COMPOSE_ENV}.XXXX")"
  grep -vE '^IMAGE=' "$COMPOSE_ENV" > "$tmp"
  printf 'IMAGE=%s\n' "$1" >> "$tmp"
  chmod 600 "$tmp"
  mv "$tmp" "$COMPOSE_ENV"
}

# Contrôle HTTPS à travers Caddy, depuis la VM (résolution forcée vers 127.0.0.1).
# Certificat non vérifié ici (on joint 127.0.0.1) : la validité publique est
# contrôlée depuis Internet par la CI. Essais répétés pendant l'émission ACME.
controle_https() { # controle_https HÔTE CHEMIN CODE_ATTENDU
  local code essai
  for essai in $(seq 1 "${NEVARYS_CONTROLE_ESSAIS:-12}"); do
    code="$(curl --noproxy '*' -s -k -o /dev/null -w '%{http_code}' --max-time 15 ${NEVARYS_CURL_OPTS:-} \
      -H "X-Nevarys-Controle: $(valeur NEVARYS_JETON_CONTROLE "$COMPOSE_ENV")" \
      --resolve "$1:443:127.0.0.1" "https://$1$2" || true)"
    [[ "$code" == "$3" ]] && return 0
    [[ "$code" == "000" ]] || break  # réponse obtenue mais inattendue : inutile d'insister
    sleep 5
  done
  journal "contrôle https://$1$2 : $code (attendu $3, essai $essai)"
  return 1
}

controles_fonctionnels() {
  local beauty workshop
  beauty="$(valeur NEVARYS_BEAUTY_HOST "$COMPOSE_ENV")"
  workshop="$(valeur NEVARYS_WORKSHOP_HOST "$COMPOSE_ENV")"
  # Première installation (marché pas encore configuré) : NEVARYS_CONTROLE_CATALOGUE=0.
  controle_https "$beauty" / 200 &&
    { [[ "${NEVARYS_CONTROLE_CATALOGUE:-1}" == "0" ]] || controle_https "$beauty" /api/catalog 200; } &&
    controle_https "$beauty" /admin/ 404 &&
    controle_https "$beauty" /healthz 404 &&
    controle_https "$beauty" /metriques 404 &&
    controle_https "$workshop" /comptes/connexion/ 200 &&
    controle_https "$workshop" / 302
}
