# LOT 02 — Finalisation (2026-12-04)

Mandat : `PROMPT_FINALISATION_LOT02_NEVARYS` (autorisation écrite de DEC-274 et des arbitrages associés).
Branche `claude/nevarys-cameroun-b2c-fnskkl`, sans fusion main, sans déploiement, parcours désactivé par défaut.

## 1. DEC-274 appliqué (R-35)

- `orders/migrations/0008_dec274_reservation.py` : trois `AlterField` seulement.
  - `email` : `blank=True`.
  - `operateur` : `blank=True`.
  - `canal` : ajout du choix `resa`.
  - `sqlmigrate` ne produit **aucune instruction SQL** : ce sont des validations Django, pas des colonnes.
- Les validations historiques sont inchangées. La boutique web et l'API mobile exigent toujours e-mail et opérateur, car `creer_commande` et les formulaires n'ont pas été modifiés (test `test_parcours_historiques_exigent_toujours_email_et_operateur`).
- Les chemins qui supposaient un e-mail sont protégés :
  - outbox : destinataire vide ignoré ;
  - fidélité ;
  - parrainage.
- Répétition sur copie PostgreSQL 17 fictive (`scripts/lot02/migration_copie.sh`) :
  - sauvegarde `pg_dump` vérifiée ;
  - migration avant, avec comptes et sommes identiques avant et après (commandes, lignes, réservations, demandes, stock) ;
  - contraintes présentes ;
  - conversion réelle ;
  - retour arrière avec une commande `resa` présente (les données sont conservées) ;
  - réapplication ;
  - restauration dans une base distincte, comparée à l'état avant.
- Aucune base de recette ou de production n'a été touchée. Aucun SQL direct.

## 2. Conversion demande → commande

`reservations.services.convertir_en_commande(demande_id, acteur, zone_id, accord_client, repere)`.

**Conditions d'entrée**
- Permission serveur `demandes_resa.convertir_demandes`, accordée aux rôles Direction et Logistique.
- Accord du client obligatoire : case à cocher, tracée dans l'événement `accord_client` avec le total accepté.
- Demande CONFIRMÉE et non échue. Une demande échue est expirée, et le refus n'est levé qu'après validation de l'expiration.
- Zone livrable et autorisée pour chaque produit.

**Idempotence** : verrou sur la demande, `cle_idempotence=resa-<pk>`, relations OneToOne. Un rejeu renvoie la commande existante, sans nouvelle commande ni nouveau débit.

**Ordre des verrous** : Demande → (Commande créée) → Reservation → DetentionDemande → Variante. C'est l'ordre global de DEC-290.

**Prix** : sous-total, remise et devise sont repris de la demande (prix convenu). Les frais de la zone sont séparés. Les taxes incluses sont calculées sur le montant net.

**Paiement** : aucune tentative de paiement n'est créée, et aucun paiement automatique n'est lancé.

## 3. Stock après conversion

| Étape | Effet sur le stock | Garantie |
|---|---|---|
| Conversion | Détention TRANSFÉRÉE vers une `orders.Reservation` ACTIVE | Aucune déduction : les unités restent comptées une fois dans `stock_reserve` |
| Non-paiement | Aucun | Jamais d'annulation pour ce seul motif |
| Expédition | Consommation unique (réservé → vendu, mouvement VENTE) | Revérifiée sous verrou ; refusée si aucun stock affecté |
| Annulation par l'équipe (avant expédition) | Libération unique | Motif obligatoire ; client : jamais (bouton absent, service refuse) |
| Après expédition | Aucun | Retour par procédure distincte ; jamais de réintégration automatique |

- **Réexamen** : `AffectationCommande` porte une échéance de 48 h (hypothèse pilote configurable) et des prolongations motivées de 24 h, 2 au maximum, sous un plafond dur.
  - La prolongation est idempotente (nombre de prolongations vu au moment du clic) et réservée aux personnes habilitées à convertir.
  - Les alertes « réexamen dû » et « plafond dépassé » (critique) n'entraînent jamais d'annulation automatique.
- **Drapeau** `NEVARYS_RESA_EXPEDITION_SANS_PAIEMENT`, par défaut à False : préparer ou expédier une commande `resa` non payée est interdit tant que le paiement à la livraison n'est pas décidé. La livraison exige toujours le statut PAYÉ.
- **Conséquence (blocage B-16)** : sans décision, une commande `resa` ne peut qu'être annulée.
- **Coffrets et Box** : un coffret converti affecte puis consomme ses composants. La Box n'est jamais réservable, et les coffrets sont désactivés par défaut.
- **Actions de rapprochement** (« vérifier », « réaffecter », « clôturer ») : elles sont refusées pour une commande `resa`, qui n'a pas de paiement en ligne. `reaffecter_stock` ne reprend que les réservations libérées. Le cas des commandes web était un défaut préexistant, corrigé et testé.

## 4. R-45 et R-37 (hypothèses pilotes configurables, non validées commercialement)

- 3 demandes actives par numéro ; détention de 4 h ; plafond absolu de 24 h ; objectif de rappel de 30 min.
- 50 % du stock physique au plus détenu par des demandes en ligne non vérifiées, plafond `max(1, physique × 50 %)`.
  - Règle de la dernière unité : un article à 1 unité reste réservable.
  - La saisie assistée n'est pas comptée.
- Quantité maximale par produit (`LimiteProduit`) ; limite par réseau adaptative : base + confirmations des 24 h précédentes, au plus le double. Aucun blocage global, et les autres réseaux restent servis.
- Alerte d'activité inhabituelle sans blocage.
- Dérogation réservée à la Direction : motif tracé, et elle ne lève jamais le contrôle du stock physique.
- Vérification renforcée proportionnée (quantité, part élevée) : attestation d'appel par l'agent, sans compte et sans SMS.
- **R-37** : alertes locales `AlerteLocale`.
  - Types d'alerte : retard d'expiration, erreurs, réexamen, plafond, réseau, activité.
  - Fonctionnement : dédupliquées par clé, page WORKSHOP `/reservations/alertes/`, acquittement tracé.
  - Aucun canal externe (B-15).

## 5. DEC-297 révisé : prix et promotions

- **Promotions candidates** : publiques, automatiques, sans code, non personnelles, sans niveau de fidélité et **sans limite par client** (le demandeur n'est pas identifié, la limite serait inapplicable). Règles serveur existantes (`promotions.services.evaluer`), sans cumul non autorisé.
- **Instantané** (`sous_total`, `remise`, `devise=XAF`, `RemiseDemande`) avec contraintes en base : total = sous-total − remise, et remise ≤ sous-total.
- **Montant vu = montant enregistré.** Le formulaire porte la signature « promotions | quantité | montant ».
  - Un montant exactement proportionnel à une autre quantité est accepté.
  - Sinon, refus 409 explicite avec le montant exact pour la quantité demandée. Le renvoi vaut acceptation, sans boucle de refus.
- **Limites d'usage** : les demandes actives comptent dans la limite globale. Une fois la demande convertie, c'est la commande qui compte, jamais les deux.
- **Conversion** : prix convenu repris même après une hausse ou la fin de la promotion. Les frais sont présentés et acceptés au téléphone. Aucune hausse silencieuse.

## 6. Preuves

- **Tests**
  - `reservations/tests/test_finalisation.py` (36), `test_concurrence_fin.py` (8 sur PostgreSQL, connexions distinctes) et `test_revues.py` (21).
  - Les tests de concurrence ont été répétés 3 fois sans échec.
- **Parcours navigateur** (`scripts/lot02/*.js`), vérifiés à chaque étape avec axe-core (WCAG 2.2 AA) et contrôle de débordement :
  - BEAUTY : 6 largeurs de 320 à 1920 px ;
  - WORKSHOP : 1440, 320 et 1920 px ;
  - étapes couvertes : conversion réelle, prolongation, alertes.
- **Exception Chromium de transition CSS** :
  - elle est comptée et publiée, jamais masquée en silence ;
  - un témoin ciblé neutralise `@view-transition` et exige zéro erreur.
- **Latence** : `scripts/lot02/perf.py`, client unique séquentiel, serveur de développement. Ce n'est pas un test de charge.
- **Requêtes** : nombre de requêtes constant (tests `Requetes`) sur la file, la fiche convertie et les alertes.

## 7. Retour arrière

1. Code : `git revert` des commits de finalisation.
2. Avant de revenir à l'ancien code : annuler ou traiter les commandes `resa` en cours. L'ancien code ne consomme ni ne libère leurs réservations : risque R-46.
3. Migrations : `migrate demandes_resa 0001`, qui supprime les tables d'affectation, de remises, de limites et d'alertes (sauvegarde préalable). Puis `migrate orders 0007` : aucun SQL, les commandes sont conservées.
4. Le parcours reste désactivé par défaut (`mode_actif=False`).
