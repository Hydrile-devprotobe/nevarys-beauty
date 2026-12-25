#!/usr/bin/env bash
# E02 V02 : SBOM CycloneDX 1.5 (Python et mobile, sans les dépendances de développement) depuis les fichiers
# de verrouillage, validés, générés DEUX fois.
# Usage : scripts/e02/sbom.sh <dossier_de_sortie>    (nécessite uv et npm ; l'image de conteneur n'est pas couverte)
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
SORTIE="$(mkdir -p "$1" && cd "$1" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
for i in 1 2; do
  uv export --frozen --no-dev --format cyclonedx1.5 -q > "$T/python$i.json"
  (cd mobile && npm sbom --sbom-format cyclonedx --package-lock-only --omit dev) > "$T/mobile$i.json"
done
uv run --no-project -q --with 'cyclonedx-python-lib[json-validation]==11.14.0' python -I - "$T" "$SORTIE" <<'PY'
import hashlib, json, sys
from cyclonedx.schema import SchemaVersion
from cyclonedx.validation.json import JsonStrictValidator

entree, sortie = sys.argv[1], sys.argv[2]
validateur = JsonStrictValidator(SchemaVersion.V1_5)
echec = False
for nom in ("python", "mobile"):
    ensembles = []
    for i in (1, 2):
        with open(f"{entree}/{nom}{i}.json") as f:
            sbom = json.load(f)
        relations = {}  # npm répète certaines relations, ce que le schéma refuse : fusion par référence
        for relation in sbom.get("dependencies", []):
            relations.setdefault(relation["ref"], set()).update(relation.get("dependsOn", []))
        sbom["dependencies"] = [{"ref": r, "dependsOn": sorted(d)} for r, d in sorted(relations.items())]
        ensembles.append(sorted(f"{c['name']}@{c.get('version', '')}" for c in sbom["components"]))
    texte = json.dumps(sbom, indent=2)
    erreur = validateur.validate_str(texte)
    with open(f"{sortie}/sbom-{nom}.cdx.json", "w") as f:
        f.write(texte)
    identiques = ensembles[0] == ensembles[1]
    empreinte = hashlib.sha256("\n".join(ensembles[1]).encode()).hexdigest()[:16]
    print(f"{nom} : {len(ensembles[1])} composants ; schéma 1.5 : {'valide' if erreur is None else 'INVALIDE'} ; "
          f"deux générations identiques : {'oui' if identiques else 'NON'} ; empreinte des composants : {empreinte}")
    echec = echec or erreur is not None or not identiques
sys.exit(1 if echec else 0)
PY
