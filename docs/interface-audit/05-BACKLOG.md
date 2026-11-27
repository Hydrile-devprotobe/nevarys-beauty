# Backlog priorisé

Règle V6 : exécuter sans attendre les corrections UI et compléments compatibles avec les règles existantes ; demander accord pour tout changement métier, migration risquée, refonte majeure ou action externe.

## P0 — parcours critiques et intégrité

| # | Élément | Dépendances | État | Preuve |
|---|---|---|---|---|
| P0-1 | Édition d'une catégorie utilisée → 500 (C1) | — | **FAIT** | `AdministrationCategorieTests` ; exploration Direction sans 500 |
| P0-2 | Rapprochement : export CSV et totaux sur toute la période ; affichage limité avec avis (C2) | — | **FAIT** | `ListesCompletesTests.test_rapprochement_totaux_et_export_sur_toute_la_periode` |
| P0-3 | Achat, stock, paiement simulé, suivi, MFA, rôles | — | Vérifié, aucun défaut | parcours 43/43, 221 tests |

## P1 — interfaces du périmètre existant

| # | Élément | Dépendances | État | Preuve |
|---|---|---|---|---|
| P1-1 | Liens des aperçus vers BEAUTY (aperçu campagne, ouverture sur la fiche campagne, aperçu produit) (C3) | — | **FAIT** | `ApercuLiensTests` ; exploration finale : 0 lien mort |
| P1-2 | Réglages (Direction) : marché, zones, fiscalité, textes légaux, mode du prestataire et MFA en lecture ; modification via l'administration (C4) | administration Django | **FAIT** | `ReglagesTests` ; captures après |
| P1-3 | Création de collection (brouillon, slug unique, audit) (C5) | migration de choix d'audit (sans changement de table) | **FAIT** | `NouvelleCollectionTests` |
| P1-4 | Visuel d'ouverture de collection, choisi parmi les visuels documentés ; publié avec la collection (C5) | médiathèque | **FAIT** | `test_visuel_choisi_parmi_les_visuels_documentes` |
| P1-5 | Pagination des commandes et du SAV, filtres conservés (C6) | — | **FAIT** | `test_commandes_paginees_avec_filtres_conserves` |
| P1-6 | Prévention de la double soumission (C7) | — | **FAIT** | double-clic dans Chromium : 1 requête POST |

## P2 — harmonisation

| # | Élément | État |
|---|---|---|
| P2-1 | Aide de campagne « Instrument Serif » → « Playfair Display » (C8) | **FAIT** |
| P2-2 | Fiche collection en deux colonnes égales (C9) | **FAIT** |
| P2-3 | Libellés d'états vides (collections) | **FAIT** |
| P2-4 | Audit responsive des nouvelles pages (21 formats) | **FAIT** (0 débordement) |
| P2-5 | Tableaux de l'administration Django à défilement horizontal sur téléphone | Reporté (outil Django, usage Direction sur ordinateur) |

## P3 — extensions métier (arbitrage requis, non commencées)

Voir [07-ECARTS-ET-ARBITRAGES.md](07-ECARTS-ET-ARBITRAGES.md) : comptes clients, fidélité / VIP, Box et abonnements, promotions, avis, conciergerie, moyens de paiement supplémentaires, statistiques, écran des passerelles, logistique avancée, filtres catalogue avancés, onboarding et notifications mobiles, détection hors ligne native de l'application.
