#!/usr/bin/env bash
# LOT 08 — tâches planifiées financières (simulation), avec verrou anti-chevauchement, délai maximal et journal.
#
#   tache-financiere.sh retraits       reprise des émissions orphelines, interrogation des retraits en cours,
#                                      péremption des demandes sensibles (retraits_traiter ; sans effet si les retraits sont désactivés)
#   tache-financiere.sh rapprochement  rapprochement COMPLET par lots, constats consignés (commissions_rapprocher --par-lots --consigner)
#   tache-financiere.sh invariants     contrôle en lecture seule (nevarys_controle_invariants) : un écart alerte
#
# NEVARYS_TACHE_DELAI_S : délai maximal (défaut 300 s pour retraits, 1 800 s pour rapprochement). Aucun appel réseau de paiement
# (adaptateur « simulé » seul). Un constat critique du rapprochement sort en erreur : l'unité systemd alerte (OnFailure).
source "$(dirname "$0")/lib.sh"

tache="${1:-}"
case "$tache" in
  retraits) commande=(python manage.py retraits_traiter); delai="${NEVARYS_TACHE_DELAI_S:-300}" ;;
  rapprochement) commande=(python manage.py commissions_rapprocher --par-lots --consigner); delai="${NEVARYS_TACHE_DELAI_S:-1800}" ;;
  invariants) commande=(python manage.py nevarys_controle_invariants); delai="${NEVARYS_TACHE_DELAI_S:-900}" ;;
  *) echec "usage : tache-financiere.sh retraits|rapprochement|invariants" ;;
esac
verrou="${NEVARYS_ETAT:-/var/lib/nevarys}/verrou-$tache.lock"
mkdir -p "$(dirname "$verrou")"
exec 9>"$verrou"
flock -n 9 || { journal "tâche $tache déjà en cours : passage ignoré"; exit 0; }
journal "tâche $tache : début (délai max ${delai}s)"
if timeout "$delai" docker compose -p "$NEVARYS_PROJET" -f "$DEPLOY_DIR/compose.prod.yml" --env-file "$COMPOSE_ENV" exec -T taches "${commande[@]}"; then
  journal "tâche $tache : terminée"
  resoudre "tache-$tache"
else
  code=$?
  gravite=elevee
  [[ "$tache" != invariants ]] || gravite=critique
  if [[ "$code" == 124 ]]; then alerte "tache-$tache" "tâche $tache : délai de ${delai}s dépassé" "$gravite"
  else alerte "tache-$tache" "tâche $tache : échec (code $code)" "$gravite"; fi
  exit "$code"
fi
