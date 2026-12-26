#!/usr/bin/env bash
# Release par digest : sauvegarde (option), migrations une fois, bascule,
# contrôles, retour automatique au digest précédent si les contrôles échouent.
#
#   deployer.sh <registre>/nevarys@sha256:<digest> [--sauvegarde] [--maintenance]
#   deployer.sh nevarys-local:rel-<commit12> --locale [--sauvegarde] [--maintenance]
#
#   --locale       image construite sur cette VM (suivre-depot.sh) : pas de digest ni de pull ;
#                  seule l'étiquette nevarys-local:rel-<commit12> est acceptée.
#   --sauvegarde   export PostgreSQL avant migration (obligatoire si le plan
#                  contient une migration à risque, voir RUNBOOK.md § Release)
#   --maintenance  page 503 pendant les migrations (changement incompatible)
source "$(dirname "$0")/lib.sh"

NOUVELLE="${1:-}"; shift || true
SAUVEGARDE=0; MAINTENANCE=0; LOCALE=0
for option in "$@"; do
  case "$option" in
    --sauvegarde) SAUVEGARDE=1 ;;
    --maintenance) MAINTENANCE=1 ;;
    --locale) LOCALE=1 ;;
    *) echec "option inconnue : $option" ;;
  esac
done
[[ -n "$NOUVELLE" ]] || echec "usage : $0 <image@sha256:digest> [--sauvegarde] [--maintenance]"
if [[ "$LOCALE" == 1 ]]; then
  [[ "$NOUVELLE" =~ ^nevarys-local:rel-[0-9a-f]{12}$ ]] || echec "image locale « $NOUVELLE » : étiquette nevarys-local:rel-<commit12> attendue."
  docker image inspect "$NOUVELLE" >/dev/null 2>&1 || echec "image locale « $NOUVELLE » introuvable : construction absente."
else
  verifier_digest "$NOUVELLE"
fi
[[ -f "$COMPOSE_ENV" ]] || echec "$COMPOSE_ENV absent (modèle : deploy/.env.example)"
mkdir -p "$RELEASES"
PRECEDENTE="$(image_courante || true)"
debut=$(date +%s)

journal "release : ${PRECEDENTE:-aucune} → $NOUVELLE"
if [[ "$LOCALE" == 0 && "${NEVARYS_AUTORISER_TAG:-0}" != "1" ]]; then docker pull -q "$NOUVELLE" >/dev/null; fi

# 1. Plan de migration lu avec la NOUVELLE image, avant toute modification.
journal "plan de migration :"
IMAGE="$NOUVELLE" compose run --rm -T web python manage.py migrate --plan | tee "$RELEASES/plan-$(date -u +%Y%m%dT%H%M%SZ).txt" >&2

if [[ "$SAUVEGARDE" == 1 ]]; then
  if [[ -n "$(compose ps -q --status running db 2>/dev/null)" ]]; then
    "$DEPLOY_DIR/scripts/sauvegarder.sh"
  else
    journal "pas de base en service (première installation) : sauvegarde préalable sans objet"
  fi
fi
[[ "$MAINTENANCE" == 1 ]] && "$DEPLOY_DIR/scripts/maintenance.sh" on

# 2. Migrations : une seule fois, avant la bascule (code compatible requis, RUNBOOK.md).
IMAGE="$NOUVELLE" compose run --rm -T web python manage.py migrate --noinput

# 3. Bascule : web et tâches sur la nouvelle image, attente des healthchecks.
remplacer_image "$NOUVELLE"
if ! compose up -d --no-build --wait --wait-timeout 120 web taches caddy || ! controles_fonctionnels; then
  journal "contrôles en échec après bascule"
  if [[ -n "$PRECEDENTE" ]]; then
    journal "retour automatique à $PRECEDENTE (schéma conservé : migrations additives attendues)"
    remplacer_image "$PRECEDENTE"
    compose up -d --no-build --wait --wait-timeout 120 web taches caddy || true
  fi
  [[ "$MAINTENANCE" == 1 ]] && "$DEPLOY_DIR/scripts/maintenance.sh" off
  echec "release annulée ; voir RUNBOOK.md § Retour arrière"
fi

[[ "$MAINTENANCE" == 1 ]] && "$DEPLOY_DIR/scripts/maintenance.sh" off
[[ -n "$PRECEDENTE" && "$PRECEDENTE" != "$NOUVELLE" ]] && printf '%s\n' "$PRECEDENTE" > "$RELEASES/precedente"
printf '%s\n' "$NOUVELLE" > "$RELEASES/courante"
printf '%s %s %ss\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$NOUVELLE" "$(( $(date +%s) - debut ))" >> "$RELEASES/historique"
journal "release terminée en $(( $(date +%s) - debut )) s ; précédente conservée : ${PRECEDENTE:-aucune}"
