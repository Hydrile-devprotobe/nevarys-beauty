# Phase E — Blocages réels, hypothèses et décisions à arbitrer

## Blocages RÉELS (empêchent de commencer le lot concerné)
| Blocage | Lot | Qui lève |
|---|---|---|
| Autorisation explicite du propriétaire pour tout code applicatif | 02 | propriétaire |
| Décision sur l'exception « AlterField sur `orders.Commande` » (canal, e-mail facultatif, mode de règlement) ou sur une alternative sans modification | 02 | propriétaire |
| Tâche d'expiration opérationnelle (passe isolée dans `nevarys_taches`) | 02 | équipe technique |
| Choix du prestataire Mobile Money et lecture de sa documentation officielle | 06 | propriétaire + recherche dédiée (≥ 10 sources par sous-spécialiste, au moment du lot) |
| Rôle PostgreSQL applicatif distinct du propriétaire de schéma (append-only) | 05 | exploitation |
| Avis juridiques (données personnelles, statut des affiliés, fiscalité, agréments, conditions de vente) | 02, 04, 06, 08 | conseil juridique local ; non engagés |
| Tests humains (ou dérogation) | avant choix définitif et production | propriétaire |

## Hypothèses configurables (NE bloquent PAS)
Détention 4 h ; plafond absolu 24 h ; 3 réservations actives par numéro ; rappel 30 min ; 3 tentatives de rappel ; quantité maximale ; horaires 8–19 h lundi–samedi ; durée de vie du lien de suivi 7 jours ; taux de commission 10 % (exemple) ; seuil de double approbation ; délai de sécurité avant disponibilité ; arrondi. TOUTES sont des exemples de démonstration, jamais des règles.

## Décisions ouvertes (propriétaire)
D-E1 Nom de l'application de réservation (`reservations`/label `demandes_resa` proposé) et découpage `reservations`/`affiliation`/`ledger`.
D-E2 Règle du samedi soir / dimanche : plafond plus long, expiration au premier créneau ouvré, ou message honnête (LOT 02).
D-E3 Coffrets et Box dans le périmètre de la réservation directe ou non (LOT 02).
D-E4 Canal de vérification pour l'annulation depuis un autre appareil (rappel du centre d'appels seul ou code par un canal enregistré) ; aucun envoi automatique SMS/WhatsApp.
D-E5 Mesure de performance terrain (RUM) : oui/non, avec consentement.
D-E6 Contrôles compensatoires de petite équipe (LOT 05) : approbation + revue a posteriori indépendante, ou deux personnes distinctes obligatoires.
D-E7 MFA affilié avant retrait ; délai de gel après changement de numéro de retrait.
D-E8 Sort d'une dette à la clôture ou suspension d'un affilié ; prescription ; ordre d'imputation.
D-E9 Règle de suspension d'un affilié (nouvelles attributions, droits acquis) (LOT 04/05).
D-E10 Drapeaux : paramètre en base (recommandé) ou variable d'environnement.
D-E11 Position de la mise à jour de sécurité Django (avant LOT 02 recommandé).
D-E12 Rétention des demandes non confirmées, jetons, journaux (avis juridique).
D-E13 Inventaire des divergences `identite/` vs `static/img/` (or #E8B74E vs #E6C477 ; ivoire #FFF8EC vs #FAF4FA) : inventaire seulement, logo provisoire conservé.

## Arbitrages enregistrés à la clôture du LOT 01 (DEC-271 à DEC-287)
Enregistrés : applications (reservations/affiliation/ledger) ; AlterField strictement indispensable sur orders.Commande, soumis par écrit avant LOT 02 ; horaires 24 h/24 avec plafond absolu et libération automatique ; coffrets et Box hors parcours principal, périmètre au LOT 02 ; vérification d'annulation par canal fiable ou centre d'appels ; petite équipe sans cumul de rôles ; MFA affilié pour retrait et changement de numéro ; dette par compensation ; suspension ; drapeaux en base ; Django en phase A du LOT 02 ; données et rétention avec avis juridique ; identité et inventaire ; mesure terrain sous validation.
Toujours ouverts (paramètres différés, à fixer aux lots indiqués) : durées de gel et de MFA (LOT 04/05/06) ; seuil de double approbation (LOT 05) ; ordre d'imputation de la dette et sort à la clôture (LOT 05 + avis juridique) ; règle de suspension détaillée (LOT 04) ; périmètre des coffrets (LOT 02) ; règles hors horaires (LOT 02) ; taux, arrondi, délais, plafonds de retrait (LOT 05/06) ; durées de rétention (avis juridique).
