# LOT 02 — Dossier AlterField `orders.Commande` (DEC-274 / R-35) — APPROUVÉ PAR ÉCRIT, APPLIQUÉ (branche)

Statut (2026-12-04, finalisation) : autorisation écrite conditionnelle reçue avec le mandat de finalisation
(exactement trois adaptations : e-mail et opérateur facultatifs pour les commandes issues de réservation, canal
« resa »). Appliqué par `orders/migrations/0008_dec274_reservation.py` (aucune instruction SQL), répété sur copie
PostgreSQL 17 fictive avec sauvegarde et restauration vérifiées. Non appliqué en recette ni en production.
Voir `G_FINALISATION.md`. Le texte ci-dessous est le dossier tel que soumis (historique conservé).

## Besoin
Une demande de réservation n'exige ni e-mail ni opérateur Mobile Money (DEC-275, prompt LOT 02 §3).
`orders.Commande` exige aujourd'hui `email` (EmailField non vide) et `operateur` (choix MTN/Orange
obligatoire), et `canal` n'a pas de valeur « réservation ». Convertir une demande sans ces données
obligerait à inventer un e-mail ou un opérateur.

## Champs exacts proposés (trois changements d'état Django, aucun SQL)
| Champ | Aujourd'hui | Proposé | SQL attendu |
|---|---|---|---|
| `email` | `EmailField(max_length=120)` | `EmailField(max_length=120, blank=True)` | aucun (`blank` est une règle de validation) |
| `operateur` | `CharField(max_length=8, choices=Operateur)` | idem + `blank=True` | aucun |
| `canal` | choix `web` / `app` | ajout du choix `resa` (« Réservation ») ; `max_length=8` inchangé | aucun |

`reservation_expire_le` reste obligatoire : à la conversion, il reçoit le plafond absolu de la demande.

## Impact sur les données et usages historiques
- Lignes existantes : inchangées (aucune colonne modifiée, aucun backfill).
- Code qui suppose un e-mail : `orders.services:468`, `orders.apres_vente:119,253`, `payments.services:182`,
  `workshop.commandes:140,142` (mise en file d'e-mails) ; `loyalty.parrainage:83`, `loyalty.services:46,386`
  (rapprochement par e-mail). Correction requise : ne pas mettre en file un e-mail vide, ignorer le
  rapprochement fidélité sans e-mail. `payments.fournisseurs.notchpay:118` n'est appelé qu'avec une tentative.
- Code qui suppose un opérateur : paiement Mobile Money uniquement (aucune tentative créée à la conversion).

## Solutions additives explorées
1. Écrire `""` sans migration : viole le contrat déclaré des champs (choix), refusé.
2. E-mail fictif (`…@invalid`) : donnée inventée, refusé.
3. Table annexe liée en OneToOne : ne lève pas l'obligation `email`/`operateur` de `Commande`.
4. N'autoriser la conversion que si l'agent a recueilli e-mail et opérateur : contraire à « aucun
   opérateur obligatoire » ; possible comme règle provisoire, à décider.

## Migration, tests, retour arrière
- Migration `orders/0008` : `AlterField` ×3, `sqlmigrate` attendu vide ; appliquée, annulée, réappliquée
  sur copie PostgreSQL 17 ; comptes et invariants identiques avant/après.
- Tests : historique (panier, paiement simulé, reçus) inchangé ; e-mail vide jamais mis en file ;
  conversion sans e-mail ni opérateur.
- Retour arrière : migration inverse (aucun SQL) ; elle échouerait seulement si des commandes `resa`
  existent — elles restent valides en base, seule la validation de formulaire changerait.

## Arbitrage métier associé (bloquant indépendamment du schéma)
Après conversion, la commande n'a ni paiement (paiement à la livraison désactivé, aucun prestataire
choisi) ni expiration : le stock transféré vers `orders.Reservation` resterait réservé sans fin.
Il faut décider qui libère ce stock et quand (plafond, livraison, annulation). Sans cette règle, la
conversion ne doit pas être activée, même avec l'AlterField approuvé.
