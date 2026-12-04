# LOT 02 — Phase B : modèles et migration `demandes_resa`

Date : 2026-12-04. Base : PostgreSQL 17 (conteneur local `postgres:17-alpine`), Django 5.2.20.
Aucune base distante, aucune donnée client réelle : données de démonstration (`nevarys_seed_demo`)
et trois commandes fictives (`fictif{0,1,2}@example.com`, numéros +23769900000x).

## Périmètre

- Nouvelle application `reservations` (label `demandes_resa`), migration unique `0001_initial` :
  10 tables, 68 instructions DDL (`sqlmigrate demandes_resa 0001`), uniquement des `CREATE TABLE`,
  `CREATE INDEX` et contraintes `CHECK`/`UNIQUE`/clés étrangères vers des tables existantes.
- **Aucune table existante n'est modifiée.** `orders.Commande` n'est pas touchée : l'AlterField DEC-274
  reste soumis à approbation écrite (docs/lot02/A_DOSSIER_ALTERFIELD_DEC274.md). Aucune migration
  `orders`, aucun SQL direct.
- `orders.Reservation` reste la détention liée aux commandes ; `DetentionDemande` est la détention
  liée aux demandes. Les deux alimentent `Variante.stock_reserve` (invariant vérifié par
  `reservations.services.verifier_invariants`).

## Procédure exécutée sur copie

1. Base « avant LOT 02 » construite avec un module de réglages qui retire l'application
   (`INSTALLED_APPS` sans `reservations`) : `migrate`, `nevarys_seed_demo`, 3 commandes fictives.
2. Empreinte : nombre de lignes de chaque table (102 tables, 778 lignes) + SHA-256 de
   `id:stock_physique:stock_reserve` de toutes les variantes.
3. Sauvegarde `pg_dump -Fc` (416 855 octets) puis restauration dans deux bases neuves
   (`pg_restore`) : empreintes identiques à la source. **Sauvegarde restaurée et vérifiée.**
4. Sur la copie restaurée : `migrate demandes_resa` (4,8 s, processus Django compris).
   10 tables créées ; seules tables existantes modifiées : `django_migrations` (+1),
   `django_content_type` (+10), `auth_permission` (+42) — métadonnées Django créées après la migration.
5. Deux demandes fictives créées par le service (2 unités chacune) : `stock_reserve` passe de 1 à 3
   sur chaque variante (1 commande + 2 demande), invariants sans écart.
6. Contrôle `nevarys_resa_retour_arriere` (sans `--appliquer`) : **refuse** (code ≠ 0) tant que des
   détentions sont actives — garde-fou avant `migrate … zero`.
7. `nevarys_resa_retour_arriere --appliquer` : parcours désactivé, 2 demandes terminées (état
   `annulee`, données conservées), 0 détention active, 0 écart.
8. `migrate demandes_resa zero` (4,8 s) : empreinte comparée à l'état initial — **stock identique
   (SHA-256 égal)**, toutes les tables métier identiques ; restent `django_content_type` et
   `auth_permission` (métadonnées non supprimées par Django lors d'un retour arrière, sans effet
   fonctionnel ; `remove_stale_contenttypes` peut les retirer, décision d'exploitation).
9. Réapplication `migrate demandes_resa` : OK ; `makemigrations --check` : aucun changement ;
   `check --fail-level WARNING` : aucun problème.

## Retour arrière en production (procédure)

| Niveau | Action | Perte de données |
|---|---|---|
| 1 | `ParametresReservation.mode_actif = False` (WORKSHOP ou `modifier_parametres`), historisé | aucune |
| 2 | `nevarys_resa_retour_arriere --appliquer` : rend tout le stock détenu | aucune (demandes conservées) |
| 3 | `nevarys_resa_retour_arriere` (contrôle, doit réussir) puis `migrate demandes_resa zero` | **tables des demandes supprimées** : sauvegarde `pg_dump` préalable obligatoire |
| 4 | Restauration de la sauvegarde `pg_dump` prise avant la migration | retour à l'instant de la sauvegarde |

Le niveau 3 n'est jamais exécuté sans le niveau 2 : sinon les unités détenues resteraient comptées
dans `stock_reserve` (stock invendable). Le niveau 4 n'est pas une décision technique : il efface les
commandes passées depuis la sauvegarde.

## Tests ajoutés

- `reservations/tests/test_modeles.py` : singleton et bornes des paramètres, cohérence d'une demande,
  `convertie ⇔ commande`, détention sous plafond, total de ligne, unicité des détentions, protection
  des variantes.
- `reservations/tests/test_parametres.py` : historisation avant/après avec auteur, aucun historique
  sans changement, refus des champs inconnus (ex. taux de commission) et des valeurs invalides,
  contrôle de retour arrière, restitution du stock, idempotence, écart signalé jamais corrigé.

## Limites

- Copie construite à partir des données de démonstration, pas d'une copie de la production
  (aucun accès production dans ce mandat, et aucune donnée client réelle autorisée).
- Durées mesurées sur un poste de développement, base quasi vide : ce ne sont pas des durées de
  production. Les tables sont nouvelles et vides : la migration ne réécrit aucune table existante
  et ne prend pas de verrou long sur les tables existantes (seulement les clés étrangères créées).
