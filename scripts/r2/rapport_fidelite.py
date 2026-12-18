# ruff: noqa: E501
"""LOT R2 — génère RAPPORT_FIDELITE_R2.md (grille qualitative T02 par ID) à partir du manifeste R1 V02 et du registre.

    python3 -I scripts/r2/rapport_fidelite.py <manifest.json du ZIP R1> <dossier de sortie> <SHA code>

Pas de pourcentage de fidélité : statuts PASS / ÉCART À ARBITRER / NON APPLICABLE JUSTIFIÉ, avec justification.
Le jugement est celui de l'intégrateur (coordinateur unique) : il n'est ni une revue indépendante ni une validation du propriétaire.
"""

import json
import sys
from pathlib import Path

P, E, NA = "PASS", "ÉCART À ARBITRER", "NA JUSTIFIÉ"
CRITERES = [
    "Structure/hiérarchie",
    "Identité/couleurs/typo",
    "Composants et états",
    "Contenu et actions réels",
    "Adaptation mobile",
    "Mouvement/profondeur/repli",
    "Accessibilité",
]
# c1, c3, c6 par ID ; c2, c4, c5, c7 identiques pour tous (voir en-tête du rapport).
GRILLE = {
    "B01": (
        E,
        E,
        E,
        "Scène noir/or, hero réel, sélection, univers, bandeau paiement. Absents : visage éditorial, blocs Concierge/Privilège, ‘Crystal Filters’ d'accueil (contenus non validés).",
    ),
    "B02": (
        E,
        E,
        P,
        "Pastilles de catégories, grille 4–5 colonnes, cartes en verre, tiroir de filtres. Absents : notes ★, pagination numérotée, bannière photographique, prix en euros (volontairement XAF).",
    ),
    "B03": (
        E,
        E,
        P,
        "Galerie à visionneuse, variantes, prix FCFA, réassurance. Absents : rotation 360 (aucun média 360), onglets, notes olfactives, produits associés visuels.",
    ),
    "B04": (
        E,
        E,
        P,
        "Stepper, blocs numérotés, récapitulatif collant, Mobile Money seul. Absents : carte/PayPal/portefeuille (non existants), points fidélité.",
    ),
    "B05": (
        E,
        E,
        P,
        "Menu latéral en verre, tableau de bord. Absents : cartes de points, dernière commande avec frise, favoris en vignettes (données non exposées sur cette vue).",
    ),
    "B06": (
        E,
        E,
        P,
        "Service d'assistant non activé : message honnête, aucune réponse simulée. Chat, suggestions et raccourcis des maquettes absents.",
    ),
    "B07": (
        E,
        E,
        P,
        "Dialogue modal réel (champ, catégories, accès rapide) ; Échap, focus restitué. Absents : suggestions instantanées, vignettes produits, recherches récentes (aucun stockage navigateur par politique).",
    ),
    "B08": (
        E,
        E,
        P,
        "Tiroir réel (catégories, marque, famille, prix, disponibilité, tri) ; repli :target sans JS. Absents : genre, concentration, contenance (pas de filtre serveur).",
    ),
    "B09": (
        E,
        E,
        P,
        "Aperçu modal (image, nom, prix, ajout ou fiche). Absents : galerie latérale, 360, notes olfactives.",
    ),
    "B10": (
        P,
        P,
        P,
        "Tiroir du vrai panier : lignes, quantités, retrait, code promo, total FCFA, CTA ; repli /panier/. Absents : réduction/points fidélité (données absentes).",
    ),
    "A01": (
        E,
        E,
        E,
        "Héros thématisé avec les atouts réels du programme pilote. Aucun chiffre des maquettes (25 %, 12 000 affiliés, 2,4 M€) : non validés.",
    ),
    "A02": (
        E,
        E,
        E,
        "Menu latéral Affiliation, statut et code public. Absents : KPI, courbe, paliers, campagnes (commissions fermées : aucun solde calculé).",
    ),
    "A03": (
        E,
        E,
        E,
        "Liens personnels révocables. Absents : campagnes, codes promo, QR, ressources (non fournis par le serveur).",
    ),
    "A04": (
        E,
        E,
        E,
        "État fermé affiché honnêtement, action indisponible non stylée comme active. Absents : solde, graphique, rails (aucun solde fictif).",
    ),
    "A05": (
        E,
        E,
        E,
        "Sécurité et aide réelles. Absents : profil, paliers, réalisations, indicateur 2FA (aucun indicateur fictif).",
    ),
    "A06": (
        E,
        E,
        E,
        "Vue d'administration réelle sur l'hôte WORKSHOP (candidatures, affiliés, liens, journal). Absents : KPI agrégés, donut, tableau enrichi des maquettes.",
    ),
    "W01": (
        E,
        E,
        E,
        "Carte d'authentification thématisée, séquence MFA serveur inchangée. Absents : panneau d'identité, tuiles d'équipes, pastilles d'état de sécurité (non garanties en recette).",
    ),
    "W02": (
        E,
        E,
        E,
        "Menu groupé, indicateurs et ‘à traiter’ réels en tuiles lumineuses. Absents : courbe, donut, tendances (aucune série fournie).",
    ),
    "W03": (
        E,
        E,
        E,
        "Tableau, filtres, statuts, complétude. Absents : panneau détail latéral, canaux de diffusion, vitrines (fiche produit dédiée existante).",
    ),
    "W04": (
        E,
        E,
        E,
        "Onglets, tableaux de stock, alertes. Absents : donut de répartition, valeur du stock (non calculée).",
    ),
    "W05": (
        E,
        E,
        E,
        "Liste des commandes et fiche détail. Absents : volet détail adjacent avec chronologie sur la liste.",
    ),
    "W06": (E, E, E, "Campagnes, médias, contenus réels. Absents : ROAS, audience, planning visuel."),
    "W07": (
        E,
        E,
        E,
        "Tuiles de montants exacts en FCFA entiers, états fermés/simulés. Absents : courbe de revenus, donut, transactions enrichies.",
    ),
    "W08": (
        E,
        E,
        E,
        "Équipe, rôles, invitations réels, bandeau de politique MFA. Absents : score de sécurité, matrice visuelle des permissions.",
    ),
}


EFFETS = {
    "B01": "Effets (raffinement) : halos or, filigrane, plans superposés, visuel d'ouverture incliné au pointeur (3D décorative), apparition des sections sous le premier écran.",
    "B02": "Effets : cartes en verre avec reflet, relief au survol, apparition des sections sous le premier écran, tiroir de filtres animé 280 ms.",
    "B03": "Effets : poster produit incliné au pointeur (3D décorative, aucune fausse rotation 360), halo thématique, accordéons en verre ; galerie collante conservée.",
    "B05": "Composition : tuiles du salon (commandes, adresses, favoris) à partir des données réelles du compte.",
    "A01": "Effets : cristal d'améthyste décoratif (CSS), héros en verre.",
    "A02": "Composition : statistiques de l'affilié en tuiles (valeurs réelles, seuil de confidentialité conservé).",
    "A03": "Composition : cartes en verre thème Affiliation.",
    "W01": "Effets : anneaux lumineux or/violet derrière la carte d'authentification (décor, aucun indicateur d'état de sécurité).",
    "W02": "Effets : obsidienne, halo violet, filet d'or, indicateurs lumineux ; cibles 44 px.",
    "W07": "Composition : tuiles de montants exacts FCFA, sans coupure.",
}


def main(manifeste, sortie, sha):
    man = {m["id"]: m for m in json.loads(Path(manifeste).read_text(encoding="utf-8"))}
    lignes = [
        "# Rapport de fidélité R2 — grille qualitative par interface",
        "",
        f"SHA du code évalué : `{sha}`. Captures : `captures_R2.zip` (manifeste + SHA-256) ; originaux : ZIP R1 V02 (non publiés dans les statiques).",
        "Méthode : captures Chromium (1440 px et 390 px, 6 largeurs pour le débordement), vraie URL, profil fictif autorisé, overlay ouvert pour B07–B10.",
        "Jugement de l'intégrateur seul : **ni revue indépendante ni validation du propriétaire**. Aucun pourcentage de fidélité n'est avancé.",
        "Critères communs : *Identité/couleurs/typo* PASS (tokens R1 V02, Manrope/Playfair locales) ; *Contenu et actions réels* PASS (aucune donnée ni fonction fictive, FCFA entiers) ;",
        "*Adaptation mobile* PASS (390 px et 320 px sans débordement, tableaux défilants localement) ; *Accessibilité* PASS sous réserve (axe-core 0 violation, contrastes mesurés, clavier ; lecteur d'écran NON RÉALISÉ).",
        "Une page qui ne reçoit que le thème global n'est pas PASS : c'est pourquoi la plupart des lignes sont ‘ÉCART À ARBITRER’ (composition des maquettes non reproduite faute de médias ou de données réels).",
        "",
        "| ID | Interface | Original (SHA-256, px) | Structure | Identité | Composants/états | Contenu réel | Mobile | Mouvement/repli | Accessibilité |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    detail = []
    total = {P: 0, E: 0}
    for i, (c1, c3, c6, note) in GRILLE.items():
        m = man[i]
        orig = f"`{m['sha256'][:12]}…` {m['largeur_px']}×{m['hauteur_px']}"
        lignes.append(f"| {i} | {m['intitule_original']} | {orig} | {c1} | {P} | {c3} | {P} | {P} | {c6} | {P}* |")
        detail.append(
            f"### {i} — {m['intitule_original']} ({m['hote_cible']})\n- Captures : `captures/{i}_1440.png`, `captures/{i}_390.png`.\n- Constat : {note}\n"
        )
        total[P if c1 == P and c3 == P else E] += 1
    lignes += [
        "",
        "\\* sous réserve des contrôles humains non réalisés (lecteur d'écran, appareils réels).",
        "",
        f"Synthèse : {total[P]} interface(s) sans écart de composition (B10), {total[E]} avec écart(s) à arbitrer ; aucun FAIL ouvert. Les écarts sont des absences de média, de donnée ou de fonction réelle, jamais des fonctions simulées.",
        "",
        "## Détail par interface",
        "",
    ] + detail
    (Path(sortie) / "RAPPORT_FIDELITE_R2.md").write_text("\n".join(lignes), encoding="utf-8")
    print("ok", total)


if __name__ == "__main__":
    main(*sys.argv[1:4])
