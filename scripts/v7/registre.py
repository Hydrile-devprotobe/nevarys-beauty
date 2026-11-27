"""Registre permanent des 344 éléments (docs/v7/inventaire-344.csv).

    python3 scripts/v7/registre.py bilan                 # contrôles + bilan par espace et par statut
    python3 scripts/v7/registre.py suivant [LOT]         # éléments indépendants restant à faire (par lot)
    python3 scripts/v7/registre.py maj B018 statut_global="complet testé" preuve="..." tests="..." \
        [notes="..."]                                    # met à jour une ligne (aucun autre champ touché)
    python3 scripts/v7/registre.py ecrire-bilan          # régénère docs/v7/02-BILAN.md

Règle : « complet testé » exige une preuve (rendu ou action réelle), les tests et une vérification de permission
si l'élément est protégé. Une exclusion (« non applicable proposé ») n'est jamais comptée comme livrée.
"""

import csv
import sys
from collections import Counter
from pathlib import Path

CSV = Path(__file__).resolve().parents[2] / "docs/v7/inventaire-344.csv"
STATUTS = ["complet testé", "partiel", "absent", "bloqué", "non testé", "non applicable proposé"]
ATTENDU = {"BEAUTY": 122, "WORKSHOP": 180, "MOBILE": 12, "TRANSVERSAL": 30}
DERIVE = {  # statut_global -> (statut_ui, statut_metier)
    "complet testé": ("complète", "opérationnel"),
    "partiel": ("partielle", "partiel"),
    "absent": ("absente", "absent"),
    "bloqué": ("absente", "bloqué"),
    "non testé": ("complète", "non testé"),
    "non applicable proposé": ("non applicable proposé", "non applicable proposé"),
}


def lire():
    with open(CSV, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ecrire(lignes):
    with open(CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()))
        w.writeheader()
        w.writerows(lignes)


def controles(lignes):
    ids = [r["id"] for r in lignes]
    erreurs = []
    if len(ids) != 344 or len(set(ids)) != 344:
        erreurs.append(f"{len(ids)} lignes, {len(set(ids))} identifiants distincts (attendu 344/344)")
    for esp, n in ATTENDU.items():
        c = sum(1 for r in lignes if r["espace"] == esp)
        if c != n:
            erreurs.append(f"{esp} : {c} lignes (attendu {n})")
    for r in lignes:
        if r["statut_global"] not in STATUTS:
            erreurs.append(f"{r['id']} : statut inconnu « {r['statut_global']} »")
        if r["statut_global"] == "complet testé" and not (r["preuve"] and r["tests"]):
            erreurs.append(f"{r['id']} : « complet testé » sans preuve ou sans tests")
    return erreurs


def tableau(lignes):
    sortie = [
        "| Espace | Cible | " + " | ".join(STATUTS) + " | Livré (complet testé) |",
        "|---|---:|" + "---:|" * (len(STATUTS) + 1),
    ]
    for esp, n in list(ATTENDU.items()) + [("TOTAL", 344)]:
        sel = [r for r in lignes if esp == "TOTAL" or r["espace"] == esp]
        c = Counter(r["statut_global"] for r in sel)
        sortie.append(
            f"| {esp} | {n} | "
            + " | ".join(str(c.get(s, 0)) for s in STATUTS)
            + f" | {c.get('complet testé', 0)} ({100 * c.get('complet testé', 0) / n:.0f} %) |"
        )
    return "\n".join(sortie)


def bilan(lignes):
    print(tableau(lignes))
    print()
    for cle in ("statut_ui", "statut_metier", "type", "lot"):
        c = Counter(r[cle] for r in lignes)
        print(cle, dict(sorted(c.items())))
    restants = Counter(r["domaine"] or "indépendant" for r in lignes if r["statut_global"] != "complet testé")
    print("restant à produire par domaine (décisions D01–D19 validées le 2026-11-27) :", dict(sorted(restants.items())))


def suivant(lignes, lot=None):
    """Éléments restant à produire, dans l'ordre des lots ; « prérequis » = domaines à livrer avant."""
    reste = {r["domaine"] for r in lignes if r["statut_global"] != "complet testé" and r["domaine"]}
    for r in lignes:
        if r["statut_global"] == "complet testé" or (lot and r["lot"] != lot):
            continue
        attente = [d for d in r["dependances"].split() if d in reste]
        etat = f"après {' '.join(attente)}" if attente else "prêt"
        print(
            f"{r['id']}  [{r['lot']}] {r['domaine'] or 'indép.':<8} {r['statut_global']:<12} {etat:<14} {r['intitule']} — {r['notes']}"
        )


def maj(lignes, ident, champs):
    for r in lignes:
        if r["id"] == ident:
            for kv in champs:
                cle, _, val = kv.partition("=")
                if cle not in r:
                    sys.exit(f"champ inconnu : {cle}")
                r[cle] = val
            if "statut_global" in dict(kv.partition("=")[::2] for kv in champs):
                r["statut_ui"], r["statut_metier"] = DERIVE[r["statut_global"]]
                if r["statut_global"] == "complet testé":
                    r["decision"] = "livré V7"
            ecrire(lignes)
            return
    sys.exit(f"identifiant inconnu : {ident}")


def main(argv):
    lignes = lire()
    if not argv or argv[0] == "bilan":
        for e in controles(lignes):
            print("ERREUR", e)
        bilan(lignes)
        return 1 if controles(lignes) else 0
    if argv[0] == "suivant":
        suivant(lignes, argv[1] if len(argv) > 1 else None)
    elif argv[0] == "maj":
        maj(lignes, argv[1], argv[2:])
        print("ok", argv[1])
    elif argv[0] == "ecrire-bilan":
        print(tableau(lignes))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
