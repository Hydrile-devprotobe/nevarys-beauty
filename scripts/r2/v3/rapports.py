"""LOT R2 V03 — génère les tableaux du dossier de preuves à partir des mesures brutes (aucune valeur saisie à la main
hors du statut de composition, déclaré ici et relu par le propriétaire).

Usage : python3 -I scripts/r2/v3/rapports.py <dossier cmp> <dossier sortie> <ref git de départ>
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

# Statut de composition par interface (déclaratif, honnête) : reconstruit à partir de la maquette, ou contenu
# historique placé dans la nouvelle coque.
STATUT = {
    "B01": "RECOMPOSÉ (coque, hero, collections, filtres, grille, bandeaux) — écarts de hauteur, photos et pagination",
    "B02": "RECOMPOSÉ (en-tête, catégories, filtres, tri, grille, barre basse) — sans notes, badges ni pagination",
    "B03": "COQUE V03 + CONTENU HISTORIQUE (fiche produit non recomposée ; aucun 360 simulé)",
    "B04": "COQUE V03 + CONTENU HISTORIQUE (parcours d'achat non recomposé)",
    "B05": "COQUE V03 + CONTENU HISTORIQUE (espace client non recomposé)",
    "B06": "COQUE V03 + CONTENU HISTORIQUE (assistant non recomposé ; service indisponible indiqué honnêtement)",
    "B07": "SUPERPOSITION RECONSTRUITE (recherche réelle en <dialog>) — habillage partiel",
    "B08": "SUPERPOSITION RECONSTRUITE (filtres serveur en tiroir, repli sans JS par ancre) — habillage partiel",
    "B09": "SUPERPOSITION RECONSTRUITE (aperçu rapide réel) — habillage partiel",
    "B10": "SUPERPOSITION RECONSTRUITE (panier réel, CSRF conservé, en tiroir) — habillage partiel",
    "A01": "COQUE V03 PUBLIQUE + CONTENU HISTORIQUE (présentation du programme non recomposée)",
    "A02": "COQUE AFFILIATION V03 + CONTENU HISTORIQUE (aucun chiffre ni graphique fictif ; commissions non activées)",
    "A03": "COQUE AFFILIATION V03 + CONTENU HISTORIQUE (liens)",
    "A04": "COQUE AFFILIATION V03 + CONTENU HISTORIQUE (commissions/retraits fermés par défaut)",
    "A05": "COQUE AFFILIATION V03 + CONTENU HISTORIQUE (sécurité) — espace « Prestige » sans service réel",
    "A06": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (gouvernance, hôte WORKSHOP uniquement)",
    "W01": "RECOMPOSÉ (passerelle à deux colonnes ; flux mot de passe puis code TOTP inchangé)",
    "W02": "RECOMPOSÉ (coque, titre, tuiles réelles, panneaux « indisponible » sans service, actions rapides réelles)",
    "W03": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (catalogue)",
    "W04": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (stock)",
    "W05": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (commandes et SAV)",
    "W06": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (campagnes)",
    "W07": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (finance)",
    "W08": "COQUE WORKSHOP V03 + CONTENU HISTORIQUE (équipe et sécurité)",
}


def main(cmp_dir, sortie, depart):
    cmp_dir, sortie = Path(cmp_dir), Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    with open(sortie / "FIDELITE_V03.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "composition", "ssim_moyen", "deltaE76_moyen", "part_pixels_deltaE76_sup_10", "verdict"])
        for ident in STATUT:
            m = json.loads((cmp_dir / f"{ident}_metriques.json").read_text("utf-8"))
            w.writerow(
                [
                    ident,
                    STATUT[ident],
                    m["ssim_moyen"],
                    m["ecart_couleur_moyen_deltaE76"],
                    m["part_pixels_deltaE76_sup_10"],
                    "ÉCART À ARBITRER PAR LE PROPRIÉTAIRE (non validé)",
                ]
            )
    out = subprocess.run(  # noqa: S603 — arguments fixes, aucune entrée non fiable
        ["/usr/bin/git", "diff", "--name-status", "-M", f"{depart}..HEAD"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    sens = {"A": "ajouté", "M": "remplacé/modifié", "D": "supprimé", "R": "renommé"}
    with open(sortie / "INVENTAIRE_AVANT_APRES_V03.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["action", "fichier"])
        for ligne in out:
            parts = ligne.split("\t")
            w.writerow([sens.get(parts[0][0], parts[0]), parts[-1]])
    print(f"{len(STATUT)} interfaces, {len(out)} fichiers dans l'inventaire")


if __name__ == "__main__":
    main(*sys.argv[1:4])
