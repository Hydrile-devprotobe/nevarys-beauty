# Stratégie de points de rupture

Les points de rupture sont choisis **d'après le contenu** (le moment où un composant n'a plus la place), pas d'après des modèles d'appareils. La base CSS est *mobile-first* : les règles sans media query visent le plus petit écran.

## Web (`static/css/nevarys.css`)

| Seuil | Déclencheur de contenu | Effet |
|---|---|---|
| ≤ 380 px | le résumé de la barre d'achat ne tient plus à côté du bouton | sous-ligne masquée, total conservé |
| ≤ 419 px | logo WORKSHOP + badge d'environnement + bouton Menu | logo réduit à 32 px |
| ≤ 599 px | détail de l'environnement WORKSHOP | conservé pour les lecteurs d'écran, badge seul à l'écran |
| grille intrinsèque | `repeat(auto-fill, minmax(min(100%, 8.5rem), 1fr))` | 2 colonnes à 320 px, 3 dès ~600 px, 1 colonne si le texte est agrandi |
| ≥ 720 px | formulaires sur deux colonnes, pied de page en 4 colonnes | |
| conteneur ≤ 820 px (*container query*) | un tableau WORKSHOP ne tient plus dans **son** panneau | tableau en cartes, libellés visibles ; repli par media query ≤ 719 px |
| ≥ 900 px | place pour la barre latérale WORKSHOP de 248 px | barre latérale fixe, bouton Menu masqué |
| ≥ 1024 px | navigation BEAUTY complète dans l'en-tête | filtres en colonne, fiche produit et commande sur deux colonnes, barre d'achat intégrée |
| ≥ 1100 px | volet latéral de l'édition produit | |
| ≥ 1600 px | lignes trop longues et vide latéral | largeur 1 440 px (BEAUTY) / 1 600 px (WORKSHOP), 5 colonnes |
| ≥ 2400 px | écrans 2560 à 3840 px | 1 680 / 1 840 px, 6 colonnes |

## Conditions autres que la largeur

| Condition | Effet |
|---|---|
| `max-height: 500px` et paysage | rien de collant en haut ; seule l'action d'achat reste fixe ; fiche produit en deux colonnes dès 640 px de large |
| `pointer: coarse` | cibles de 44 px dans les tableaux, filtres, cases et champs denses |
| `prefers-reduced-motion` | animations neutralisées (existant) |
| `prefers-contrast: more` | bordures et texte secondaire renforcés |
| `forced-colors: active` | contours système sur boutons et options, focus en `Highlight` |
| `print` | en-tête, pied, barres et menus retirés |

## Application mobile (`mobile/src/layout.ts`)

Calcul à partir de `useWindowDimensions()` (largeur, hauteur, échelle du texte) :

| Seuil | Effet |
|---|---|
| largeur intérieure ≥ 500 / ≥ 840 pt | 3 / 4 colonnes |
| échelle du texte ≥ 1,6 / ≥ 2 | une colonne de moins / une seule colonne |
| hauteur < 500 pt et paysage | en-tête et onglets compacts |
| coquille ≥ 700 pt | fiche produit en deux colonnes |
| coquille ≤ 1 100 pt | largeur maximale sur tablette et bureau |
