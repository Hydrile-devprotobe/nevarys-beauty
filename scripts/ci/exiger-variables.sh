#!/usr/bin/env bash
# Refus explicite si une variable obligatoire est absente. N'affiche jamais de valeur.
set -euo pipefail
manque=()
for nom in "$@"; do [ -n "${!nom:-}" ] || manque+=("$nom"); done
[ ${#manque[@]} -eq 0 ] || {
  echo "::error::Configuration obligatoire absente : ${manque[*]}. La définir dans les variables du dépôt ; aucune valeur par défaut."
  exit 1
}
