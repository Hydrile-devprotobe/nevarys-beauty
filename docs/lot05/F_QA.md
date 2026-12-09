# LOT 05 — Phase F : qualité, tests, revues indépendantes

Date : 2026-12-09. Statuts : **VÉRIFIÉ** (exécuté, preuve citée) · **HYPOTHÈSE** · **NON TESTÉ** · **NON FAIT**.
Toutes les données sont fictives. Aucun test humain n'a été réalisé (0 participant).

## 1. Contrôles statiques (VÉRIFIÉ, commit final)

`uv run --frozen ruff check .` → aucun constat ; `ruff format --check .` → tous formatés ; `manage.py check` → aucun
problème ; `makemigrations --check --dry-run` → aucune migration manquante.

## 2. Suite de tests sur PostgreSQL réel et couverture

| Mesure | Résultat | Statut |
|---|---|---|
| Suite complète, PostgreSQL 16 local, `coverage run --branch manage.py test --parallel 1` (arbre de travail du commit 68ad7d3) | **1 442 tests OK** (1 133 s) ; état de référence : 1 352 | VÉRIFIÉ |
| Couverture globale (branches comprises) | **91 %** (19 353 instructions, 1 368 non couvertes) ; objectif ≥ 91 % | VÉRIFIÉ |
| Chemins financiers critiques (`commissions/services.py`, `rapprochement.py`, `protections.py`, `apres_vente.py`, `models.py`), suite `commissions` seule (borne basse), après ajout des tests de refus de l'après-vente | **95,8 %** au total (1 078 / 1 125 instructions et branches) : services 95 %, rapprochement 95 %, modèles 95 %, après-vente 100 %, protections 100 % ; objectif ≥ 95 % | VÉRIFIÉ |
| Mesure intermédiaire (suite complète, avant ces tests) | après-vente 89 %, protections 93 % : sous l'objectif, d'où les tests ajoutés (`test_revues.py`, classes `ApresVenteRefus` et `VidageDeTestHorsPostgreSQL`) | VÉRIFIÉ |
| Suite `commissions` après les derniers ajouts | 77 tests OK | VÉRIFIÉ |
| CI GitHub sur le commit final exact | voir rapport final (exécution et résultat de chaque travail) | VÉRIFIÉ au moment du rapport |

Tests propres au LOT 05 (extraits) :
- `commissions/tests/test_ledger.py` : partie double, append-only (UPDATE/DELETE/TRUNCATE refusés par PostgreSQL),
  équilibre différé, idempotence, empreinte incohérente, règles à quatre yeux, non-rétroactivité, arrondis et
  plafond, exemples E1, E3 à E6, E8, remboursement répété (deux cycles échec puis succès), affilié suspendu.
- `test_proprietes.py` : 24 graines de suites d'événements aléatoires reproductibles (ventes, remboursements, échecs,
  livraisons, corrections) ; après chaque étape : débits = crédits, aucun constat critique au rapprochement, au plus
  une commission active par vente, commission active seulement sur vente éligible et pour l'affilié effectif,
  net = attendu ≤ initial, rejeu sans nouvelle écriture (idempotence).
- `test_concurrence.py` (PostgreSQL réel, fils d'exécution) : traitements simultanés (une seule commission, une seule
  écriture), validation et remboursement simultanés, correction et traitement simultanés (aucun double bénéficiaire),
  panne au milieu d'une écriture puis reprise par rejeu, ligne ajoutée hors de la transaction de son écriture refusée.
- `test_rapprochement.py`, `test_couverture.py` : falsifications détectées (ligne modifiée, écriture orpheline, solde
  négatif, projection faussée, état incohérent), arrêt sûr, levée refusée tant qu'un constat critique subsiste.
- `test_revues.py` : exemples E2 (700) et E7 (nouvelle génération après remboursement total puis échec), gel à quatre
  yeux, règle à la date de figement, défis invalidés à la suspension, référence source des réductions.
- `test_ecrans.py` : matrice d'accès (aucun accès par simple URL), confirmations obligatoires, erreurs par champ,
  requêtes bornées quel que soit le volume, sept rubriques, espace affilié (bandeau SIMULATION, seuil de détail).
- `affiliation/tests/test_lot05.py` : récupération, jetons hachés à usage unique, expiration, limites, réponses
  uniformes, durée absolue de session, libellés sans mention interne, canal absent.

## 3. Navigateur, migration, performance

| Contrôle | Résultat | Statut |
|---|---|---|
| `scripts/lot05/parcours.sh` (Chromium, Playwright 1.63.0, axe-core 4.10.3) : 12 pages × 10 largeurs (320 → 1920) — page publique, espace affilié (commissions, sécurité, aide), WORKSHOP Finance (liste, détail, règles, contrôle, après-vente, corrections, page d'erreur 400), WORKSHOP Direction (règles) | **120 contrôles, 0 échec** après correction : débordement, axe WCAG 2.2 A/AA, cibles ≥ 44 px, console, scripts en ligne, bandeau SIMULATION, retrait désactivé, confirmation présente, champ en erreur signalé et saisie conservée, 7 rubriques (Direction, 1440 px) | VÉRIFIÉ (contrôle automatique ; aucune conformité WCAG revendiquée) |
| Constat corrigé par ce parcours | `scrollable-region-focusable` (grave) sur le tableau de l'espace affilié à 320, 360 et 390 px → tableau empilé en cartes | VÉRIFIÉ |
| `scripts/lot05/migration_copie.sh` (copie PostgreSQL fictive) | sauvegarde `pg_dump` lisible ; migration avant : comptes et sommes identiques ; 7 tables et 14 déclencheurs présents ; données nouvelles (règle, commission, écritures) ; modification d'écriture refusée par PostgreSQL ; rapprochement sans constat critique (8 contrôles) ; retour arrière AVEC ces données : tables retirées, données commerciales intactes ; réapplication complète ; restauration identique | VÉRIFIÉ |
| Retour arrière | destructeur pour le ledger (tables supprimées) : à n'utiliser que sur copie ; documenté | VÉRIFIÉ / limite |
| Performance réseau lent (R-60) | voir `A_AUDIT_ET_CORRECTIFS.md` §3 : p75 2,2 s (statiques compressés), 4,2 s (conditions exactes LOT 04) | VÉRIFIÉ en laboratoire ; terrain NON FAIT |

## 4. Revues indépendantes (agents IA distincts, lecture seule du diff `6c04574..HEAD`)

Les relecteurs n'ont pas écrit le code relu. Ce ne sont ni des personnes, ni des professionnels habilités.

### 4.1 Comptabilité / finance (1 bloquant, 5 importants, 7 mineurs)

| # | Sévérité | Constat | Traitement |
|---|---|---|---|
| C1 | Bloquant | Réduction répétée non écrite (clé = transition d'état) | **Corrigé** : clé incluant le rang de l'écriture ; contrôle net = attendu après chaque traitement ; test deux cycles |
| C2 | Important | Reprise sans extinction préalable de la créance | **Corrigé** (créance d'abord) |
| C3 | Important | Identités de rapprochement tautologiques | **Corrigé** : comptes d'un autre affilié, part négative par commission, attente avec disponible, montant initial recalculé, exhaustivité (« à calculer ») |
| C4 | Important | Pas de lien vers la pièce source | **Corrigé** : `reference_source` sur réductions et reprises (migration additive) |
| C5 | Important | Plafond qui neutralise un remboursement partiel | **Documenté, à arbitrer** (dossier B, Q5 ; aide affichée à la saisie) |
| C6 | Important | Carte cadeau jamais commissionnée ; motif du dossier inexact | **Dossier corrigé**, à arbitrer (Q2) |
| C7 | Mineur | Base réduite au-delà du prorata | Documenté, à arbitrer (Q7) |
| C8–C11, C13 | Mineurs | Remboursement à la livraison, date de valeur, libellés/SYSCOHADA, correction tardive, contrat de retrait | Documentés (dossier B §3, contrat LOT 06, R-62) |
| C12 | Mineur | Couverture des exemples surestimée | **Corrigé** : tests E2 et E7, texte du dossier rectifié |

### 4.2 Fraude / abus (1 bloquant avant activation, 9 importants, 3 mineurs)

| # | Constat | Traitement |
|---|---|---|
| 1 | Second remboursement identique non imputé | **Corrigé** (= C1) |
| 2 | Quatre yeux comptés par comptes ; Direction cumulant proposer et approuver | **Partiellement corrigé** : la Direction ne propose plus de règle ; lien compte ↔ personne NON FAIT (R-63) |
| 3 | Conflit d'intérêts par e-mail seulement | NON FAIT (registre des liens à concevoir) |
| 4 | Attribution manuelle par une seule personne | NON FAIT (signal ou quatre yeux à décider) |
| 5 | Corrections trop permissives | **Partiel** : type explicite, motif ≥ 20, preuve ≥ 6, consigne sans donnée personnelle ; délai et nouvelle attente : NON FAIT |
| 6 | Validation malgré des signaux | **Corrigé** : gel humain, levée par une autre personne |
| 7 | Signal de vélocité mal placé | NON FAIT (indicateurs à concevoir) |
| 8 | Interrupteur du programme | **Corrigé** : motif obligatoire, confirmation, audit ; quatre yeux : NON FAIT |
| 9 | Règle choisie à la date d'éligibilité | **Corrigé** : règle à la date de figement (test) |
| 10 | Arrêt sûr facultatif | Documenté |
| 11 | Ce qu'un affilié peut déduire | **Corrigé** : aucun solde ni détail sous 5 commissions |
| 12–13 | Données personnelles en texte libre ; dossier sans motif | Consigne affichée ; masquage et motif de dossier : NON FAIT |

### 4.3 Sécurité / IAM (0 bloquant, 1 important, 9 mineurs)

| # | Constat | Traitement |
|---|---|---|
| I-1 | Vidage (TRUNCATE) autorisé par paramètre de session ; rôle applicatif propriétaire | **Corrigé en partie** : vidage limité aux bases `test_*` ; séparation des rôles PostgreSQL : NON FAIT (R-61) |
| M-1 | Énumération par temps de réponse | NON FAIT (traitement différé à prévoir) |
| M-2 | Jeton dans l'URL | NON FAIT (confirmation par bouton POST seulement) |
| M-3 | Défis non invalidés | **Corrigé** (mot de passe, sessions, suspension, révocation) |
| M-4 | Durée absolue ignorée pour les anciennes sessions | **Corrigé** (absence = expirée) |
| M-5 | Plafond par compte × 10 | NON FAIT |
| M-6 | Colonnes décisives modifiables en base | **Corrigé** : déclencheurs d'immuabilité (commission, correction et dossier décidés) |
| M-7 | Programme et arrêt sûr décidés par une personne | Motif et confirmation ; quatre yeux : NON FAIT |
| M-8 | Conflit d'intérêts par e-mail | NON FAIT (= fraude n° 3) |
| M-9 | Erreur 500 et contrôle lourd ouvert à la lecture | **Corrigé** (exception interceptée ; lancement réservé au droit de rapprochement) |
| Note | Ventes sans accès à la page de correction | **Corrigé** (accès pour demander, sans montant) |

### 4.4 Architecture / concurrence / migrations (0 bloquant, 6 importants, 8 mineurs)

| # | Constat | Traitement |
|---|---|---|
| 1 | Clés réduction/reprise réutilisées | **Corrigé** |
| 2 | `FOR UPDATE` sur tables jointes | **Corrigé** (`of=self`, `NO KEY UPDATE`) |
| 3 | Interblocage de corrections croisées | **Corrigé** (comptes des deux affiliés verrouillés d'avance, ordre croissant) |
| 4 | Rapprochement sans instantané | **Corrigé** (REPEATABLE READ, READ ONLY) |
| 5 | N+1, traitement non borné | Dette LOT 06 (R-64) |
| 6 | Reprise sans créance | **Corrigé** (= C2) |
| 7 | Paramètre de session anti-vidage | **Corrigé en partie** (= I-1) |
| 8 | « Même transaction » = transaction englobante | Documenté |
| 9 | Brouillon → retirée, date de retrait modifiable | **Corrigé** (déclencheur ; `approuvee_le` exigée) |
| 10 | `search_path` non fixé | **Corrigé** (toutes les fonctions) |
| 11 | SQL en double | Test d'égalité (`SqlFige`) ; migration de référence |
| 12 | Paramètres lus sans verrou | **Corrigé** (lus dans la transaction, après le verrou) |
| 13 | Ordre des verrous des défis | **Corrigé** (affilié d'abord) |
| 14 | Retour arrière destructeur | Documenté (§3) |

### 4.5 UX / QA / accessibilité (2 bloquants, 13 importants, 8 mineurs)

| # | Constat | Traitement |
|---|---|---|
| 1 | Saisie perdue, erreur globale | **Corrigé** pour les règles (statut 400, erreur par champ, `aria-invalid`) ; autres formulaires : message global conservé |
| 2–4 | Taux pour dix mille, date d'effet, libellé contradictoire | **Corrigés** (pour cent, « heure de Douala », « Calculer sur le montant hors taxes ») |
| 5 | Décisions en un clic | **Corrigé** (confirmation côté serveur) |
| 6–7 | Correction ambiguë ; données personnelles | **Corrigés** (type explicite ; consigne) |
| 8, 10, 11, 12 | « LOT 05 » visible ; code sans durée ; lien manquant ; aide contradictoire | **Corrigés** |
| 9 | Aucun canal réel (bloquant pour un pilote réel) | Message honnête quand aucun canal n'existe ; canal réel : B-20 |
| 13 | Vocabulaire « disponible » | Partiel (« Validé, non retirable (simulé) ») |
| 14 | Suspension invisible pour l'affilié | **Corrigé** |
| 15 | Boutons désactivés | Conservés avec libellé « non disponible » |
| 16 | Jargon WORKSHOP | Partiel (explications du contrôle, « Référence technique ») |
| 17 | Formulaires à 320 px | VÉRIFIÉ sans débordement par le parcours (120 contrôles) |
| 18–19, 21–23 | Contexte des boutons, `required`, case d'arrêt sûr, plafond `fcfa`, « Mois » | **Corrigés** |
| 20 | Bouton compact 40 px, listes tronquées | Mention des 50 versions et des 20 contrôles les plus récents ; après-vente et pagination : NON FAIT |

## 5. Ce qui n'a pas été fait

Tests humains (0), lecteur d'écran réel, navigation clavier complète, zoom 200 %, appareils réels, mesure de terrain,
analyse statique de sécurité et audit de dépendances (outils absents, B-22), audit humain, avis comptable, juridique et
fiscal. Le produit n'est **pas** prêt pour la production.
