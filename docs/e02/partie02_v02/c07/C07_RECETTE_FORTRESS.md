# C07 — Recette globale et FORTRESS (E02 partie 02 V02, 2026-12-25)

Commit recetté : `17bca2f95992e4c69ed3b051a455538935c985f3`. Exécution locale, PostgreSQL 17, Chromium sous Linux, données
fictives. Rien n'a été déployé. La relecture est celle du coordinateur : elle n'est pas indépendante.

Depuis C08, deux correctifs postérieurs (`nb.js`, visuel de remplacement mobile) ont suivi : la chaîne a été rejouée sur le
commit final (voir la livraison).

## Verdict

- Aucun échec dans les étapes exécutées localement sur ce commit.
- CI GitHub : **BLOQUÉE**. Les jobs n'ont pas démarré (échec de paiement ou plafond de dépense du compte). Aucune CI verte
  n'est revendiquée.
- Quatre défauts de produit trouvés par la recette et **corrigés**.
- Un point **à valider par le propriétaire** : le rendu de B01 à la première visite.

## Défauts trouvés et corrigés

Chacun a été reproduit (rouge) avant correction, puis revu vert (`rouge_vert/`).

| Défaut | Présent depuis | Preuve avant | Correctif | Preuve après |
|---|---|---|---|---|
| Réseau lent : « + » puis « Commander » avant la réponse perdait les gestes | V01 | `gestes.js` : serveur 1,1 au lieu de 2,2 | `nb.js` : le lien attend la file d'envois | 2,2 ; envoi coupé : 3,2 attendu et obtenu |
| Thème d'étude : deux bascules puis départ immédiat enregistraient le choix inverse | partie 02 (étude seulement, désactivée en production) | « quiet » au lieu de « imperial » | `nv-etude.js` : envoi immédiat, le précédent est annulé | « imperial » ; `quiet.js` conforme 3 fois |
| Réservation et carte cadeau jusqu'à 1 023 px : la navigation basse recouvrait le bouton principal et le pied | V01 | `barres.js` : 4 largeurs sur 5 ; parcours de réservation en échec | `nb.css` : sur ces pages la navigation reste dans le flux | 0 page avec recouvrement ; parcours conforme |
| WORKSHOP jusqu'à 719 px : cellules empilées figées à 44 px, contenu rogné ou chevauchant | V01 | `tables.js` : 88 constats sur 160 pages | `nw.css` : 44 px devient un minimum | 0 constat, 112 tableaux empilés |

Changement de comportement à connaître (premier défaut) : tant qu'un envoi du panier attend, un lien ne part qu'après la
réponse, huit secondes au plus ; après un échec d'envoi, il n'est pas suivi et l'écran montre l'état du serveur.

Défauts des contrôles eux-mêmes, corrigés :

- la mutation « thème accepté sans liste fermée » ne trouvait plus son motif (code déplacé en C03) : recalée, 13/13 ;
- « image : refus sans configuration » réussissait alors que l'image n'existait pas : il exige maintenant le message de refus ;
- la construction de l'image n'avait pas reçu le certificat du proxy local (`--secret id=ca_bundle`) ; la section image a été
  interrompue puis rejouée entière sur le même commit (le script avait été modifié pendant son exécution).

## Résultats sur le commit recetté (`sorties/`)

| Contrôle | Résultat |
|---|---|
| Ruff, format, `check`, migrations à blanc, ShellCheck, Compose, Caddy | conformes |
| Suite Django, base neuve | 1 984 tests, 0 échec, 1 ignoré ; couverture 93 % (23 719 instructions, 1 579 non couvertes) |
| Contrats contre V01 | routes 197 et 290, applications 39, modèles 151, permissions 56, migrations 131, commandes 27 : 0 écart |
| Droits contre V01 | 4 345 réponses WORKSHOP et 780 BEAUTY : 0 différence |
| Requêtes hostiles locales | 2 216 requêtes, 0 erreur serveur, 0 réflexion |
| Mutations | 13 défauts introduits, 13 détectés |
| axe, 24 écrans × 6 largeurs | 144 sur 144 |
| Zones des maquettes | 323/323, toutes à IoU ≥ 0,5 |
| Recouvrements, grands nombres, cibles, paysage, états | conformes (231 indicateurs sans débordement ; 486 actions sans cible sous 44 px) |
| Recette BEAUTY (avec et sans JavaScript, Échap, Ctrl+K, partage, mot de passe, ville et quartier) | 42/42, 59/59, 31/31, 10/10 |
| Mouvement, trois passes ; quiet, trois passes ; thèmes | conformes |
| Polices W02, 600 chargements sans cache | 1 signature, 0 erreur JavaScript (même volume que V01) |
| Budgets, Imperial et Quiet | 24/24 écrans dans tous les budgets |
| Parcours de réservation et invariants de stock ; clés d'accès | conformes ; 0 échec |
| Mobile : types, tests, exports web et Android (Expo), secrets dans les paquets | conformes |
| Mobile : recette navigateur | 39/39 trois fois de suite, puis 39/39 sur le thème cible. **Rectifié en C08** : l’audit joint relevait 2 violations axe (accueil et hors ligne), non lues ici |
| Image de production depuis `git archive` : refus sans configuration, `check --deploy`, migrations, santé, recette HTTP, recette mobile | conformes (8/8 tests mobiles) |
| Paquets Debian et Python de l'image | identiques à l'image de la partie 01 (97 paquets Debian) |
| SBOM | Python 18 et mobile 553 composants, schéma 1.5 valide, deux générations identiques |

Explications :

- Test ignoré : `commissions/tests/test_volumes.py`, mesure de volumes exécutée seulement avec `NEVARYS_VOLUMES`.
- Journal du conteneur : deux traces `DisallowedHost`, provoquées par la recette avec un hôte inconnu (réponses 400) ; aucune 500.
- `pip-audit` : Pillow 13.0.0, CVE déjà suivie (R-113). Bandit : 10 moyennes et 2 basses, comme en V01.
- Debian : 120 vulnérabilités retenues (5 critiques, 27 élevées), résultat identique à la partie 01, aucune sur le paquet source
  d'une bibliothèque chargée (R-120, R-121). Le suivi a été téléchargé le 2026-12-23.
- Secrets : aucune détection nouvelle par rapport à V01 ; une détection ancienne (variable vide de `.env.example`) a changé de ligne.
- Zoom 200 % : trois mesures sur A03, classées faux positifs en C04, inchangées.
- Mots coupés : 13, liste identique à V01 (C04 n'en comptait que 12 sur quatre largeurs au lieu de dix).

## Effet visuel propre de chaque bloc (`sorties/isolation_blocs.txt`)

Sept versions rendues sur la même base, écarts au pixel sur les 24 écrans. Au-delà de 0,1 % :

| Bloc | Écran | Écart | Cause constatée sur les captures |
|---|---|---|---|
| C02 | B01 | 1,37 % | voir ci-dessous |
| C03 | W01 | 0,11 % | heure de Douala affichée |
| C04 | W01 | 0,16 % | séparateurs de la maquette (documenté en C04) |
| C06 | B06, W01 | 0,33 %, 0,12 % | barre du bas décalée d'un pixel ; heure affichée |
| C07 | aucun | ≤ 0,03 % | |

## À VALIDER PAR LE PROPRIÉTAIRE : B01 à la première visite

Le rapport C02 indique qu'aucune page n'avait changé. **C'est inexact pour la première visite de B01.**

- V01 : la face droite de Playfair était en `font-display: optional`. À la première visite elle arrivait trop tard et le logo,
  le titre et les noms de produits restaient dans la police de repli (Cormorant). Playfair apparaissait à la visite suivante.
- V02 (depuis C02) : le sous-ensemble est préchargé, en `swap`. Playfair apparaît dès la première visite.
- Mesuré, huit chargements par cas : V01 à froid Cormorant 8/8, à chaud Playfair 8/8 ; candidat Playfair 8/8 dans les deux cas.
- La première visite du candidat est identique à la deuxième visite de V01 (écart 0,08 %, `sorties/b01_premiere_visite.txt`).
- Effet visible par rapport à la première visite de V01 : titres plus gras, noms de produits tronqués un peu plus tôt.

L'arbitrage P2-01 demandait de soumettre le rendu modifié. Deux choix : garder Playfair dès la première visite (état actuel),
ou remettre `font-display: optional` sur les sous-ensembles droits pour retrouver le comportement V01.

## NON TESTÉ, NON RÉALISÉ, BLOQUÉ

- NON TESTÉ : appareil réel, lecteur d'écran, Firefox, Safari, Windows, macOS ; performance réelle (laboratoire seulement).
- NON RÉALISÉ : construction d'un APK ou d'une application native (export Expo seulement) ; validation humaine.
- BLOQUÉ : CI GitHub (facturation).
- `gestes.js`, `barres.js` et `tables.js` sont rejoués à la main dans la recette ; ils ne sont pas dans la CI.
