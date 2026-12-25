#!/usr/bin/env bash
# P03 V02 C06 (E3, B-35) — contrôle LOCAL d'une branche avant revue. Lecture seule ; aucun accès réseau.
#   scripts/e02/controle_revue.sh <commit de base>
# Refuse : base sans filiation, commit de fusion, migration existante modifiée ou supprimée, arbre non propre.
# Signale : signatures absentes, fichiers des zones sensibles avec leur empreinte, migrations ajoutées.
# Il ne remplace pas la protection de branche du serveur (indisponible sur l'offre actuelle, B-35) : rien n'empêche
# techniquement de passer outre. Il n'installe aucun hook.
set -Eeuo pipefail
cd "$(git rev-parse --show-toplevel)"
BASE="${1:?commit de base}"
REFUS=0
refus() { echo "REFUS : $1"; REFUS=$((REFUS + 1)); }

echo "branche : $(git rev-parse --abbrev-ref HEAD)"
echo "HEAD    : $(git rev-parse HEAD)"
echo "base    : $(git rev-parse "$BASE")"
git merge-base --is-ancestor "$BASE" HEAD || refus "la base n'est pas un ancêtre de HEAD"
[ -z "$(git status --porcelain)" ] || refus "arbre de travail non propre"
[ -z "$(git rev-list --merges "$BASE..HEAD")" ] || refus "commit de fusion dans la plage"

total=0; sans=0
while read -r commit; do
  total=$((total + 1))
  git cat-file -p "$commit" | sed '/^$/q' | grep -q '^gpgsig' || sans=$((sans + 1))
done < <(git rev-list "$BASE..HEAD")
echo "commits : $total ; commits sans signature : $sans (présence seulement ; vérifier avec la clé de l'auteur)"

modifiees="$(git diff --name-only --no-renames --diff-filter=MD "$BASE" HEAD -- '*/migrations/[0-9]*.py')"
[ -z "$modifiees" ] || { refus "migration existante modifiée ou supprimée"; echo "$modifiees"; }
echo "— migrations ajoutées (à relire)"
git diff --name-only --no-renames --diff-filter=A "$BASE" HEAD -- '*/migrations/[0-9]*.py'
echo "— zones sensibles modifiées (empreinte SHA-256 du contenu de HEAD, à relire une à une)"
git diff --name-only --no-renames --diff-filter=AM "$BASE" HEAD -- .github deploy accounts nevarys core/middleware.py \
  Dockerfile pyproject.toml uv.lock mobile/package-lock.json scripts/e02 |
  while read -r fichier; do
    printf '%s  %s\n' "$(git show "HEAD:$fichier" | sha256sum | cut -d' ' -f1)" "$fichier"
  done
echo "Ce contrôle local ne remplace pas la protection de branche du serveur ni la relecture par une autre personne."
echo "BILAN : $REFUS refus"
[ "$REFUS" = 0 ]
