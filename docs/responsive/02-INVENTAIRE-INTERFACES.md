# Inventaire des interfaces

Chaque ligne a été mesurée sur les 21 viewports (sauf mention).

## BEAUTY (hôte boutique)

| Interface | Route | Particularités responsive |
|---|---|---|
| Accueil (ouverture campagne ou collection, sélection) | `/` | ouverture plein cadre, grille intrinsèque |
| Boutique, filtres, tri, état vide | `/boutique/`, `?cat=`, `?q=` | filtres en colonne latérale ≥ 1024 px |
| Collection | `/collection/<slug>/` | |
| Fiche produit, variantes, disponibilité, livraison | `/produit/<slug>/` | barre d'achat fixe < 1024 px, 2 colonnes en paysage |
| Panier (plein et vide) | `/panier/` | barre d'achat avec total |
| Livraison et paiement | `/commande/` | cartes de ville et d'opérateur, CGV |
| Paiement simulé (recette) | `/paiement-simule/<ref>/` | page du prestataire simulé |
| Retour de paiement | `/commande/retour/` | |
| Retrouver une commande | `/suivi/` | |
| Suivi (payée, en attente, refusée) | `/suivi/<jeton>/` | chronologie, lien privé |
| Demande SAV | `/suivi/<jeton>/sav/` | |
| Aide, livraison, retours, CGV | `/aide/` | accordéons |
| Erreur 404 | toute route inconnue | |
| Menu mobile | en-tête < 1024 px | nouveau |
| Page de téléchargement de l'APK | `/application/` (Caddy) | fichier statique |
| Pages maintenance et indisponibilité | Caddy | fichiers statiques |

## WORKSHOP (hôte portail)

| Interface | Route |
|---|---|
| Connexion, vérification, enrôlement MFA, gestion MFA | `/comptes/…` |
| Tableau de bord | `/` |
| Catalogue (liste, incomplets, nouveau, fiche, brouillon, aperçu) | `/catalogue/…` |
| Collections (liste, édition) | `/collections/…` |
| Médias (médiathèque, détail) | `/medias/…` |
| Campagnes (liste, nouvelle, détail, aperçu) | `/campagnes/…` |
| Stock (liste, variante) | `/stock/…` |
| Commandes (liste, détail payée et en attente) | `/commandes/…` |
| Rapprochement | `/rapprochement/` |
| SAV (liste, détail) | `/sav/…` |
| Réglages | `/reglages/` |
| Administration Django (index, comptes, journal d'audit) | `/admin/…` |
| Erreur 404 | toute route inconnue |
| Menu mobile | barre supérieure < 900 px (nouveau) |

## Application mobile « Névarys Beauty »

| Écran | Notes |
|---|---|
| Accueil | ouverture bornée par la hauteur de la fenêtre |
| Boutique (recherche, catégories, grille) | 1 à 4 colonnes selon la largeur et le texte système |
| Fiche produit | deux colonnes à partir de 700 pt |
| Panier | colonne lisible de 680 pt maximum |
| Livraison et paiement | clavier géré, paiement dans le navigateur externe |
| Suivi | |
| Barre d'onglets | compacte en paysage, masquée pendant la saisie sur Android |

La page Notch Pay est externe : seules les transitions vers elle et le retour ont été testés (avec le prestataire simulé).
