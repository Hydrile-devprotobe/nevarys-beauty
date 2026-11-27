"""Génère docs/v7/02-BILAN-INITIAL.md et docs/v7/03-CORRESPONDANCE-V6.md depuis le registre."""

import csv
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
if (RACINE / "docs/v7/02-BILAN-INITIAL.md").exists() and "--force" not in sys.argv:
    raise SystemExit(
        "Le bilan initial est figé (état au commit 5893d91). Utiliser --force pour le régénérer depuis le registre actuel."
    )
L = list(csv.DictReader(open(RACINE / "docs/v7/inventaire-344.csv", encoding="utf-8")))
V6 = list(csv.DictReader(open(RACINE / "docs/interface-audit/inventaire.csv", encoding="utf-8")))
tab = subprocess.run(
    [sys.executable, "scripts/v7/registre.py", "ecrire-bilan"], capture_output=True, text=True, cwd=RACINE, check=True
).stdout
inverse = defaultdict(list)
for r in L:
    for v in r["v6_ids"].split():
        inverse[v].append(r["id"])

# --- bilan
c = Counter(r["statut_global"] for r in L)
ind = [r for r in L if not r["dependances"] and r["statut_global"] not in ("complet testé", "non applicable proposé")]
dep = [r for r in L if r["dependances"] and r["statut_global"] != "non applicable proposé"]
par_lot = Counter(r["lot"] for r in L if r["statut_global"] != "complet testé")
b = [
    "# Bilan initial V7 (phase 0) — état réel au commit 5893d91\n",
    "Source : `inventaire-344.csv` (une ligne par ID du référentiel maître), construit sur l'état du code et des 98 lignes V6. Chaque statut « complet testé » porte sa preuve et ses tests (hérités de V6, à ré-auditer en L9).\n",
    "## Bilan par espace et par statut\n",
    tab,
    "",
    f"**Livré et testé : {c['complet testé']} / 344 ({100 * c['complet testé'] / 344:.0f} %).** Le reste n'est pas gonflé : partiel, absent, bloqué, non testé et exclusion proposée restent visibles séparément.\n",
    "## Lecture\n",
    f"- **{len(ind)} éléments indépendants** (aucune règle métier nouvelle) restent à réaliser ou à vérifier : ils sont lancés sans attendre de validation (lots L1, L6, L7, L8).",
    f"- **{len(dep)} éléments** dépendent d'une décision groupée (fiche `01-FICHE-DECISIONS.md`, domaines D01 à D19) : ils ne seront pas implémentés avant validation.",
    "- 4 éléments sont **bloqués** par un service externe non défini (assistant IA, push mobile, e-mails de production).",
    "- 1 exclusion est **proposée** (B117 cookies) : elle exige une validation explicite et ne compte pas comme livrée.",
    "- Les 344 IDs sont tous présents, une seule fois, avec leur correspondance V6 (plusieurs-à-plusieurs).\n",
    "## Éléments restants par lot\n",
    "| Lot | Restants (hors complet testé) |",
    "|---|---:|",
]
b += [f"| {k} | {v} |" for k, v in sorted(par_lot.items())]
b += [
    "",
    "## Écarts avec l'inventaire V6\n",
    f"- V6 comptait 98 lignes ; {sum(1 for v in V6 if inverse.get(v['id']))} d'entre elles recouvrent des IDs V7 (plusieurs-à-plusieurs) et {sum(1 for v in V6 if not inverse.get(v['id']))} n'ont pas d'ID V7 (`inventaire-hors-referentiel.csv`). Les écrans de l'application (boutique, fiche, panier, paiement, suivi) sont rattachés aux IDs BEAUTY correspondants.",
    "- Les 15 « absentes » de V6 correspondent à de nombreux IDs V7 : une ligne V6 « comptes clients » couvre ici une vingtaine d'IDs. Les deux inventaires ne sont donc pas directement comparables.",
    "- **Errata V6** (statuts corrigés à la baisse, voir `04-ERRATA-V6.md`) : B-028 (bandeau réseau, squelette), T-002 (confirmations par dialog), T-004 (squelettes) étaient classés « complète » ; ces éléments n'existent que dans le prototype `design/` et sont désormais « absent ». Aucune autre ligne V6 n'a été reclassée.",
    "",
]
(RACINE / "docs/v7/02-BILAN-INITIAL.md").write_text("\n".join(b), encoding="utf-8")

# --- correspondance
m = [
    "# Correspondance individuelle V6 → V7\n",
    "Chaque ligne de l'inventaire V6 (98) est reliée aux IDs du référentiel V7 qu'elle recouvre ; la relation est plusieurs-à-plusieurs. Les lignes sans ID V7 sont listées dans `inventaire-hors-referentiel.csv`.\n",
    "| ID V6 | Espace | Intitulé V6 | Statut V6 | IDs V7 recouverts | Nb |",
    "|---|---|---|---|---|---:|",
]
for v in V6:
    ids = inverse.get(v["id"], [])
    m.append(
        f"| {v['id']} | {v['espace']} | {v['intitule'][:70]} | {v['statut_ui']} | {', '.join(ids) if ids else '— (hors référentiel)'} | {len(ids)} |"
    )
m += [
    "",
    f"Lignes V6 avec correspondance : {sum(1 for v in V6 if inverse.get(v['id']))} / {len(V6)}.",
    f"IDs V7 reliés à au moins une ligne V6 : {sum(1 for r in L if any(x in {v['id'] for v in V6} for x in r['v6_ids'].split()))} / 344 (les autres sont des éléments entièrement nouveaux ou sans équivalent V6, marqués « — »).",
]
(RACINE / "docs/v7/03-CORRESPONDANCE-V6.md").write_text("\n".join(m), encoding="utf-8")
print(
    sum(1 for r in L if any(x in {v["id"] for v in V6} for x in r["v6_ids"].split())),
    "IDs reliés ;",
    sum(1 for v in V6 if not inverse.get(v["id"])),
    "V6 sans ID",
)
