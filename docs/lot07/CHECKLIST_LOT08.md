# LOT 08 — Checklist d'exploitation (préparation LOT 07 ; rien n'est déployé, aucun accès infra utilisé)

Statuts : ☐ à faire au LOT 08 · ✔ préparé et testé localement au LOT 07. Chaque ligne renvoie à une preuve du dépôt.

## Base de données et rôles
- ✔ Rôle SQL applicatif de moindre privilège : `manage.py roles_sql --appliquer` puis `--verifier` (identité réelle) ; journaux append-only
  (`commissions_*`, `retraits_journalretrait`, `operations_auditevent`) en SELECT/INSERT seulement.
- ✔ Mot de passe du rôle : vérificateur SCRAM-SHA-256 calculé côté client (jamais en clair dans une instruction SQL) ; valeur fournie par
  `NEVARYS_ROLE_APP_MOT_DE_PASSE` (variable d'exécution, jamais dans git ni dans les journaux).
- ✔ Contrôle `nevarys.E061` : `NEVARYS_ENV=production manage.py check --deploy --database default` échoue si l'identité de connexion est
  propriétaire, super-utilisateur ou peut modifier/purger un journal (privilèges de colonne inclus). ☐ À exécuter par le déploiement (avant
  `migrate` et à l'entrée du conteneur) : il ne tourne PAS au démarrage du serveur et la CI (`NEVARYS_ENV=recette`) ne le déclenche pas.
- ☐ Deux jeux d'identifiants (propriétaire pour les migrations, applicatif pour le service), rotation, coffre de secrets.
- ☐ Sauvegarde et restauration chiffrées, répétées sur copie (`scripts/lot06/copie_roles_restauration.sh`) ; durée de rétention décidée par le propriétaire.
- ☐ Rétention du journal d'audit : procédure du propriétaire seulement (`SET nevarys.retention_audit = 'oui'`), durée fixée par avis juridique.

## Identité et organisation
- ☐ `NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE=1` (imposé par `production.py`) ; amorçage des liens compte ↔ personne par l'opérateur
  (`manage.py equipe_identites`), après vérification HUMAINE de l'identité (pièce, entretien) ; effectif minimal de trois personnes distinctes
  (revue Finance, approbation Direction, soumission Finance) sinon arrêt sûr.
- ☐ MFA obligatoire pour toute l'équipe (`NEVARYS_MFA_OBLIGATOIRE`), comptes nominatifs.

## Réseau, TLS, compression, cache
- ☐ HTTPS de bout en bout (Caddy), HSTS, redirection ; statiques compressés (zstd/gzip) et empreintes : prérequis du LCP p75 ≤ 2,5 s (mesuré en
  laboratoire avec statiques compressés ; 4,2 s sans compression).
- ☐ Isolation : base non exposée, hôtes autorisés, `ALLOWED_HOSTS`, CSP stricte déjà vérifiée (aucun script en ligne).
- ☐ Interdiction de sortie réseau de paiement : `NEVARYS_PAIEMENT_RESEAU_INTERDIT` conservé tant qu'aucune intégration n'est autorisée.

## Supervision, alertes, tâches
- ☐ Tâches planifiées : `nevarys_taches`, `retraits_traiter` (reprise des émissions orphelines, péremption des demandes sensibles),
  `commissions_rapprocher --par-lots --consigner` (R-64 : volume > 1 500 commissions).
- ☐ Canal d'alerte externe (R-37, B-15) : e-mail équipe, destinataires réels, réception testée.
- ☐ Supervision : disponibilité, latence, 5xx, file de messages, constats critiques du rapprochement (arrêt sûr), retard des tâches.

## Sécurité de la chaîne
- ✔ pip-audit, npm audit, bandit, detect-secrets, ShellCheck rejoués au LOT 07 (voir rapport) ; CI avec `contents: read` seulement ;
  publication/déploiement : déclenchement manuel ou par tag, jamais par un push de branche.
- ☐ Rejouer les scanners à chaque livraison ; dépendances mobiles : surcharges `minimatch`, `css-what` à retirer quand l'amont les corrige.
- ☐ Provenance et signature des images ; digest épinglé (`deploy/scripts/deployer.sh`).

## Retour arrière non destructif
- ✔ Les migrations financières refusent tout retour arrière hors base de test ou copie `_copie` (`commissions/garde_migration.py`) ;
  correction par écriture compensatoire, jamais par suppression du ledger.
- ☐ Procédure de retour arrière de l'application (image précédente) répétée sur recette ; fonctions financières désactivées avant tout retour.

## Accès privés de recette
- ☐ Recette fermée (liste d'accès), données fictives, comptes nominatifs temporaires, aucun accès public ; B-17 (hébergement) décidé.

## Conditions humaines, juridiques, commerciales (NON acquises, indépendantes de la technique)
Décisions Q1–Q22, avis avocat et expert-comptable, qualification juridique (R-67), contrat et documentation du prestataire (R-66), intégration
réelle autorisée séparément, canal de vérification réel (B-20), tests humains (lecteur d'écran, appareils réels), audit humain de sécurité,
validation opérationnelle. Le sous-ledger n'est pas une comptabilité SYSCOHADA. Aucune fonction financière n'est ouverte.
