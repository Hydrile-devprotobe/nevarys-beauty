# E02 partie 02 V02 — Plan de diff

> Exécution : un bloc à la fois, dans cette session, sans sous-agent (skill superpowers:executing-plans au début de
> chaque bloc). Arrêt et validation explicite du propriétaire après chaque bloc.

**But :** au moins 90/100 sur la grille inchangée, 24/24 écrans dans les budgets, aucune régression.
**Architecture :** corrections ciblées sur la base `551197c` (Django + PostgreSQL, gabarits et CSS par écran,
application Expo). Aucune refonte.
**Spécification :** `docs/e02/partie02_v02/MANDAT.txt` (le mandat prime sur ce plan).

## Contraintes générales

- Budgets par écran : CSS 35 Ko, JS 40 Ko, polices 60 Ko, total 300 Ko (Ko = 1 024 octets transférés), sans `TOLERE`.
- Laboratoire : LCP ≤ 4 000 ms en profil sévère (seuil de P2-PE2), CLS ≤ 0,1, TBT ≤ 200 ms, trois passages.
- Fidélité : zones IoU ≥ 0,5 (`scripts/e02/visuel/ecrans.json`), références jamais modifiées, aucun masque.
- Suite Django sur PostgreSQL 17 : 0 échec, couverture ≥ 92 % (viser ≥ 93 %).
- Aucune migration, dépendance d'exécution, branche, PR, fusion, étiquette, déploiement ni dépense.
- Outil de construction autorisé : fontTools (et son support WOFF2), isolé, versionné, hors `uv.lock`.
- Imperial Nocturne reste le thème servi tant que le propriétaire n'a pas validé la comparaison de C03.
- B01 : seuls changements permis : italique, optimisation, désaturation.

## Cas à ne pas casser (chacun a son test dans le bloc indiqué)

1. Nom de produit ou de personne avec ɛ, ɔ, ŋ, ɓ, ɗ ou autre caractère hors corpus : police de repli, jamais de
   carré vide ni de disparition (C02).
2. Réseau lent : police arrivée tard sans texte invisible ni décalage au-delà de CLS 0,1 (C02, C06).
3. Bascule de thème pendant une saisie : texte, focus, défilement et panier conservés ; dernière intention gagne (C03).
4. Montant 128 589 100 FCFA et texte seul doublé : jamais tronqué (C04).
5. Deux messages mobiles rapprochés : le second n'est jamais effacé par le premier (C05).

## C02 — Typographie (prochain bloc)

Mesure de départ (`baseline/polices_par_ecran.json`) :

| Écrans | Fichiers téléchargés | Ko | À gagner |
|---|---|---|---|
| B01 | Manrope, Playfair droit et italique, Cormorant 400, 400 italique, 500 | 170,8 | 110,8 |
| B02 à B10 | Manrope, Playfair italique (18 caractères affichés sur B02) | 63,1 à 63,3 | 3,3 |
| A01 à A06, W01 à W08 | Manrope, Cormorant 600 | 48,0 à 48,2 | 0 |

- [ ] **1. Outil isolé.** `scripts/e02/polices/requirements.txt` (versions et empreintes épinglées à l'installation,
  licences relevées), environnement hors du dépôt. `pyproject.toml` et `uv.lock` inchangés.
- [ ] **2. Corpus.** `scripts/e02/polices/corpus.py` : latin de base, accents français, œ æ, apostrophes, guillemets,
  tirets, espaces insécables et fines, signe moins, monnaies, plus les textes des gabarits et du catalogue.
- [ ] **3. Génération.** `scripts/e02/polices/generer.py` : sources de `static/fonts/` jamais modifiées, sorties
  `nv-*.woff2`, nom interne et famille CSS renommés pour Playfair (R-131), tables de composition et crénage gardés,
  `static/fonts/EMPREINTES_POLICES.csv`. Deux exécutions donnent les mêmes empreintes.
- [ ] **4. Test d'abord.** `core/tests/test_polices.py` : `test_empreintes_des_sources_et_des_sorties`,
  `test_faces_beauty_sous_60_ko` (somme des fichiers ≤ 61 440 octets), `test_caracteres_des_gabarits_couverts`,
  `test_aucune_famille_reservee_sur_un_sous_ensemble`. Rouges avant l'étape 5.
- [ ] **5. CSS et jetons.** Faces dans `static/css/nevarys.css`, familles dans la source des jetons puis génération de
  `nv-jetons.css`, préchargement dans `templates/includes/tete.html`.
- [ ] **6. Preuves.** Froid, chaud, sans cache, réseau lent ; premier rendu à part ; repli non latin ; W02 peuplé,
  600 chargements ; zones B01 à B10 (120/120) ; budgets 24/24.

**Arrêt pour arbitrage** si B01 reste au-dessus de 60 Ko sans supprimer de face : options chiffrées, aucune police
remplacée, aucune note inventée.

## C03 à C08 (détaillés à l'ouverture de chaque bloc)

| Bloc | Fichiers principaux | Preuve d'acceptation |
|---|---|---|
| C03 Quiet Luxury | `nevarys/settings/`, `core/context_processors.py`, `static/css/nv-quiet.css`, jetons, `mobile/src/theme.tsx` | thème par plateforme réversible ; contrastes AA ; bascules inversées ; captures comparées |
| C04 Ergonomie | `static/css/nw-acces.css` (W01, zone « aides » : 63 px pour 26, IoU 0,412), feuilles A03, A06, W04 (P2-68) | 323/323 zones ; texte seul doublé ; 24 planches ; validation graphique |
| C05 Mouvement | `static/js/nv-mouvement.js`, feuilles concernées, `mobile/src/ui/feedback.tsx` | inventaire des 39 animations et 18 transitions ; trois niveaux ; toast à horloge contrôlée |
| C06 Performance | `scripts/e02/visuel/budgets.js` et test garde-fou | 24/24 sans tolérance ; quatre modes ; dépassement volontaire détecté |
| C07 Recette | recettes existantes | suite, droits, hostile local, mutations, mobile, SBOM, secrets sur le commit livré |
| C08 Livraison | `docs/e02/partie02_v02/` | grilles, manifeste, bundle cloné, ZIP testé, SHA-256 |

## Changements autorisés et interdits

Autorisés : polices, CSS, jetons, réglages de thème locaux et de recette, scripts de contrôle, tests, documentation.
Interdits sans nouvel accord : modèle ou migration, règle métier ou financière, droit ou MFA, dépendance
d'exécution, production réelle, `main`, PR 2, phase K, partie 03, E03.

## Retour arrière

- Un commit par unité, aucun ne réécrit l'historique : `git revert` dans l'ordre inverse.
- Polices : les fichiers d'origine restent en place, annuler le commit CSS les rétablit.
- Thème : la configuration par défaut reste Imperial ; la cible se retire en vidant un réglage.
- Base de données : rien à défaire (aucune migration). Mobile : APK de la V02 de la partie 01.
- Essai du retour arrière en clone isolé en C08, et à la fin de C02 pour les polices.

## Note provisoire et conditions pour 90

Inchangée : **85/100** (aucun changement de produit en C01). 24/24 budgets ajoute 6 points (91). Entre 20 et 23
écrans conformes, 88 seulement : il faudrait alors la validation d'ergonomie du propriétaire (5 points, P2-UX3).
La CI (2 points) et les technologies d'assistance réelles (2 points) restent hors de portée aujourd'hui.
