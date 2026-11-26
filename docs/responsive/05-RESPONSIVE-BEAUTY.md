# BEAUTY — adaptations

| Zone | Avant | Après | Captures |
|---|---|---|---|
| En-tête < 1024 px | icône « menu » menant à /boutique ; collection inaccessible ; icônes réduites à 43 px | bouton Menu (`aria-expanded`, Échap) ouvrant boutique, collection, catégories, suivi et aide ; icônes fixées à 44 px ; logo fluide | `captures/beauty/menu-mobile_360x740_apres.jpg` |
| Barre d'achat (fiche, panier, commande) | total coupé dans le panier sous 390 px | total jamais coupé, bouton sur deux lignes si besoin | `beauty-panier_360x640_avant/apres.jpg` |
| Boutique : filtres | ~280 px avant le premier produit à 360 px | tri et « Appliquer » sur une ligne ; puces de catégories qui passent à la ligne (plus de défilement caché) | `beauty-boutique_360x640_avant/apres.jpg` |
| Grille produits | 2 colonnes fixes jusqu'à 720 px, 4 au-delà | grille intrinsèque : 2 colonnes à 320 px, 3 dès 600 px, 5 à 1 600 px, 6 à 2 400 px ; 1 colonne si texte agrandi | `beauty-boutique_2560x1440_apres.jpg` |
| Fiche produit en paysage | photo sur toute la hauteur, prix et variantes hors écran | deux colonnes dès 640 px quand la hauteur ≤ 500 px | `beauty-produit_844x390_apres.jpg` |
| Paysage en général | en-tête collant + barre d'achat fixe | en-tête non collant ; seule l'action d'achat reste fixe | |
| Encoche et bords arrondis | non gérés | marges `safe-area-inset` sur en-tête, contenu, pied et barre d'achat | |
| Très grands écrans | 1 240 px centrés | 1 440 / 1 680 px, ouverture plus haute | `beauty-accueil_2560x1440_apres.jpg` |
| Page de paiement simulé | résumé dépliable de 24 px | 44 px | |

## Ce qui n'a pas changé

Prix, variantes, réservations de stock, validations serveur, calcul du total, paiement Mobile Money, jetons de suivi, CSRF : aucun changement de code métier. Le parcours complet a été rejoué à 360 px (variante, panier, livraison, paiement simulé, retour, suivi « Paiement confirmé ») et sans JavaScript (menu visible, ajout au panier).

## Page de téléchargement de l'APK et pages Caddy

Déjà fluides (largeur maximale en `rem`, pas de débordement de 320 à 3 840 px). L'erreur « fichier introuvable » relevée par l'audit vient de l'ouverture en `file://` (le monogramme est servi par Django sur le site) : sans objet en recette.
