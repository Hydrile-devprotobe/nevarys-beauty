#!/usr/bin/env bash
# Retour arrière vers le digest précédent (ou celui donné), selon le schéma.
#
#   retour-arriere.sh [image@sha256:digest]
#
# Le code précédent ne peut tourner que s'il connaît toutes les migrations
# appliquées en base. Le script compare les migrations appliquées
# (django_migrations) à celles livrées dans l'image cible :
#   - aucune migration inconnue : bascule immédiate, sans toucher aux données ;
#   - migrations inconnues : refus. Deux voies (RUNBOOK.md § Retour arrière) :
#     corriger en avant (nouvelle release), ou restaurer la sauvegarde prise
#     avant la release avec perte des écritures depuis (décision du propriétaire).
source "$(dirname "$0")/lib.sh"

CIBLE="${1:-$(cat "$RELEASES/precedente" 2>/dev/null || true)}"
[[ -n "$CIBLE" ]] || echec "aucun digest précédent dans $RELEASES/precedente ; passez l'image en argument."
verifier_digest "$CIBLE"
COURANTE="$(image_courante)"
journal "retour arrière : $COURANTE → $CIBLE"
if [[ "${NEVARYS_AUTORISER_TAG:-0}" != "1" ]]; then docker pull -q "$CIBLE" >/dev/null; fi

appliquees="$(compose exec -T db sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT app || chr(46) || name FROM django_migrations ORDER BY 1"')"
connues="$(IMAGE="$CIBLE" compose run --rm --no-deps -T web python -c '
import django; django.setup()
from django.db.migrations.loader import MigrationLoader
print("\n".join(sorted(f"{a}.{n}" for a, n in MigrationLoader(None, ignore_no_migrations=True).disk_migrations)))')"
inconnues="$(comm -23 <(sort <<<"$appliquees") <(sort <<<"$connues") || true)"
if [[ -n "$inconnues" ]]; then
  journal "migrations appliquées inconnues de l'image cible :"
  printf '  %s\n' $inconnues >&2
  echec "retour arrière refusé : schéma plus récent que le code cible (RUNBOOK.md § Retour arrière)."
fi

remplacer_image "$CIBLE"
compose up -d --no-build --wait --wait-timeout 120 web taches caddy
controles_fonctionnels || echec "contrôles en échec après retour arrière : intervention manuelle."
printf '%s\n' "$CIBLE" > "$RELEASES/courante"
printf '%s\n' "$COURANTE" > "$RELEASES/precedente"
printf '%s retour-arriere %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$CIBLE" >> "$RELEASES/historique"
journal "retour arrière terminé ; image courante $CIBLE"
