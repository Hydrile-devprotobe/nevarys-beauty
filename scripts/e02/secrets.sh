#!/usr/bin/env bash
# E02 V02 §8 : deux méthodes de détection des secrets, sur les fichiers suivis ET l'historique, sans aucun réseau.
#   1. gitleaks (image épinglée par son empreinte)     2. detect-secrets (chemin du programme en argument)
# Usage : scripts/e02/secrets.sh <dossier_de_sortie> <programme detect-secrets>
# Les rapports ne contiennent que des emplacements et des empreintes, jamais la valeur trouvée.
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
SORTIE="$(mkdir -p "$1" && cd "$1" && pwd)"; DS="$2"
GITLEAKS=zricethezav/gitleaks@sha256:cdbb7c955abce02001a9f6c9f602fb195b7fadc1e812065883f695d1eeaba854
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/fichiers" "$T/historique"
git archive HEAD | tar -x -C "$T/fichiers"
# toutes les lignes ajoutées par tous les commits, un fichier par commit
for c in $(git rev-list --all); do git show "$c" --unified=0 --format= | { grep '^+' || true; } > "$T/historique/$c.txt"; done
gl() { docker run --rm --network none -v "$1:/repo:ro" -v "$SORTIE:/out" "$GITLEAKS" "${@:2}" --redact --no-banner \
  --report-format json --exit-code 0; }
gl "$PWD" git /repo --log-opts=--all --report-path /out/gitleaks_historique.json >/dev/null 2>&1
gl "$T/fichiers" dir /repo --report-path /out/gitleaks_fichiers.json >/dev/null 2>&1
(cd "$T/fichiers" && "$DS" scan --all-files --no-verify . > "$SORTIE/detect_secrets_fichiers.json")
(cd "$T/historique" && "$DS" scan --all-files --no-verify . > "$SORTIE/detect_secrets_historique.json")
python3 -I - "$SORTIE" "$(git rev-list --all --count)" <<'PY'
import json, sys
d, n = sys.argv[1], sys.argv[2]
print(f"commits examinés : {n}")
for nom in ("gitleaks_historique", "gitleaks_fichiers"):
    print(f"{nom} : {len(json.load(open(f'{d}/{nom}.json')))} détections")
for nom in ("detect_secrets_fichiers", "detect_secrets_historique"):
    r = json.load(open(f"{d}/{nom}.json"))["results"]
    print(f"{nom} : {sum(len(v) for v in r.values())} détections dans {len(r)} fichiers")
PY
