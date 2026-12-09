# LOT 06 — Phase A : rôle SQL de moindre privilège (R-61), restauration, garde-fous

## 1. Rôle SQL applicatif distinct du propriétaire (VÉRIFIÉ)

- Code : `commissions/roles_sql.py` ; commande `manage.py roles_sql --role <nom> --appliquer | --verifier` ; alias de base
  « proprietaire » (variable `DATABASE_URL_PROPRIETAIRE`, migrations et maintenance) distinct de « default » (identité applicative).
- Le rôle applicatif : ni superuser, ni createdb, ni createrole, ni replication, ni bypassrls ; **ne possède aucune table**, n'est
  pas membre du propriétaire ; aucun DDL (schéma `public` : CREATE retiré) ; SELECT/INSERT/UPDATE/DELETE sur les tables courantes
  SAUF le journal (`commissions_ecriture`, `commissions_ligneecriture`, `commissions_historiquecommission`,
  `retraits_journalretrait`) : SELECT et INSERT seulement ; aucun TRUNCATE ni TRIGGER ni REFERENCES ; `search_path` fixé
  (`public, pg_catalog`) ; fonctions de déclencheur à `search_path` fixé (migrations 0002 et retraits 0001) ; connexion
  limitée à la base ; droits par défaut des futures tables posés pour le propriétaire (le journal se complète en relançant la commande après chaque migration).
- Preuve : `commissions/tests/test_roles_sql.py` (connexion distincte avec la vraie identité : 14 opérations interdites refusées,
  dont ALTER/DROP/TRUNCATE/UPDATE/DELETE du journal, désactivation et suppression de déclencheur, remplacement d'une fonction de
  protection, CREATE SCHEMA, `ALTER ROLE … SUPERUSER`, `pg_read_file`, `COPY … TO PROGRAM`, `SET SESSION AUTHORIZATION` ; détection
  d'un privilège ajouté à tort) et `scripts/lot06/copie_roles_restauration.sh` (traitement, retraits et rapprochement exécutés avec cette identité).
- **Configuration réelle (LOT 08, non faite)** : deux jeux d'identifiants (propriétaire pour les migrations, applicatif pour le
  service), mots de passe générés hors dépôt, `roles_sql --appliquer` après chaque migration, journal des connexions PostgreSQL.
  Limite : un superutilisateur PostgreSQL reste tout-puissant.

## 2. Sauvegarde et restauration complètes (VÉRIFIÉ sur copie fictive)

`pg_dump -Fc` du propriétaire → `pg_restore` complet dans une autre base : comptages identiques, 19 déclencheurs restaurés
(identique à la source), rapprochement sans constat critique, append-only toujours actif. Limite : une restauration `--data-only`
exige la désactivation des déclencheurs (non pratiquée). **Aucune suppression du ledger comme retour arrière réel** : la garde
`commissions/garde_migration.py` refuse le retour arrière des migrations du ledger et des retraits sur toute base dont le nom ne
commence pas par `test_` ou ne contient pas `_copie` (preuve : script, étape 5).

## 3. Activation sensible à quatre yeux (VÉRIFIÉ)

`ActivationSensible` : le calcul simulé des commissions et les retraits simulés ne s'activent que sur demande motivée d'une personne
et approbation d'une AUTRE (contraintes de base + déclencheur d'immuabilité de la décision) ; la désactivation (sens sûr) reste possible par une seule personne motivée.
Tests : `commissions/tests/test_activation.py`, `retraits/tests/test_ecrans.py`.

## 4. Risques hérités traités / reportés

| Réf. | Traitement | Statut |
|---|---|---|
| M-2 (jeton dans l'URL) | le jeton passe en session, l'URL visible est nettoyée (`/saisie/`) ; `Referrer-Policy: same-origin` | traité (tests) |
| Texte libre et données personnelles | motifs, preuves, notes : numéros et e-mails masqués avant enregistrement | traité (tests) ; masquage heuristique |
| Pagination | après-vente paginé (20 par page) ; listes de retraits (50 par page) | traité |
| Quatre yeux par PERSONNES (lien compte ↔ personne), registre des conflits d'intérêts, attribution manuelle par une personne | non traités : nécessitent une décision d'organisation et un registre de liens | reporté LOT 07 (R-63) |
| M-1 (écart de temps de réponse), M-5 (plafond de connexion par compte) | non critiques pour les retraits simulés | reporté LOT 07 |
| B-20 (canal e-mail / SMS réel) | vérification et step-up SIMULÉS (code, authentification récente) ; aucun canal réel | ouvert |
