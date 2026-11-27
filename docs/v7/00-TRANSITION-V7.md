# Transition vers la V7 — Production intégrale NÉVARYS 344

Statut : **préparation uniquement**. Aucun développement métier n'est commencé ; il attend le prompt maître V7.

## Objectif cible (référentiel maître)

344 éléments : 122 interfaces BEAUTY, 180 interfaces WORKSHOP, 12 interfaces spécifiques à l'application mobile, 30 composants et états transversaux.

L'inventaire V6 (98 lignes) est une **base technique à préserver**, non la version finale : il ne recense que le périmètre déjà autorisé et existant ou directement complétable. Il ne remplace pas le référentiel maître et n'en constitue pas un sous-ensemble certifié.

## Socle à préserver (livré, vérifié localement)

| Élément | Où | État |
|---|---|---|
| Charte Imperial Nocturne (jetons `--nx-*`, Playfair Display / Manrope locales, motion, mobile) | `static/css/nevarys.css`, `mobile/src/theme.tsx`, `docs/stitch-integration/03-JETONS.md` | V5, commit `62ff668` |
| BEAUTY, WORKSHOP, pages statiques, application | gabarits, `mobile/src` | V5 |
| État des lieux par rôle, Réglages, création de collection, pagination, rapprochement complet, aperçus | `workshop/`, `docs/interface-audit/` | V6, commit `c20d903` |
| Inventaire des interfaces | `docs/interface-audit/inventaire.csv` (98 lignes, 21 colonnes) | V6 |
| Outils de vérification | `scripts/interface-audit/explorer.py`, `scripts/responsive/` (audit 55 pages × 21 formats, parcours 43/43) | V5–V6 |
| Tests | 225 tests Django (couverture 89 %), mobile 9/9 | V6 |
| Rapports, captures, arbitrages | `docs/responsive/`, `docs/stitch-integration/`, `docs/interface-audit/` | conservés |

Règles invariantes (à reprendre telles quelles en V7) : prix, frais, taxes, stock et statut de paiement décidés côté serveur ; Notch Pay hébergé, aucun PIN ni identifiant de portefeuille collecté ; succès de paiement confirmé uniquement après vérification serveur ; MFA, CSRF, CSP `'self'`, isolation des hôtes, audit, idempotence, déduplication des webhooks ; aucune fonction simulée en production ; pas de secret dans le dépôt.

## Écart à combler (à qualifier avec le prompt V7)

| Espace | Cible | Inventaire V6 | Écart brut |
|---|---|---|---|
| BEAUTY | 122 | 37 | 85 |
| WORKSHOP | 180 | 40 | 140 |
| Mobile | 12 | 11 | 1 |
| Transversal | 30 | 10 | 20 |
| **Total** | **344** | **98** | **246** |

Ces écarts sont des différences de comptage entre deux référentiels de granularité différente, pas une liste de fonctions manquantes : la correspondance ligne à ligne est à établir avec le référentiel maître V7.

## Fonctions métier à arbitrer avant développement

Déjà listées (A1–A18) dans `docs/stitch-integration/05-ECARTS-ET-ARBITRAGES.md` et `docs/interface-audit/07-ECARTS-ET-ARBITRAGES.md` : comptes clients, fidélité et VIP, Box et abonnements, promotions, avis, conciergerie, moyens de paiement supplémentaires, statistiques, passerelles, logistique avancée, filtres catalogue, onboarding et notifications mobiles. Chacune dépend d'une règle métier, d'un modèle de données ou d'un prestataire à décider.

## Points à confirmer au démarrage de la V7

1. Le référentiel maître des 344 éléments (fichier ou liste), pour établir l'inventaire ligne à ligne.
2. Les fonctions métier autorisées à être activées en production (comptes clients, fidélité, Box, promotions, etc.) et leurs règles.
3. Les migrations de base de données autorisées (modèle client, remises, abonnements…).
4. Les prestataires et accès externes (Notch Pay, e-mail, WhatsApp, notifications) et leurs environnements de test.
5. Le calendrier de déploiement en recette et la reconstruction de l'APK.

## Ce qui n'est pas fait (volontairement)

Fusion, déploiement en recette ou en production, reconstruction de l'APK, nouvelles fonctions métier : en attente de votre autorisation ou du prompt V7.
