# Écarts et arbitrages

## Décisions prises sans arbitrage (compatibles avec les règles existantes)

| Décision | Raison |
|---|---|
| Réglages en **lecture** dans WORKSHOP, modification par l'administration Django | Les référentiels (marché, zones, fiscalité, politiques) sont déjà confiés à la Direction dans l'administration (`accounts/roles.py`), avec son historique ; aucun nouveau chemin d'écriture sur des données qui changent les prix affichés |
| Mode du prestataire déduit du préfixe de la clé publique, jamais la clé | Aucun secret affiché |
| Création de collection en **brouillon** uniquement | Même règle que les produits : publication par un rôle autorisé |
| Nouvelle action d'audit `collection_creee` (migration `operations/0005`) | Modification des choix d'un champ texte : aucune modification de table, réversible |
| Liens d'aperçu ouverts sur BEAUTY dans un nouvel onglet | L'aperçu ne doit ni casser (404) ni naviguer dans WORKSHOP |
| Rapprochement : affichage limité à 300 lignes, mais totaux et export complets | Données financières exactes ; page lisible |
| Catégories toujours gérées dans l'administration (Direction) | Une catégorie fixe la famille et les champs exigés à la publication : décision de structure, pas d'écran Catalogue |

## Écarts qui demandent une décision métier

Inchangés depuis V5 et détaillés dans [docs/stitch-integration/05-ECARTS-ET-ARBITRAGES.md](../stitch-integration/05-ECARTS-ET-ARBITRAGES.md) (réf. A1 à A18). Aucun n'a été simulé.

| Réf. | Sujet | Lignes de l'inventaire |
|---|---|---|
| A1 | Comptes clients (connexion, profil, adresses, historique, favoris) | B-033, W-039 |
| A2 | Fidélité, VIP, parrainage, cartes cadeaux | B-034, W-027, W-039 |
| A3 | Box, coffrets configurables, abonnements | B-035, W-039 |
| A4–A5 | Promotions, codes promo, ventes flash | B-036, W-027 |
| A6, A11, A12 | Avis, pyramide olfactive, échantillons et gravure | B-011 |
| A7 | Conciergerie WhatsApp, contact | B-026 |
| A8 | Carte bancaire, paiement à la livraison | (B-015 : seuls MTN MoMo et Orange Money) |
| A9, A16–A18 | Diagnostic, newsletter, onboarding, notifications, magazine | B-037, M-011 |
| A10 | Filtres catalogue avancés, pagination de la boutique | B-007 |
| A13 | Statistiques et graphiques | W-012, T-010 |
| A14 | Logistique avancée | W-032 |
| A15 | Écran des passerelles de paiement | W-034 |
| — | Application : détection hors ligne native (NetInfo) | M-010 |

## Écarts graphiques documentés (sans changement)

- Administration Django : thème Django avec en-tête aux couleurs NÉVARYS ; une refonte complète serait une refonte majeure non demandée.
- Page du prestataire simulé : volontairement hors charte.
- Saisie du code MFA : champ unique (écran validé) plutôt que la grille de 6 cases de 52 px décrite dans l'annexe B ; changement non effectué sans arbitrage (risque sur l'auto-remplissage des codes).
