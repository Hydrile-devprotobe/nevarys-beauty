"""Consigne la validation D01–D19 (27 nov. 2026) dans le registre : colonnes `domaine` et `validation`,
`dependances` = prérequis réels, `decision` = décision validée. Idempotent (ne touche pas aux statuts livrés)."""

import csv
from pathlib import Path

CSV = Path(__file__).resolve().parents[2] / "docs/v7/inventaire-344.csv"
DATE = "validé 2026-11-27"
# domaine : (verdict, prérequis de domaines, condition ou paramètre clé)
DOMAINES = {
    "D01": (
        "VALIDÉ option A+",
        "",
        "OTP e-mail 6 chiffres, 10 min, 5 essais ; achat invité conservé ; conservation soumise à validation juridique",
    ),
    "D02": (
        "VALIDÉ A puis B",
        "D01",
        "CRM consolidé puis enrichi ; accès par rôle ; journalisation des accès sensibles",
    ),
    "D03": ("VALIDÉ A et B", "", "preuve d'achat, commande livrée, 1 avis par ligne, modération, moyenne dès 3 avis"),
    "D04": (
        "VALIDÉ AVEC CONDITIONS",
        "D01",
        "favoris et recommandations déterministes ; IA : architecture et interface sans fournisseur actif",
    ),
    "D05": (
        "VALIDÉ option C",
        "D01 D17",
        "mensuel/bimestriel/trimestriel ; renouvellement manuel ; aucun prélèvement automatique",
    ),
    "D06": ("VALIDÉ option C", "", "cumul interdit ; validation Direction au-delà de 20 % ; paramètres configurables"),
    "D07": (
        "VALIDÉ option B",
        "D01 D06",
        "NÉVARYS PRIVILÈGE ; paramètres de recette ; activation commerciale après validation marges et compta",
    ),
    "D08": ("VALIDÉ option A", "D01 D07", "200 + 200 points ; 10 récompenses/an ; protection comptes multiples"),
    "D09": ("VALIDÉ option A", "D01", "montants 5 000 à 100 000 FCFA ; validité 12 mois sous réserve juridique"),
    "D10": (
        "VALIDÉ option B",
        "D01",
        "réponse cible 24 h ouvrées ; pièces JPEG/PNG/PDF 5 Mo ; aucun prestataire externe activé",
    ),
    "D11": ("VALIDÉ option B", "", "articles, tutoriels, vidéos, FAQ ; hébergement NÉVARYS ; droits vérifiés"),
    "D12": (
        "VALIDÉ option B",
        "D01 D05 D06 D07 D10 D17",
        "indicateurs définis et réconciliés ; exports CSV/PDF ; fuseau Africa/Douala",
    ),
    "D13": ("VALIDÉ option B limitée", "", "aucun secret visible ; SMTP préparé sans activation"),
    "D14": ("VALIDÉ option B", "", "Direction seulement ; saisie manuelle des incidents ; aucun état simulé"),
    "D15": ("VALIDÉ option A", "", "aucun écrasement direct du stock ; retrait désactivé sans point réel"),
    "D16": (
        "VALIDÉ option B",
        "",
        "marques et familles administrables ; meilleures ventes 30 jours configurable ; ne pas inventer",
    ),
    "D17": ("VALIDÉ option C", "", "remboursements manuels tracés ; factures PDF soumises à validation fiscale"),
    "D18": (
        "VALIDÉ option B avec conditions",
        "D10",
        "aucun fournisseur push activé, aucune APK reconstruite sans autorisation",
    ),
    "D19": (
        "VALIDÉ AVEC CONDITIONS",
        "",
        "six espaces légaux ; R1 page Cookies et données ; textes provisoires signalés",
    ),
}


def main():
    with open(CSV, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    for r in lignes:
        if "domaine" not in r:  # première consignation : l'ancienne colonne portait le domaine
            r["domaine"] = r["dependances"]
        d = r["domaine"]
        if not d:
            r.setdefault("validation", "sans décision requise (indépendant)")
            r["dependances"] = ""
            continue
        verdict, prerequis, condition = DOMAINES[d]
        if r["statut_metier"] == "à arbitrer":
            r["statut_metier"] = "absent"  # l'arbitrage est rendu : l'élément est à produire
        r["validation"] = f"{d} {verdict} — {DATE}"
        r["dependances"] = prerequis
        if r["statut_global"] == "complet testé":
            continue
        if r["id"] == "B117":  # R1 retenue : l'exclusion est abandonnée, l'élément reste à produire
            r["statut_global"], r["statut_ui"], r["statut_metier"] = "absent", "absente", "absent"
            r["notes"] = (
                "Exclusion abandonnée : D19 R1 validée (page « Cookies et données »). Audit : docs/v7/05-AUDIT-COOKIES-TRACEURS.md"
            )
        if r["statut_global"] == "bloqué":
            r["decision"] = (
                f"{d} validé — fonction réelle bloquée (activation d'un service externe sur autorisation distincte) ; architecture/interface à préparer, jamais déclarée complète sans preuve réelle"
            )
        else:
            r["decision"] = f"{d} validé — à réaliser ({condition})"
    cles = list(lignes[0].keys())
    for c in ("domaine", "validation"):
        if c not in cles:
            cles.append(c)
    with open(CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cles)
        w.writeheader()
        w.writerows(lignes)
    print(len(lignes), "lignes consignées")


if __name__ == "__main__":
    main()
