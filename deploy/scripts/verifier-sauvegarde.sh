#!/usr/bin/env bash
# Alerte si la dernière sauvegarde hors VM est trop ancienne (timer horaire).
#   verifier-sauvegarde.sh [seuil_heures=26]
# Sortie 1 et message « user.err » dans le journal (repris par l'agent de
# supervision : alerte basée sur les journaux, RUNBOOK.md § Supervision).
source "$(dirname "$0")/lib.sh"

SEUIL_H="${1:-26}"
DESTINATION="${NEVARYS_SAUVEGARDE_DESTINATION:-$(valeur NEVARYS_SAUVEGARDE_DESTINATION "$COMPOSE_ENV" 2>/dev/null || true)}"
[[ -n "$DESTINATION" ]] || echec "NEVARYS_SAUVEGARDE_DESTINATION non définie."

case "$DESTINATION" in
  gs://*)
    derniere="$(gcloud storage ls -l "$DESTINATION/nevarys-*.dump" 2>/dev/null | awk '$2 ~ /T/ {print $2}' | sort | tail -1)" ;;
  *)
    fichier="$(ls -1t "$DESTINATION"/nevarys-*.dump 2>/dev/null | head -1 || true)"
    derniere="${fichier:+$(date -u -d "@$(stat -c %Y "$fichier")" +%Y-%m-%dT%H:%M:%SZ)}" ;;
esac
[[ -n "$derniere" ]] || echec "aucune sauvegarde trouvée dans $DESTINATION"
age_h=$(( ( $(date +%s) - $(date -d "$derniere" +%s) ) / 3600 ))
if (( age_h >= SEUIL_H )); then
  echec "dernière sauvegarde du $derniere : ${age_h} h (seuil ${SEUIL_H} h). Lancer sauvegarder.sh et vérifier le timer."
fi
journal "dernière sauvegarde du $derniere (${age_h} h) : conforme"
