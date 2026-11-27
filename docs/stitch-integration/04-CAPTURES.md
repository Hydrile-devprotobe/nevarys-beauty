# Captures et comparaison avec Stitch

## Méthode

- Rendu réel de l'application Django (base locale jetable, données d'audit fictives, prestataire de paiement **simulé**), Chromium (Playwright), `prefers-reduced-motion: reduce` pour figer les animations, pleine page.
- Dimensions de référence : **1440 × 900** (exports desktop Stitch) et **390 × 844** (export `010_home_mobile`). L'audit automatisé couvre en plus 19 autres formats (voir [08](08-NON-REGRESSION.md)).
- Comparaison : chaque capture a été mise côte à côte avec le `screen.png` de l'export correspondant (même largeur), localement.
- **Les `screen.png` de Stitch ne sont pas versionnés** : ils contiennent des photographies générées hébergées par Google (`lh3.googleusercontent.com`) dont les droits d'usage ne sont pas établis. Ils restent dans l'archive fournie. Les captures ci-dessous ne montrent que les visuels du catalogue NÉVARYS déjà présents dans le dépôt.
- Images JPEG redimensionnées à 1000 px de large au plus et coupées à 2 800 px de haut (poids total 2,1 Mo).

## Captures

| Capture | Export Stitch comparé | Constat |
|---|---|---|
| [beauty-accueil-1440](captures/beauty-accueil-1440.jpg) | 010_home_desktop | Même structure jusqu'à la sélection (annonce, en-tête vitré, ouverture deux colonnes avec carte produit flottante, cartes à image 3:4, prix or, CTA or). Sections Stitch suivantes (vente flash, Box, diagnostic, avis) absentes par décision |
| [beauty-accueil-390](captures/beauty-accueil-390.jpg) | 010_home_mobile | Visuel en tête, titre Playfair avec seconde ligne en italique or, CTA pleine largeur, grille 2 colonnes. Pas de barre d'onglets basse (web) |
| [beauty-boutique-1440](captures/beauty-boutique-1440.jpg), [390](captures/beauty-boutique-390.jpg) | 011_catalogue_desktop | Cartes identiques à Stitch ; colonne de filtres plus courte (filtres absents) |
| [beauty-fiche-1440](captures/beauty-fiche-1440.jpg), [390](captures/beauty-fiche-390.jpg) | 015_product_detail | Galerie, prix or, variantes en cartes, CTA avec prix, encart livraison, « Complétez votre rituel » |
| [beauty-panier-390](captures/beauty-panier-390.jpg) | 018_cart | Lignes en cartes, récapitulatif vitré |
| [beauty-livraison-paiement-1440](captures/beauty-livraison-paiement-1440.jpg), [390](captures/beauty-livraison-paiement-390.jpg) | 022_payment_momo | Blocs numérotés, cartes MTN/Orange avec marque, mention de sécurité ; pas de carte bancaire ni de paiement à la livraison |
| [beauty-suivi-attente-1440](captures/beauty-suivi-attente-1440.jpg), [390](captures/beauty-suivi-attente-390.jpg) | 024_orders | Carte de statut vitrée et chronologie (suivi invité) |
| [workshop-connexion-1440](captures/workshop-connexion-1440.jpg) | 059_settings_mfa (registre visuel) | Boîte vitrée sur dégradé impérial |
| [workshop-mfa-1440](captures/workshop-mfa-1440.jpg), [390](captures/workshop-mfa-390.jpg) | 059_settings_mfa | Second facteur, CTA or |
| [workshop-tableau-1440](captures/workshop-tableau-1440.jpg), [390](captures/workshop-tableau-390.jpg) | 043_dashboard | Barre latérale, KPI Playfair or, modules ; pas de graphiques |
| [workshop-catalogue-1440](captures/workshop-catalogue-1440.jpg) | 044_catalogue | En-tête de tableau prune, lignes alternées |
| [workshop-produit-1440](captures/workshop-produit-1440.jpg) | 045 / 046 | Panneaux et formulaires sombres |
| [workshop-commande-1440](captures/workshop-commande-1440.jpg) | 048_order_detail | Panneaux, chronologie, remboursement manuel |
| [workshop-medias-1440](captures/workshop-medias-1440.jpg) | 051_media_library | Cartes média vitrées, dépôt pointillé or |
| [workshop-campagne-1440](captures/workshop-campagne-1440.jpg) | 052_campaigns_vip | Frise or/prune, aperçu |
| [mobile-planche-390](captures/mobile-planche-390.jpg) | 010_home_mobile (registre) | Application (rendu react-native-web, mode démonstration) : accueil, boutique, fiche, livraison et paiement |

## Limites déclarées

- Comparaison **visuelle humaine**, pas de différence pixel à pixel : les contenus (produits, textes, photos) diffèrent par nature des maquettes, qui utilisent des données fictives.
- Les exports WORKSHOP 047, 049, 050, 054–056 et 058 ont été comparés à partir des écrans audités, sans capture versionnée dédiée.
- Application mobile comparée sur le rendu web (react-native-web) ; le rendu Android natif n'a pas été capturé (APK non reconstruit).
