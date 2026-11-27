# Performance avant / après

## Protocole

- **Avant** : commit `7798ab4` (HEAD avant V5) lancé depuis un arbre de travail séparé (`git worktree`), **après** : copie de travail V5. Même machine, même base PostgreSQL, mêmes médias, mêmes données d'audit.
- Les deux versions servent les fichiers statiques comme en production : WhiteNoise `CompressedManifestStaticFilesStorage` (gzip, noms empreintés).
- Chromium (Playwright), cache désactivé, réseau limité « 3G rapide » (150 ms de latence, 1,6 Mb/s descendant), médiane de 3 chargements par page et par format. FCP et LCP en millisecondes (`PerformanceObserver`), CLS cumulé, poids transféré en Ko.
- Pages mesurées : accueil, boutique, fiche produit, panier ; formats 390 × 844 et 1440 × 900.

## Résultats (version finale)

| Page | Format | FCP (ms) | LCP (ms) | CLS | Poids (Ko) | Requêtes | Polices (Ko) | CSS gzip (Ko) |
|---|---|---|---|---|---|---|---|---|
| `/` | 390 | 708 → 732 | 1956 → 2024 | 0 → 0.001 | 318 → 359 | 16 → 16 | 68 → 101 | 12 → 18 |
| `/boutique/` | 390 | 652 → 792 | 1340 → 1524 | 0 → 0 | 325 → 308 | 19 → 16 | 68 → 63 | 12 → 18 |
| `/produit/lattafa-hayaati/` | 390 | 712 → 736 | 740 → 748 | 0 → 0 | 176 → 221 | 13 → 14 | 68 → 63 | 12 → 18 |
| `/panier/` | 390 | 676 → 636 | 676 → 636 | 0 → 0 | 105 → 102 | 9 → 8 | 68 → 63 | 12 → 18 |
| `/` | 1440 | 716 → 744 | 3264 → 2176 | 0 → 0 | 573 → 592 | 16 → 17 | 68 → 101 | 12 → 18 |
| `/boutique/` | 1440 | 656 → 812 | 1668 → 1836 | 0 → 0 | 895 → 755 | 24 → 20 | 68 → 63 | 12 → 18 |
| `/produit/lattafa-hayaati/` | 1440 | 720 → 752 | 896 → 792 | 0 → 0 | 186 → 341 | 13 → 16 | 68 → 63 | 12 → 18 |
| `/panier/` | 1440 | 676 → 636 | 676 → 636 | 0 → 0 | 105 → 102 | 9 → 8 | 68 → 63 | 12 → 18 |

Lecture :

- **LCP** : nette amélioration à 1440 px sur l'accueil (le visuel n'est plus un fond plein écran mais une image dimensionnée à 560 px) et sur la fiche. Légère hausse sur la boutique (+0,17 à +0,18 s) et sur l'accueil mobile (+0,07 s).
- **FCP** : stable (± 40 ms), sauf la boutique (+0,14 à +0,16 s).
- **Poids** : boutique −16 % à 1440 px (cartes plus compactes, moins d'images chargées d'avance) ; fiche +45 Ko à 390 px et +155 Ko à 1440 px à cause des 4 cartes « Complétez votre rituel » (images en chargement différé) ; accueil +3 % à +13 % (tuiles univers).
- **Polices** : 63 Ko (Manrope + Playfair) contre 68 Ko (Inter + Instrument Serif) ; +38 Ko sur l'accueil seulement (Playfair italique pour « en signature. »).
- **CSS** : 12 → 18 Ko gzip.
- **CLS** : ≤ 0,001.

## Correctifs appliqués pendant la mesure

| Constat (première mesure) | Cause | Correctif | Effet |
|---|---|---|---|
| LCP accueil : 1,6 s → 2,6 s à 390 px (mesure sans compression) | Fondu d'entrée (opacité 0) sur le visuel et le titre de l'ouverture : l'élément LCP n'était peint qu'à la fin de l'animation | Glissement sans transparence pour le titre et le texte ; plus d'animation sur le visuel ; seule la vignette produit apparaît en fondu | LCP accueil mobile 2,03 s ; 1440 px 2,18 s |
| FCP +150 à +280 ms sur toutes les pages (mesure avec compression) | Préchargement de Playfair Display : Chrome retarde brièvement le premier rendu pour les polices préchargées | Seule Manrope (texte courant) est préchargée ; Playfair se charge avec la feuille de style (`font-display: swap`) | FCP revenu au niveau d'avant ; CLS inchangé |
| Feuille de style demandée après les polices | Ordre des balises dans `templates/includes/tete.html` | Feuille de style en premier | Neutre mesuré, conservé |

## Statut

**PARTIEL** : en « 3G rapide », toutes les pages mesurées restent sous le seuil « bon » de Google pour le LCP (≤ 2,5 s ; maximum mesuré 2,18 s) et sans décalage de mise en page. Régressions résiduelles : boutique (+0,14 à +0,16 s FCP, +0,17 à +0,18 s LCP) et accueil mobile (+0,07 s LCP). Pistes non appliquées : sous-ensemble de Playfair italique limité aux glyphes de l'ouverture, `fetchpriority="low"` sur les tuiles univers, réduction des cartes « Complétez votre rituel » à 3 sur mobile. Mesure de laboratoire uniquement : pas de mesure terrain (RUM) sur la recette.
