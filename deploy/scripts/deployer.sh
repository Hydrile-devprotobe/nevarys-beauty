#!/usr/bin/env bash
# Release par digest : sauvegarde (option), migrations une fois, bascule,
# contrôles, retour automatique au digest précédent si les contrôles échouent.
# Une étape en échec AVANT la bascule remet en service l'image courante.
#
#   deployer.sh <registre>/nevarys@sha256:<digest> [--sauvegarde] [--maintenance]
#
#   --sauvegarde   export PostgreSQL avant migration (obligatoire si le plan
#                  contient une migration à risque, voir RUNBOOK.md § Release)
#   --maintenance  page 503 pendant les migrations (changement incompatible)
source "$(dirname "$0")/lib.sh"

NOUVELLE="${1:-}"; shift || true
SAUVEGARDE=0; MAINTENANCE=0
for option in "$@"; do
  case "$option" in
    --sauvegarde) SAUVEGARDE=1 ;;
    --maintenance) MAINTENANCE=1 ;;
    *) echec "option inconnue : $option" ;;
  esac
done
[[ -n "$NOUVELLE" ]] || echec "usage : $0 <image@sha256:digest> [--sauvegarde] [--maintenance]"
verifier_digest "$NOUVELLE"
[[ -f "$COMPOSE_ENV" ]] || echec "$COMPOSE_ENV absent (modèle : deploy/.env.example)"
mkdir -p "$RELEASES"
PRECEDENTE="$(image_courante || true)"
debut=$(date +%s)

journal "release : ${PRECEDENTE:-aucune} → $NOUVELLE"
if [[ "${NEVARYS_AUTORISER_TAG:-0}" != "1" ]]; then docker pull -q "$NOUVELLE" >/dev/null; fi

# 1. Sauvegarde AVANT toute modification de la pile.
if [[ "$SAUVEGARDE" == 1 ]]; then
  if [[ -n "$(compose ps -q --status running db 2>/dev/null)" ]]; then
    "$DEPLOY_DIR/scripts/sauvegarder.sh"
  else
    journal "pas de base en service (première installation) : sauvegarde préalable sans objet"
  fi
fi

# 2. Réseau et base alignés sur compose.prod.yml. Une plage d'adresses ne se modifie pas sur un réseau existant, et Compose 2.40
# (Ubuntu 22.04) arrête la base puis échoue en le recréant : arrêt explicite, volumes conservés (jamais « down -v »).
remettre_en_service() {
  local code=$?
  trap - EXIT
  if [[ $code != 0 && -n "$PRECEDENTE" ]]; then
    journal "release interrompue : remise en service de $PRECEDENTE"
    compose up -d --no-build --wait --wait-timeout 120 || journal "remise en service incomplète : intervention manuelle"
    [[ "$MAINTENANCE" == 1 ]] && "$DEPLOY_DIR/scripts/maintenance.sh" off
  fi
  exit "$code"
}
trap remettre_en_service EXIT
plage_voulue="$(IMAGE="$NOUVELLE" compose config --format json |
  python3 -I -c 'import json, sys; print(json.load(sys.stdin)["networks"]["bordure"]["ipam"]["config"][0]["subnet"])')"
plage_actuelle="$(docker network inspect "${NEVARYS_PROJET}_bordure" -f '{{range .IPAM.Config}}{{.Subnet}}{{end}}' 2>/dev/null || true)"
if [[ -n "$plage_actuelle" && "$plage_actuelle" != "$plage_voulue" ]]; then
  journal "réseau « bordure » : $plage_actuelle → $plage_voulue ; arrêt de la pile (données conservées)"
  IMAGE="$NOUVELLE" compose down --timeout 60
fi
IMAGE="$NOUVELLE" compose up -d --no-build --wait --wait-timeout 120 db

# 3. Plan de migration lu avec la NOUVELLE image.
journal "plan de migration :"
IMAGE="$NOUVELLE" compose run --rm --no-deps -T web python manage.py migrate --plan | tee "$RELEASES/plan-$(date -u +%Y%m%dT%H%M%SZ).txt" >&2

[[ "$MAINTENANCE" == 1 ]] && "$DEPLOY_DIR/scripts/maintenance.sh" on

# 4. Migrations : une seule fois, avant la bascule (code compatible requis, RUNBOOK.md).
IMAGE="$NOUVELLE" compose run --rm --no-deps -T web python manage.py migrate --noinput

# 5. Bascule : web et tâches sur la nouvelle image, attente des healthchecks.
remplacer_image "$NOUVELLE"
trap - EXIT  # à partir d'ici, le retour automatique ci-dessous prend le relais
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
