"""Matrice de fiabilisation du registre (bilan n° 3, § 2) : pour chaque élément, huit dimensions distinctes, et une
vérification automatique des preuves des éléments déclarés « complet testé ».

    python3 scripts/v7/matrice.py          # écrit docs/v7/matrice-344.csv et docs/v7/13-RECONCILIATION-REGISTRE.md

Règle : « complet testé » exige une preuve ET des tests dont les références (fonctions `test_…`, modules) existent
réellement dans le dépôt. Sinon l'élément est signalé « à revérifier » (il n'est pas rétrogradé automatiquement : la
décision est humaine, mais le signalement est écrit)."""

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
REGISTRE = RACINE / "docs/v7/inventaire-344.csv"
SORTIE_CSV = RACINE / "docs/v7/matrice-344.csv"
SORTIE_MD = RACINE / "docs/v7/13-RECONCILIATION-REGISTRE.md"

# API mobile v1 réellement disponible (serveur testé) — jamais synonyme d'interface mobile.
API_PAR_ID = {
    i: "fidélité (GET /api/loyalty, POST /api/loyalty/redeem)" for i in ("B088", "B089", "B090", "B091", "B092", "B093")
}
API_PAR_ID |= {i: "parrainage (GET /api/referral)" for i in ("B096", "B097")}
API_PAR_ID |= {"B100": "cartes (GET /api/gift-cards, POST /api/gift-cards/add)"}
API_PAR_ID |= {i: "notifications (/api/notifications)" for i in ("B101", "B102")}
API_PAR_ID |= {i: "messagerie (/api/messages)" for i in ("B103", "B104")}
API_PAR_ID |= {i: "promotions (GET /api/promotions)" for i in ("B094", "B095")}
API_PAR_ID |= {
    "B106": "FAQ (GET /api/content/faq)",
    "B108": "articles (GET /api/content/articles)",
    "B109": "articles (GET /api/content/articles)",
}

EXTERNE = {}
for i in (
    "B040",
    "B041",
    "B042",
    "B043",
    "B044",
    "B045",
    "B072",
    "B073",
    "B074",
    "B075",
    "B076",
    "B077",
    "B101",
    "B102",
    "B103",
    "B104",
    "B107",
    "W079",
    "W120",
    "W121",
    "W122",
    "W123",
    "W167",
):
    EXTERNE[i] = "SMTP (e-mail non activé : repli par notification interne ou lien privé)"
for i in ("B056", "B057", "B058", "B059", "B060", "B061", "B062", "B063", "B064", "B065"):
    EXTERNE[i] = "Notch Pay (paiement hébergé ; remboursement API non activé)"
EXTERNE |= {
    "B030": "IA (aucun fournisseur activé)",
    "M001": "Push (aucun fournisseur activé)",
    "M002": "Push (aucun fournisseur activé)",
}

DECISIONS_COMMERCIALES = {"D06", "D07", "D08", "D09"}
DECISIONS_JURIDIQUES = {"D17", "D19"}


def ensemble_des_tests():
    noms, fichiers = set(), set()
    for f in RACINE.rglob("test*.py"):
        if ".venv" in f.parts or "node_modules" in f.parts:
            continue
        fichiers.add(f.stem)
        noms.update(re.findall(r"def (test_\w+)", f.read_text(encoding="utf-8", errors="ignore")))
    for f in (RACINE / "mobile/tests").glob("*.ts"):
        fichiers.add(f.stem)
    return noms, fichiers


def verifier_preuves(ligne, noms, fichiers):
    """None si rien à signaler ; sinon la raison."""
    if not ligne["preuve"].strip():
        return "preuve vide"
    if not ligne["tests"].strip():
        return "tests vides"
    jetons = set(re.findall(r"\btest_\w+", ligne["tests"])) - {"test_"}
    manquants = [j for j in jetons if j not in noms and j not in fichiers and not any(n.startswith(j) for n in noms)]
    if manquants:
        return "référence(s) de test introuvable(s) : " + ", ".join(sorted(manquants)[:3])
    return None


def _tests(r, sg, verification):
    """Distingue les tests exécutés par la CI (Django, Node) des scripts Chromium lancés à la main (hors CI)."""
    if sg != "complet testé":
        return "partiels" if r["tests"].strip() else "non"
    if verification:
        return f"à revérifier ({verification})"
    cite_ci = re.search(r"test_|\.tests\b|Tests\b|Test\b|tests/|\.test\.|unit|recette", r["tests"])
    return "oui (CI : Django/Node)" if cite_ci else "script Chromium seulement (hors CI)"


def main():
    lignes = list(csv.DictReader(open(REGISTRE, encoding="utf-8")))
    noms, fichiers = ensemble_des_tests()
    sortie, a_revoir, restants = [], [], defaultdict(list)
    for r in lignes:
        espace, sg = r["espace"], r["statut_global"]
        web = espace in ("BEAUTY", "WORKSHOP", "TRANSVERSAL")
        mobile_txt = r["mobile"]
        interface_mobile = (
            "non applicable (WORKSHOP)"
            if espace == "WORKSHOP"
            else "élément mobile : voir statut"
            if espace == "MOBILE"
            else "présente (V4–V5), non revérifiée sur appareil"
            if "interface présente" in mobile_txt
            else "absente (lot L8)"
            if "absente" in mobile_txt
            else "non applicable ou spécifique"
        )
        api = API_PAR_ID.get(r["id"], "")
        if not api and "interface présente" in mobile_txt:
            api = "catalogue, commande, jeton, favoris (API historique)"
        verification = verifier_preuves(r, noms, fichiers) if sg == "complet testé" else None
        if verification:
            a_revoir.append((r["id"], r["intitule"], verification))
        validation = []
        if r["domaine"] in DECISIONS_COMMERCIALES:
            validation.append("commerciale (paramètres de recette à valider)")
        if r["domaine"] in DECISIONS_JURIDIQUES or r["id"] in ("B071", "B112", "B113", "B114", "B115", "B116", "B117"):
            validation.append("juridique / fiscale")
        if r["id"] in ("B098", "B099", "B100", "W089", "W090", "W091"):
            validation.append("juridique (validité des cartes cadeaux)")
        sortie.append(
            {
                "id": r["id"],
                "espace": espace,
                "intitule": r["intitule"],
                "domaine": r["domaine"] or "indépendant",
                "statut_global": sg,
                "interface_web": {"complète": "oui", "partielle": "partielle"}.get(r["statut_ui"], "non")
                if web
                else "non applicable",
                "fonction_metier": {"opérationnel": "oui", "partiel": "partielle", "non testé": "non testée"}.get(
                    r["statut_metier"], "non"
                ),
                "api_mobile_disponible": api or ("non applicable" if espace == "WORKSHOP" else "non"),
                "interface_mobile": interface_mobile,
                "tests_automatises": _tests(r, sg, verification),
                "tests_appareil_reel": "non applicable (WORKSHOP)" if espace == "WORKSHOP" else "non réalisés",
                "dependance_externe": EXTERNE.get(r["id"], "aucune"),
                "validation_commerciale_juridique": "; ".join(validation) or "aucune requise connue",
            }
        )
        if sg != "complet testé":
            restants[r["domaine"] or "indépendant"].append((r["id"], r["intitule"], sg, r["notes"][:90]))
    with open(SORTIE_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sortie[0].keys()))
        w.writeheader()
        w.writerows(sortie)
    c = Counter(s["statut_global"] for s in sortie)
    complets = c["complet testé"]
    md = [
        "# Réconciliation du registre (bilan n° 3, § 2)",
        "",
        f"Généré par `scripts/v7/matrice.py` à partir de `inventaire-344.csv`. **{complets} / {len(lignes)} éléments « complet testé »** ; "
        f"{len(lignes) - complets} restent à finaliser (aucun n'est compté comme terminé).",
        "",
        "## Éléments à revérifier parmi les « complet testé »",
        "",
    ]
    md += [f"- {i} {n} — {raison}" for i, n, raison in a_revoir] or [
        "Aucun : toutes les références de test citées existent dans le dépôt."
    ]
    md += [
        "",
        "## Éléments non terminés, par domaine (aucun double comptage : chaque identifiant n'apparaît qu'une fois)",
        "",
    ]
    for domaine in sorted(restants):
        md.append(f"### {domaine} ({len(restants[domaine])})")
        md += [f"- {i} {n} — **{s}**{(' : ' + note) if note else ''}" for i, n, s, note in restants[domaine]]
        md.append("")
    identifiants = [s["id"] for s in sortie]
    md += [f"Contrôle d'unicité : {len(identifiants)} identifiants, {len(set(identifiants))} distincts."]
    SORTIE_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(
        f"{complets} complets ; à revérifier : {len(a_revoir)} ; unicité : {len(identifiants) == len(set(identifiants))}"
    )
    for i, n, raison in a_revoir[:40]:
        print(" -", i, n, "|", raison)


main()
