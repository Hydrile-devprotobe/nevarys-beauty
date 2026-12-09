# LOT 06 — Phase F : validation ciblée, scanners, revue indépendante

Statuts : **VÉRIFIÉ** (exécuté, preuve citée) · **HYPOTHÈSE** · **NON TESTÉ** · **NON FAIT**. Données fictives ; aucun test humain (0).

## 1. Tests ciblés (VÉRIFIÉ)

`retraits/tests/` : transitions et refus, flags désactivés, équilibre et conservation (invariants vérifiés à chaque étape),
idempotence, scénarios du simulateur 00 à 08, callbacks (signature, horodatage ancien, corps trop gros, doublon, annonce non confirmée,
tardif contradictoire), incidents à quatre yeux, bénéficiaire (vérification, 5 essais, délai, notification), paramètres versionnés,
écrans WORKSHOP et espace affilié (droits serveur, confirmations, masquage, requêtes bornées), rapprochement (falsifications),
concurrence réelle (`test_concurrence.py`, connexions distinctes, 6 scénarios), conformité de l'adaptateur et absence de sortie réseau.
`commissions/tests/test_roles_sql.py` (identité SQL réelle), `test_activation.py`, `payments/tests/test_lot06.py`.
Répétitions : `scripts/lot06/copie_roles_restauration.sh` (rôle SQL, application sous cette identité, sauvegarde/restauration, garde des retours
arrière : OK) ; `parcours.sh` (Chromium, axe-core 4.10.3, 10 largeurs, 7 pages = 70 contrôles, 0 échec : débordement, WCAG 2.2 A/AA automatique,
cibles ≥ 44 px, console, scripts en ligne, SIMULATION, numéro jamais en clair, 7 rubriques ; examen visuel de deux pages à 390 et 1 280 px).
Aucune conformité WCAG n'est revendiquée (contrôle automatique seulement).

Couverture locale mesurée sur les modules du lot (233 tests ciblés, branches incluses, VÉRIFIÉ) : `retraits/services` 99 %, `workshop/retraits` 99 %,
`commissions/roles_sql` 99 %, `commissions/garde_migration` 100 %, `retraits/adaptateur` 97 %, `retraits/models` 96 %, `retraits/views_affilie` 96 %,
`commissions/rapprochement` 96 %, `commissions/models` 95 %, `commissions/services` 94 %, `retraits/rapprochement` 90 % avant ajout des tests de détection
(avertissements, opération inconnue, référence dupliquée) ; total 94 %. `payments/services` reste à 77 % : module antérieur au LOT 06, seul son durcissement
(corps borné, garde réseau) est couvert ; l'écart est conservé, non masqué. Seuils existants inchangés.

## 2. Performance (VÉRIFIÉ en laboratoire ; terrain NON FAIT)

`scripts/lot06/perf_affilie.sh` : espace affilié authentifié, 390 × 844, 50 Ko/s, latence 400 ms, CPU × 4, **cache froid** (session portée par un
contexte vierge ; une première mesure préchauffée par la connexion a été écartée comme non conforme), statiques compressés : `/affilies/retraits/`
LCP médiane 2 304 ms, **p75 2 328 ms** (cible 2,5 s), CLS 0,0001, 116 Ko ; `/affilies/commissions/` p75 2 284 ms. Comparable au LOT 05
(p75 2 216 à 2 236 ms). Dans les conditions du LOT 04 (statiques non compressés) l'objectif n'est pas atteint (≈ 4,2 s, LOT 05).

## 3. Scanners (outils installés avec l'autorisation du propriétaire, venv hors dépôt, versions et hachages épinglés : `scripts/lot06/outils/`)

| Outil | Résultat | Traitement |
|---|---|---|
| pip-audit 2.10.1 (dépendances Python figées) | aucune vulnérabilité connue | — |
| bandit 1.9.4 (code applicatif hors tests et migrations) | 0 élevé, 4 moyens (B310, B108, B703, B308) | déjà justifiés par `noqa` : HTTPS imposé avant `urlopen` ; fichier de battement configurable ; HTML issu de nos gabarits |
| detect-secrets 1.5.0 | uniquement des faux positifs (alphabets de codes, identifiants de développement et de test fictifs, scripts de copie locale) | aucun secret réel détecté |
| shellcheck 0.11 | 2 avertissements corrigés (SC2155, SC2206) ; scripts `lot03` à `lot06` et `deploy/scripts` : 0 | corrigé |
| npm audit (application mobile) | 5 vulnérabilités (1 critique : cross-spawn, injection de commande sous Windows au BUILD ; node-forge ; minimatch) dans l'outillage Expo | NON corrigé (verrou mobile hors périmètre) → R-68, LOT 07 |
Non installés : semgrep (règles distantes, doublon avec bandit), gitleaks et trivy (binaires hors registre de paquets), lighthouse (remplacé par Playwright + CDP).

## 4. Revue indépendante ciblée (un agent IA distinct, lecture seule, diff `7d0f57f..HEAD` ; pas un audit humain)

Résultat : 0 bloquant, 8 importants, 15 mineurs. Points jugés sains : réservation/libération/règlement, émission hors transaction, succès sur
statut lu, bénéficiaire figé, IDOR.

| Constat (important) | Traitement | Statut |
|---|---|---|
| Verrou `FOR UPDATE` sur l'affilié : interblocage possible avec les insertions à clé étrangère du LOT 05 | `FOR NO KEY UPDATE` partout ; documentation corrigée | corrigé |
| Succès tardif sur un retrait clos : seulement un avertissement, fonds libérés retirables | incident contradictoire ou écart **bloque** tout nouveau retrait de l'affilié ; `succes_sur_retrait_libere` passé en CRITIQUE ; classement à quatre yeux | corrigé (régularisation comptable automatique : NON FAITE → R-70) |
| Retrait approuvé non rejetable (fonds bloqués si le bénéficiaire change) | `rejeter` (Direction, motivé) pour réservé, revue ou approuvé | corrigé |
| Séparation incomplète (relecteur pouvait soumettre ; conflit d'intérêts absent à la soumission et à la proposition) | revue ≠ approbation ≠ soumission (service + contrainte de base, migration 0002) ; conflit d'intérêts contrôlé | corrigé |
| `modifier_parametres` par une personne, sans bornes | bornes de sécurité (délai de bénéficiaire ≥ 1 h, délai d'incertitude ≥ 5 min, maxima) ; double validation : NON FAITE (audit avant/après conservé) | partiel |
| Validation d'une résolution non liée à la proposition lue ; proposition écrasable | version de proposition transportée et comparée sous verrou ; proposition ouverte non écrasable | corrigé |
| `commissions_compte` modifiable par le rôle applicatif, audit modifiable | `commissions_compte` en SELECT/INSERT + déclencheur d'immuabilité (migration commissions/0004) ; `operations_auditevent` : NON traité | partiel |
| Rapprochement : faux négatifs (type/référence, comptes et montants des écritures de retrait) | type de retrait ⇔ référence ; comptes de l'affilié et montants exacts contrôlés par demande | corrigé |
Mineurs corrigés : référence prestataire absente non concordante ; concordance avant le court-circuit des états finaux ; tentative acceptée non écrasée par une
reprise ; interrogation équitable (tour de rôle) ; propriété testée avant de verrouiller ; incident sans retrait ; `search_path` `pg_catalog, public` ; séquences en USAGE/SELECT ;
DSN quoté ; garde des retours arrière sans variable de contournement et nom se terminant par `_copie`.
Mineurs NON traités (documentés) : plafond d'envois de codes SMS (aucun canal réel) ; instantané des soldes affichés ; mot de passe de rôle en littéral SQL (hash SCRAM à prévoir au LOT 08) ;
migration commissions/0002 réversible sans garde ; expiration des demandes d'activation ; obligation du rôle de moindre privilège en production (LOT 08) ; masquage heuristique qui peut vider une preuve numérique.

## 5. Ce qui n'a pas été fait

Tests humains (0), lecteur d'écran réel, clavier complet, zoom 200 %, appareils réels, mesure de terrain ; adaptateur ou sandbox de prestataire réel (interdits) ; avis juridique, comptable, de sécurité ;
régularisation comptable automatique d'un succès tardif ; double validation des changements d'hypothèses ; quatre yeux par personnes. Le produit n'est **pas** prêt pour la production.
