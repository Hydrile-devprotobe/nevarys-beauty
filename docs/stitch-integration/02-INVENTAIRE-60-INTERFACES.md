# Inventaire des 60 interfaces du brief Stitch

État dans le code : **existant**, **partiel** (une partie du besoin est couverte autrement), **absent**. Export : numéro de ligne de la [matrice](01-MATRICE-EXPORTS.md) quand Stitch a produit l'écran (29 exports pour 60 interfaces). Arbitrage : renvoi vers [05](05-ECARTS-ET-ARBITRAGES.md).

## BEAUTY web et application (01–42)

| N° | Interface | État | Écran NÉVARYS | Export | Charte appliquée | Arbitrage |
|---|---|---|---|---|---|---|
| 01 | Splash Screen | existant (mobile) | écran de lancement Android (`expo-splash-screen`, fond #120A18) | — | oui (couleur) | — |
| 02 | Onboarding : découverte | absent | — | — | — | A16 |
| 03 | Onboarding : univers des parfums | absent | — | — | — | A16 |
| 04 | Onboarding : personnalisation | absent | — | — | — | A16 |
| 05 | Connexion | absent (client) | — | 1 | — | A1 |
| 06 | Inscription | absent | — | — | — | A1 |
| 07 | Vérification du compte | absent | — | — | — | A1 |
| 08 | Mot de passe oublié | absent (client) | — | — | — | A1 |
| 09 | Réinitialisation du mot de passe | absent (client) | — | — | — | A1 |
| 10 | Accueil premium | existant | `/`, onglet Accueil mobile | 2, 3 | oui | A5, A6, A7, A9 pour les blocs absents |
| 11 | Catalogue général | existant | `/boutique/`, onglet Boutique | 4 | oui | — |
| 12 | Catégories et collections | existant | `/boutique/?cat=`, `/collection/<slug>/`, tuiles univers | 2, 4 | oui | — |
| 13 | Recherche de produits | existant | `/boutique/?q=` (+ champ dans l'en-tête et le menu mobile) | 4 | oui | — |
| 14 | Filtres et tri | partiel | disponibilité, tri prix | 4 | oui | A10 |
| 15 | Fiche produit détaillée | existant | `/produit/<slug>/` | 5 | oui | A6, A11 |
| 16 | Sélection des variantes et contenances | existant | options en cartes | 5 | oui | — |
| 17 | Confirmation d'ajout au panier | existant | message + redirection panier | 5 | oui | — |
| 18 | Panier | existant | `/panier/` | 6 | oui | A4, A12 |
| 19 | Informations client | existant | `/commande/` (bloc 1) | 7 | oui | — |
| 20 | Adresse et zone de livraison | existant | `/commande/` (ville, quartier, repère) | 7 | oui | — |
| 21 | Récapitulatif de commande | existant | récapitulatif collant | 7 | oui | — |
| 22 | Sélection du paiement Mobile Money | existant | cartes MTN / Orange | 7 | oui | A8 (autres moyens) |
| 23 | États de paiement | existant | `/commande/retour/`, `/suivi/<jeton>/` (attente, confirmé, refusé, expiré, vérification) | 7 | oui | — |
| 24 | Historique des commandes | partiel | suivi invité par lien privé | 8 | oui | A1 |
| 25 | Détail d'une commande | existant | `/suivi/<jeton>/` | 8 | oui | — |
| 26 | Suivi de livraison | existant | chronologie du suivi | 8 | oui | — |
| 27 | Demande de retour ou SAV | existant | `/suivi/<jeton>/sav/` | — | oui | — |
| 28 | Profil utilisateur | absent | — | 9 | — | A1 |
| 29 | Informations personnelles | absent | — | 9 | — | A1 |
| 30 | Gestion des adresses | absent | — | 9 | — | A1 |
| 31 | Programme de fidélité | absent | — | 10 | — | A2 |
| 32 | Favoris | absent | — | — | — | A1 |
| 33 | Promotions et offres | absent | — | — | — | A4 |
| 34 | Détail d'une offre | absent | — | — | — | A4 |
| 35 | Notifications | absent (hors e-mail de reçu) | — | — | — | A17 |
| 36 | Conseils et contenus éditoriaux | partiel | collections éditoriales, campagne d'accueil | — | oui | A18 |
| 37 | Assistance et FAQ | partiel | `/aide/` (livraison, retours, conditions) | — | oui | — |
| 38 | Contact et support | partiel | SAV par commande | — | oui | A7 |
| 39 | Paramètres et confidentialité | partiel | politique de confidentialité (lien) | 9 | oui | A1 |
| 40 | Catalogue des Box et coffrets | absent | — | 11 | — | A3 |
| 41 | Détail et configuration d'une Box | absent | — | 12 | — | A3 |
| 42 | Gestion des abonnements | absent | — | 12 | — | A3 |

## WORKSHOP (43–60)

| N° | Interface | État | Écran NÉVARYS | Export | Charte appliquée | Arbitrage |
|---|---|---|---|---|---|---|
| 43 | Tableau de bord général | existant | `/` | 13 | oui | A13 |
| 44 | Gestion du catalogue | existant | `/catalogue/` | 14 | oui | — |
| 45 | Création et modification de produit | existant | `/catalogue/nouveau/`, `/catalogue/<pk>/` | 15 | oui | — |
| 46 | Variantes, prix et publication | existant | `/catalogue/<pk>/`, `/publier/`, `/apercu/` | 16 | oui | — |
| 47 | Gestion des commandes | existant | `/commandes/` | 17 | oui | A14 |
| 48 | Détail et traitement d'une commande | existant | `/commandes/<ref>/` | 18 | oui | — |
| 49 | Gestion des stocks et mouvements | existant | `/stock/`, `/stock/<sku>/` | 19 | oui | — |
| 50 | Gestion des collections | existant | `/collections/` | 20 | oui | — |
| 51 | Bibliothèque de médias | existant | `/medias/` | 21 | oui | — |
| 52 | Campagnes et promotions | partiel | `/campagnes/` (campagnes d'accueil) | 22 | oui | A4 |
| 53 | Clients et fidélité | absent | — | 23 | — | A1, A2 |
| 54 | Gestion des paiements | partiel | statuts de paiement dans les commandes, configuration serveur | 24 | oui | A15 |
| 55 | Rapprochement financier | existant | `/rapprochement/` | 25 | oui | — |
| 56 | Gestion du SAV | existant | `/sav/` | 26 | oui | — |
| 57 | Statistiques et analyses | absent | — | 27 | — | A13 |
| 58 | Utilisateurs, rôles et permissions | existant | administration Django | 28 | oui (en-tête) | — |
| 59 | Paramètres, authentification, MFA | existant | `/comptes/…`, réglages | 29 | oui | — |
| 60 | Rapports et journal d'audit | partiel | journal (administration), export de rapprochement | 28 | oui (en-tête) | A13 |

## Routes du dépôt hors brief

| Route | Rôle | Charte appliquée |
|---|---|---|
| `/paiement-simule/<ref>/` | Page du prestataire **simulé** (recette) | Non, volontairement neutre pour ne jamais être confondue avec BEAUTY |
| `/application/` (Caddy) | Téléchargement de l'APK | Oui |
| Pages Caddy `maintenance.html`, `indisponible.html` | Maintenance et panne | Oui |
| Pages 404 / 500 BEAUTY et WORKSHOP | Erreurs | Oui (logos clairs) |
| `/admin/` | Administration Django | En-tête et fil d'Ariane |
| `/api/catalog`, `/api/checkouts` | Contrat mobile | Non applicable (JSON) |

**Bilan** : 30 existantes (charte appliquée), 9 partielles, 21 absentes (arbitrage).
