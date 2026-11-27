# Matrice des 29 exports Stitch

Colonnes : export (dossier de l'archive) · interfaces du brief couvertes · écran NÉVARYS (route) · existant dans le code · ce qui a été intégré · écart visuel ou fonctionnel restant · décision · preuve · statut.

Le statut porte sur l'intégration de l'export : **PARTIEL** signifie que la charte est appliquée à l'écran existant mais que des blocs de l'export reposent sur des fonctions absentes, non simulées (voir [05](05-ECARTS-ET-ARBITRAGES.md)). **NON APPLICABLE** : aucun écran correspondant n'existe ; sa création dépend d'un arbitrage.

## BEAUTY (12 exports)

| # | Export | Brief | Écran NÉVARYS | Existant | Intégré | Écart restant | Décision | Preuve | Statut |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `nevarys_beauty_web_005_login` | 05–09 | — | Absent (achat sans compte, suivi par lien privé) | — | Écran entier | Arbitrage A1 « comptes clients » | — | NON APPLICABLE |
| 2 | `nevarys_beauty_web_010_home_desktop` | 10, 12 | `/` | Oui | Bandeau d'annonce (livraison par zone, FCFA, MTN/Orange), en-tête vitré + recherche `/boutique/?q=` + devise, ouverture deux colonnes avec vignette du 1er produit de la sélection (prix et stock réels), sélection en cartes Stitch, « Nos univers » (une tuile par catégorie vendue, 1er visuel réel), bandeau paiement, réassurance 4 colonnes, pied 4 colonnes | Vente flash + compte à rebours, Box, diagnostic, avis, conciergerie WhatsApp, newsletter, favoris, compte | Blocs absents non créés (A1–A9) ; promesse « 100 % authentiques » non reprise (le catalogue contient des inspirations) | `captures/beauty-accueil-1440.jpg`, `storefront/tests/test_imperial_nocturne.py` (univers, vignette), audit 21 formats | PARTIEL |
| 3 | `nevarys_beauty_web_010_home_mobile` | 10 | `/` (390 px) | Oui | Visuel en tête, texte qui le chevauche, surtitre en pastille, grille 2 colonnes, tuiles univers, réassurance empilée | Barre d'onglets basse non reprise sur le web (présente dans l'app Android), univers en icônes rondes remplacés par tuiles photo réelles | Barre basse web : non (conflit avec la barre d'achat fixe de la fiche) | `captures/beauty-accueil-390.jpg`, parcours 43/43 | PARTIEL |
| 4 | `nevarys_beauty_web_011_catalogue_desktop` | 11, 13, 14 | `/boutique/` | Oui | Recherche arrondie, puces catégories or, disponibilité, tri, cartes avec ajout rapide (variante unique en stock) ou « Choisir un format » | Bandeau éditorial de catégorie, filtres prix / marque / famille olfactive / contenance, pagination, bascule grille/liste | Données non modélisées (marque, famille olfactive) → A10 | `captures/beauty-boutique-1440.jpg`, tests « ajout rapide », « plusieurs formats », « rupture » | PARTIEL |
| 5 | `nevarys_beauty_web_015_product_detail` | 15, 16, 17 | `/produit/<slug>/` | Oui | Galerie bordée or, prix or, variantes en cartes, état de stock, bouton « Ajouter au panier · prix », encart livraison et paiement, accordéons, « Complétez votre rituel » (même catégorie, données réelles) | Notes et avis, pyramide olfactive structurée, gravure, favori, achat 1-clic | A6 (avis), A11 (pyramide) ; 1-clic refusé (le paiement passe toujours par le récapitulatif) | `captures/beauty-fiche-1440.jpg`, test « Complétez votre rituel » | PARTIEL |
| 6 | `nevarys_beauty_web_018_cart` | 18 | `/panier/` | Oui | Lignes en cartes vitrées, quantité en pilule, récapitulatif dégradé impérial, étapes | Code promo, échantillons offerts, emballage cadeau | A4 (codes promo) ; échantillons/cadeau : A12 | `captures/beauty-panier-390.jpg` | PARTIEL |
| 7 | `nevarys_beauty_web_022_payment_momo` | 19–23 | `/commande/`, page prestataire, `/commande/retour/`, `/suivi/<jeton>/` | Oui | Blocs numérotés or, cartes opérateur avec marque MTN (jaune) / Orange, mention « NÉVARYS ne demande jamais votre code secret », récapitulatif collant | Carte bancaire et paiement à la livraison ; saisie du numéro MoMo sur NÉVARYS (Stitch) | Carte / livraison : A8, non proposés. Numéro et validation restent sur la page hébergée du prestataire (Notch Pay) : aucun PIN, aucun code collecté | `captures/beauty-livraison-paiement-1440.jpg`, test « aucune saisie de code secret », parcours « Achat 360 px » | PARTIEL |
| 8 | `nevarys_beauty_web_024_orders` | 24–26 | `/suivi/`, `/suivi/<jeton>/` | Partiel (suivi invité) | Carte de statut vitrée, chronologie, lien privé, récapitulatif | Historique des commandes d'un compte | A1 | `captures/beauty-suivi-attente-390.jpg` | PARTIEL |
| 9 | `nevarys_beauty_web_028_profile` | 28–30, 39 | — | Absent | — | Écran entier | A1 | — | NON APPLICABLE |
| 10 | `nevarys_beauty_web_031_loyalty_club` | 31 | — | Absent | — | Écran entier | A2 | — | NON APPLICABLE |
| 11 | `nevarys_beauty_web_040_box_catalogue` | 40 | — | Absent | — | Écran entier | A3 | — | NON APPLICABLE |
| 12 | `nevarys_beauty_web_041_box_configurator` | 41, 42 | — | Absent | — | Écran entier | A3 | — | NON APPLICABLE |

## WORKSHOP (17 exports)

| # | Export | Brief | Écran NÉVARYS | Existant | Intégré | Écart restant | Décision | Preuve | Statut |
|---|---|---|---|---|---|---|---|---|---|
| 13 | `nevarys_workshop_043_dashboard_desktop` | 43 | `/` | Oui | KPI vitrés (libellé en capitales, valeur Playfair or), modules, accès, barre latérale nocturne, en-tête vitré | Graphiques CA, répartition par univers, pipeline temps réel, hubs ; chiffres Stitch fictifs | A13 (statistiques) | `captures/workshop-tableau-1440.jpg`, `-390.jpg` | PARTIEL |
| 14 | `nevarys_workshop_044_catalogue_desktop` | 44 | `/catalogue/` | Oui | Tableau à en-tête prune, lignes alternées, liens or, vignettes, filtres | KPI marge, fiche « maître parfumeur » | Données absentes | `captures/workshop-catalogue-1440.jpg` | PARTIEL |
| 15 | `nevarys_workshop_045_product_edit_desktop` | 45 | `/catalogue/nouveau/`, `/catalogue/<pk>/` | Oui | Panneaux, champs sombres, liste de contrôle de publication | Champs Stitch non modélisés (formule, protocole thermique) | Aucun champ inventé | `captures/workshop-produit-1440.jpg` | PARTIEL |
| 16 | `nevarys_workshop_046_variants_pricing_publish_desktop` | 46 | `/catalogue/<pk>/` (variantes, prix, publication, aperçu) | Oui | Tableau de saisie, aperçu BEAUTY dans le cadre 390 px (sans formulaire d'achat) | — | — | test « aperçu sans formulaire d'achat » | PARTIEL (comparaison visuelle sommaire) |
| 17 | `nevarys_workshop_047_orders_desktop` | 47 | `/commandes/` | Oui | Onglets or, tableau, statuts | Carte des flottes, manifeste PDF | A14 (logistique) | audit `ws-commandes` | PARTIEL |
| 18 | `nevarys_workshop_048_order_detail_desktop` | 48 | `/commandes/<ref>/` | Oui | Panneaux, chronologie, remboursement manuel, statuts | Stepper horizontal illustré, coursier en direct | Chronologie existante conservée | `captures/workshop-commande-1440.jpg` | PARTIEL |
| 19 | `nevarys_workshop_049_stocks_desktop` | 49 | `/stock/`, `/stock/<sku>/` | Oui | Tableaux, mouvements | Multi-ateliers | — | audit `ws-stock` | PARTIEL |
| 20 | `nevarys_workshop_050_collections_desktop` | 50 | `/collections/` | Oui | Panneaux et tableaux | — | — | audit `ws-collections` | PARTIEL (comparaison visuelle sommaire) |
| 21 | `nevarys_workshop_051_media_library_desktop` | 51 | `/medias/` | Oui | Cartes média vitrées, dépôt pointillé or | — | Droits et alternatives restent obligatoires | `captures/workshop-medias-1440.jpg` | PARTIEL |
| 22 | `nevarys_workshop_052_campaigns_vip_desktop` | 52 | `/campagnes/` | Oui (campagnes d'accueil) | Frise or/prune, aperçu | Promotions, VIP | A2, A4 | `captures/workshop-campagne-1440.jpg` | PARTIEL |
| 23 | `nevarys_workshop_053_customers_vip_desktop` | 53 | — | Absent | — | Écran entier | A1, A2 | — | NON APPLICABLE |
| 24 | `nevarys_workshop_054_payment_gateways_desktop` | 54 | `/rapprochement/` + configuration serveur | Partiel | — | Écran des passerelles, latences, journal de callbacks | A15 ; les clés restent hors dépôt | audit `ws-rapprochement` | PARTIEL |
| 25 | `nevarys_workshop_055_reconciliation_desktop` | 55 | `/rapprochement/` | Oui | Tableaux, statuts | Graphiques de flux | A13 | audit `ws-rapprochement` | PARTIEL |
| 26 | `nevarys_workshop_056_sav_support_desktop` | 56 | `/sav/`, `/sav/<numero>/` | Oui | Panneaux, statuts, journal | — | — | audit `ws-sav-detail` | PARTIEL (comparaison visuelle sommaire) |
| 27 | `nevarys_workshop_057_analytics_desktop` | 57 | — | Absent | — | Écran entier | A13 | — | NON APPLICABLE |
| 28 | `nevarys_workshop_058_users_desktop` | 58, 60 | `/admin/` (« Équipe et journal ») | Oui (administration Django) | En-tête, fil d'Ariane et légendes aux couleurs | Écran dédié hors administration | — | audit `ws-admin*` | PARTIEL |
| 29 | `nevarys_workshop_059_settings_mfa_desktop` | 59 | `/comptes/connexion/`, `/comptes/verification/`, enrôlement, codes de secours, `/reglages/` | Oui | Boîtes vitrées sur fond impérial, code en or, QR sur fond blanc bordé or | Géorepérage, HSM, sessions par appareil | Non (hors périmètre sécurité actuel) | `captures/workshop-connexion-1440.jpg`, `workshop-mfa-390.jpg` | PARTIEL |

**Bilan** : 0 VALIDÉ intégral, 21 PARTIEL (charte appliquée, blocs absents non simulés), 8 NON APPLICABLE (écrans dépendant de fonctions absentes), 0 NON VALIDÉ.
