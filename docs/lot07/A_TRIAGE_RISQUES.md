# LOT 07 — Triage unique des risques et matrice des correctifs

Statuts : **VÉRIFIÉ** (exécuté, preuve citée) · **HYPOTHÈSE** · **NON TESTÉ** · **NON FAIT**. Données fictives ; aucun test humain (0).
Référence : `cd26023` (LOT 06, CI 5/5, 1 559 tests, 93 % lignes CI). Aucun audit refait : seuls les risques ouverts sont traités.

## 1. Matrice risque → correctif → preuve

| Risque | Classe | Contrôle manquant constaté | Correctif LOT 07 | Preuve | Statut |
|---|---|---|---|---|---|
| R-68 npm (1 critique cross-spawn, 6 modérés, 1 faible) | critique avant clôture | lockfile mobile vulnérable (outillage de build ; css-what côté runtime via react-native-svg) | `npm audit fix` sans `--force` (cross-spawn, node-forge) + surcharges `minimatch ^11.0.13`, `css-what ^8.1.0` | `npm audit` : 0 vulnérabilité ; typecheck, 30 tests unitaires, export web Expo OK | CORRIGÉ |
| R-69 roue `shellcheck-py` suivie par git | amélioration | binaire sans usage ni provenance dans le dépôt | retirée du dépôt courant (hachage identique à celui épinglé dans `scripts/lot06/outils/req.lock`) ; historique NON réécrit (3,8 Mo restent dans l'historique) | `git rm` ; aucune référence | CORRIGÉ (risque résiduel : historique) |
| `operations_auditevent` modifiable par l'application | bloquant avant activation réelle | audit non append-only | déclencheurs UPDATE/DELETE/TRUNCATE (migration `commissions/0005`) ; rétention seulement par la procédure du propriétaire (`nevarys.retention_audit`) ; privilèges SQL SELECT/INSERT + `UPDATE(acteur_id)` (détachement à la suppression d'un compte) | `test_audit_immuable` (propriétaire ET rôle réel) | CORRIGÉ |
| Migration `commissions/0002` réversible sans garde | bloquant | retour arrière détruisait gel/motif/référence | `GARDE` (refus hors base de test ou `_copie`) | `test_roles_sql` (garde) | CORRIGÉ |
| Mot de passe du rôle SQL en littéral | bloquant LOT 08 | mot de passe lisible dans les journaux du serveur | vérificateur SCRAM-SHA-256 calculé côté client (libpq) ; contrôle de démarrage `nevarys.E061` (`check --deploy`, production) refusant une identité propriétaire/trop puissante | `test_roles_sql` (SCRAM, E061) | CORRIGÉ (mots de passe et rôles réels : LOT 08) |
| R-63 quatre yeux comptés par comptes | bloquant avant activation réelle | un humain pouvait valider avec deux comptes | `PersonneEquipe` + `LienComptePersonne` (lien proposé par un compte, approuvé par une AUTRE personne ; unique par compte actif) ; `memes_personnes` branché sur les 24 contrôles « quatre yeux » des commissions, retraits, après-vente et livraisons ; mode strict `NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE` (imposé en production) ; amorçage opérateur audité (`equipe_identites`) | `accounts/tests/test_personnes.py` (7), tests retraits/commissions | CORRIGÉ techniquement ; **identité réelle NON prouvée** (procédure humaine LOT 08) |
| R-70 succès tardif sur retrait libéré | bloquant | régularisation manuelle hors outil | issue « régularisé » : preuve RELUE chez le prestataire (référence, net, XAF) à la proposition ET à la validation, quatre yeux, écriture idempotente `ret_regularise` (disponible + créance = brut ; versé et frais exacts), jamais de disponible négatif ni de double débit, état d'origine intact, rapprochement (`regularisation_discordante`) | `RegularisationSuccesTardif` (5) | CORRIGÉ en simulation |
| R-64 rapprochement non borné | bloquant avant volume réel | durée linéaire (≈ 22 ms/commission mesurée sous charge) | contrôle une à une borné à 1 500 commissions (réglable) ; au-delà : constat CRITIQUE « rapprochement_incomplet » (jamais de faux vert) ; `rapprocher_par_lots` / `commissions_rapprocher --par-lots` ; retraits borné à 30 000 | `test_volumes` ; mesure 250/1 000/2 500 | CORRIGÉ ; planification de la tâche : LOT 08 |
| Expiration des demandes d'activation | amélioration sûreté | demande fantôme pouvant être approuvée tardivement | péremption configurable (7 j, bornée 1–30), statut « expirée », audit, commande `retraits_traiter` | `test_activation` | CORRIGÉ |
| Changement d'hypothèses de retrait par une seule personne | bloquant avant activation réelle | une personne changeait frais et plafonds | proposition (Finance ou Direction) + décision par une AUTRE personne, expiration, version vue (jamais sur des paramètres changés), non rétroactif | `Parametres` (retraits) | CORRIGÉ |
| Attribution manuelle sans plafond | amélioration | concentration possible par une personne | plafond configurable de 30 attributions manuelles par personne et par 24 h (conflit d'intérêts et auto-attribution déjà refusés) | `test_attribution` | CORRIGÉ |
| Envois de codes de vérification du bénéficiaire | amélioration | remise à zéro des essais à chaque envoi | 5 envois par affilié et par 24 h | `EnvoisDeCodes` | CORRIGÉ |

## 2. Risques non modifiés (inchangés, hors périmètre technique ou conditionnés par une décision humaine)

R-37 (canal d'alerte externe, B-15) · R-45 (validation commerciale B-14) · R-46 (retour arrière avec commandes « resa ») · R-47 (encaissement réel B-16) ·
R-49 (suivi client après retour) · R-51 (mineurs restants) · R-52 (charte juridique) · R-53 (canal réel de vérification, B-20) · R-54 (fenêtre de stockage, B-19) ·
R-56 (registre des liens personnels) · R-59 (HMAC, Argon2id, écart de temps) · R-60 (tests humains, lecteur d'écran, appareils réels) · R-62 (arbitrages Q1–Q22) ·
R-65 (R6) · R-66 (MTN/Orange non lus : hôtes bloqués B-18, non relancés) · R-67 (qualification juridique).
Aucune décision juridique ni commerciale n'est prise ici ; aucune fonction financière n'est ouverte.
