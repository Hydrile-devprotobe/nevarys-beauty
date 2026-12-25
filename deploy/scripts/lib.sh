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
# alerte CLE MESSAGE [info|elevee|critique] : journal système, puis distributeur (un envoi par alerte ouverte, reprise,
# rappel, résolution). « resoudre CLE » quand la condition a disparu. Jamais bloquant pour le script appelant.
distribuer() {
  local v
  for v in COMMANDE DESTINATAIRE ESCALADE RENOTIFIER_MIN; do
    local "NEVARYS_ALERTE_$v=$(reglage "NEVARYS_ALERTE_$v")"
    export "NEVARYS_ALERTE_$v"
  done
  python3 -I "$DEPLOY_DIR/scripts/alertes.py" "$@" >&2 || journal "distributeur d'alertes en échec"
}
alerte() {
  journal "ALERTE : $2"
  command -v logger >/dev/null && logger -p user.crit -t nevarys-alerte "$2" || true
  distribuer signaler "$1" "${3:-elevee}" "$2"
}
resoudre() { distribuer resoudre "$1"; }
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

reglage() { # reglage VARIABLE : environnement, sinon compose.env (vide si absent)
  local v="${!1:-}"
  [[ -n "$v" ]] || v="$(valeur "$1" "$COMPOSE_ENV" 2>/dev/null || true)"
  printf '%s' "$v"
}

destination() { # dossier local ou gs://… des sauvegardes hors VM
  local d; d="$(reglage NEVARYS_SAUVEGARDE_DESTINATION)"
  [[ -n "$d" ]] || echec "NEVARYS_SAUVEGARDE_DESTINATION non définie (compose.env)."
  printf '%s' "$d"
}

# Chiffrement : NEVARYS_SAUVEGARDE_CLE_GPG désigne la clé PUBLIQUE ; la clé privée reste hors de la VM.
# Affiche le nom du fichier à transmettre. Sans clé : fichier rendu tel quel, sauf si NEVARYS_CHIFFREMENT_REQUIS=1
# (alors l'export est effacé et le script échoue : rien ne part en clair).
chiffrer() {
  local cle gpg_tmp
  cle="$(reglage NEVARYS_SAUVEGARDE_CLE_GPG)"
  if [[ -z "$cle" ]]; then
    [[ "$(reglage NEVARYS_CHIFFREMENT_REQUIS)" != 1 ]] ||
      { rm -f "$1"; echec "chiffrement exigé mais NEVARYS_SAUVEGARDE_CLE_GPG non définie : rien n'est transmis"; }
    printf '%s\n' "$1"
    return 0
  fi
  # En cas d'échec, l'export en clair tout juste produit est effacé : on le refait, on ne le laisse pas traîner.
  [[ -r "$cle" ]] || { rm -f "$1"; echec "clé publique de chiffrement illisible : $cle"; }
  gpg_tmp="$(mktemp -d)"
  gpg --homedir "$gpg_tmp" --batch --yes --quiet --trust-model always --recipient-file "$cle" \
    --output "$1.gpg" --encrypt "$1" || { rm -rf "$gpg_tmp"; rm -f "$1" "$1.gpg"; echec "chiffrement impossible : $1"; }
  rm -rf "$gpg_tmp"
  rm -f "$1"
  printf '%s\n' "$1.gpg"
}

# Déchiffre « $1.gpg » vers « $1 » avec la clé privée présentée par l'opérateur (NEVARYS_SAUVEGARDE_GNUPGHOME,
# sinon le trousseau courant). Affiche le nom du fichier en clair.
dechiffrer() {
  [[ "$1" == *.gpg ]] || { printf '%s\n' "$1"; return 0; }
  local clair="${1%.gpg}" maison="${NEVARYS_SAUVEGARDE_GNUPGHOME:-}"
  gpg ${maison:+--homedir "$maison"} --quiet --yes --output "$clair" --decrypt "$1" ||
    echec "déchiffrement impossible (clé privée absente ?) : $(basename "$1")"
  printf '%s\n' "$clair"
}

transmettre() { # transmettre FICHIER... : vers la destination des sauvegardes (rétention gérée par l'appelant)
  local d; d="$(destination)${SOUS_DOSSIER:-}"
  case "$d" in
    gs://*) gcloud storage cp --quiet "$@" "$d/" ;;
    *) mkdir -p "$d"; cp "$@" "$d/" ;;
  esac
}
