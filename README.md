# NÉVARYS

Boutique **NÉVARYS BEAUTY** (web + app iOS/Android) et portail interne **NÉVARYS WORKSHOP**. Lancement B2C au Cameroun : prix en FCFA (XAF), livraison par zone, paiement MTN MoMo et Orange Money.

| Dossier | Contenu | État |
|---|---|---|
| [`CADRAGE-NEVARYS.md`](CADRAGE-NEVARYS.md), [`LIRE-MOI-FABLE.md`](LIRE-MOI-FABLE.md) | Cadrage du lancement et dossier de conception | Référence |
| [`identite/`](identite/) | Logo d’origine, planches, signatures SVG | Fourni + déclinaisons du lot 0 |
| [`design/`](design/) | Lot 0 : [spécification](design/SPEC-CONCEPTION.md), [prototype](design/prototype/), [captures](design/captures/) | Livré |
| `nevarys/`, `core/`, `accounts/`, `operations/`, `storefront/`, `workshop/` | Socle Django : deux interfaces routées par hôte, comptes staff, MFA | Lot 1 |
| `catalog/`, `inventory/`, `media/` | Catalogue éditable, stock journalisé, médias privés, boutique BEAUTY et `GET /catalog` | Lot 2 |
| [`mobile/`](mobile/) | Client Expo (démo, catalogue fictif, paiement simulé) | Existant, branchement API au lot 6 |

## Démarrer en local

Prérequis : Docker avec Compose, ou Python 3.13, [uv](https://docs.astral.sh/uv/) et PostgreSQL 17.

```bash
docker compose up --build
```

- BEAUTY : <http://beauty.localhost:8000>
- WORKSHOP : <http://workshop.localhost:8000>
- Courriels locaux (Mailpit) : <http://localhost:8025>

Les navigateurs et `curl` résolvent `*.localhost` vers la machine locale. Le conteneur `web` applique les migrations au démarrage.

Sans Docker pour Django (PostgreSQL local sur le port 5432) :

```bash
uv sync --frozen
```

```bash
cp .env.example .env
```

```bash
uv run python manage.py migrate
```

```bash
uv run python manage.py runserver
```

## Premier compte et MFA

Aucun compte ni mot de passe n’est commité. Le premier compte Direction se crée à la main sur le serveur, avec une saisie masquée :

```bash
docker compose exec web python manage.py nevarys_bootstrap_direction --email prenom.nom@domaine --prenom Prénom --nom Nom
```

La commande refuse de s’exécuter si un compte Direction actif existe. Les comptes suivants se créent dans WORKSHOP › Équipe et journal (administration réservée à la Direction) : e-mail, identité, rôle obligatoire et mot de passe initial à transmettre de vive voix.

1. **Connexion** : e-mail et mot de passe, puis code TOTP. Après 5 échecs pour un même compte et une même adresse IP, la connexion est suspendue 15 minutes (django-axes). Un compte hors équipe obtient le même message qu’un mot de passe faux.
2. **Enrôlement** : possible uniquement pendant 24 h après la création du compte ou une réinitialisation. L’utilisateur scanne le QR code, confirme un code, puis reçoit 10 codes de secours à usage unique, affichés une seule fois.
3. **Toutes les vues staff exigent le second facteur**, administration Django comprise ; le formulaire de connexion de l’administration n’est jamais servi. Il n’existe aucune exception pour un compte de service.
4. **Récupération contrôlée** : en premier recours, un code de secours. Sinon, la Direction réinitialise le second facteur (action d’administration, impossible sur son propre compte) ou l’exploitant exécute :

```bash
docker compose exec web python manage.py nevarys_reinitialiser_mfa --email prenom.nom@domaine --motif "téléphone perdu" --operateur "Nom de l’exploitant"
```

**Passkeys (E02-B)** : la Direction et la Finance présentent une passkey ; un code TOTP seul ne leur ouvre plus WORKSHOP et leur accès se rétablit à deux personnes. Facultatives pour les autres rôles. Voir [la procédure](docs/production/PROCEDURE_PASSKEYS.txt).

La réinitialisation supprime les appareils, ferme les sessions, ouvre une nouvelle fenêtre de 24 h et trace l’événement. Un compte sans second facteur actif et hors fenêtre ne peut rien faire.

### Rôles

Les groupes sont définis dans [`accounts/roles.py`](accounts/roles.py) et resynchronisés après chaque `migrate`, ou avec `manage.py nevarys_synchroniser_roles`. Un compte sans rôle, même superutilisateur, n’accède à aucune opération.

| Permission | Direction | Catalogue et Communication | Logistique |
|---|:---:|:---:|:---:|
| Accéder à WORKSHOP | ✔ | ✔ | ✔ |
| Catalogue, publication, médias, campagnes | ✔ | ✔ | — |
| Modifier les prix | ✔ | — | — |
| Stock, commandes, coordonnées clients, expéditions | ✔ | — | ✔ |
| Rapprocher, rembourser, réglages, équipe et MFA | ✔ | — | — |

Les modules métier arrivent aux lots 2 et 3. Leurs URL existent déjà et appliquent la permission côté serveur : 403 sans le droit.

## Catalogue, stock et médias (lot 2)

Le parcours WORKSHOP suit les étapes de la conception : **rédiger → ajouter les variantes → ajouter les visuels → prévisualiser → publier → consulter depuis BEAUTY**.

```bash
uv run python manage.py nevarys_seed_demo
```

Cette commande charge la collection de démonstration « Rituel Éclat » : 6 fiches publiées, 1 brouillon textile volontairement incomplet, zones Douala et Yaoundé, prix en XAF et stock initial. Elle est idempotente et refusée si `NEVARYS_ENV=production`. Fiches, zones et visuels portent le drapeau « démonstration » et sont étiquetés sur BEAUTY. Une fiche de démonstration n’est pas publiable en production.

- **Modèle** ([`catalog/models.py`](catalog/models.py)) :
  - marché (pays, devise, libellé FCFA, fuseau, opérateurs ; seul `CM` est actif), classes fiscales en points de base, zones livrables (une zone doit être validée par la logistique) ;
  - catégories portant la famille réglementaire, collections ordonnées ;
  - produits à slug stable et statut brouillon, publié ou archivé ; variantes SKU uniques sans tenir compte de la casse et figées après création ; options contenance, taille et couleur ;
  - prix entiers par marché. Un produit n’est vendu que s’il est publié et qu’une variante active a un prix sur le marché actif.
- **Publication** ([`catalog/publication.py`](catalog/publication.py)). Contrôles par famille :
  - cosmétique : fonction, INCI, quantité nette, précautions, dossier fournisseur ;
  - parfum : en plus, format, notes approuvées et autorisation de transport sur une zone livrable ;
  - textile : composition, tailles, guide des mesures.

  Toutes les familles exigent en outre un prix sur le marché actif et un visuel documenté (texte alternatif et droits). Publication, refus, archivage et changements de prix sont journalisés. Une fiche publiée doit rester complète.
- **Droits** : Catalogue et Communication rédige et publie mais ne modifie pas les prix ; la Direction fait tout ; la Logistique gère le stock sans accès au catalogue. Aucun de ces écrans n’expose de donnée client.
- **Stock** ([`inventory/services.py`](inventory/services.py)) : aucune saisie directe. Chaque changement est un mouvement typé et motivé, écrit sous verrou (`SELECT … FOR UPDATE`), avec le stock après mouvement. Les réceptions créent un lot fournisseur (numéro, péremption) ; le lot 3 rattachera les lignes de commande préparées aux lots. Une variante utilisée par un mouvement (et plus tard par une commande) ne peut pas être supprimée : on l’archive.
- **Médias** ([`media/`](media/)) :
  - formats JPEG, PNG et WebP, 10 Mo et 6000 px au plus ;
  - à l’import : décodage puis réencodage, métadonnées retirées, recadrage 4:5, dérivés WebP de 320, 640 et 1200 px ;
  - adaptateur local (`NEVARYS_MEDIA_ROOT`, volume `/data/medias` dans l’image) : rien n’est servi directement ;
  - BEAUTY ne sert un visuel que s’il illustre un produit vendu ou une collection publiée, ce qui garde les brouillons protégés y compris en local ; WORKSHOP le sert à l’équipe catalogue sans cache ;
  - Cloud Storage et l'espace public versionné : voir le lot 4.
- **BEAUTY** :
  - pages : accueil (collection en ouverture), collection, boutique filtrable (catégorie, recherche, disponibilité, tri ; paramètres d’URL, sans JavaScript requis), fiche avec choix de variante, état indisponible et livraison par zone autorisée ;
  - titre et métadescription propres à chaque page ; `noindex` sur les filtres et les variantes ;
  - `robots.txt` exclut panier, commande, suivi et API ; images responsives aux dimensions déclarées.
- **API mobile** : `GET /api/catalog` sur l’hôte BEAUTY respecte le contrat de [`mobile/README.md`](mobile/README.md) : `currency`, `products[].variants[]` avec `amount` entier et `available`, `zones[]`. Elle ajoute des champs facultatifs : `country`, `demo`, `zoneIds` pour les parfums, `delay` et `areas` pour les zones.

## Achat invité Mobile Money (lot 3)

Parcours BEAUTY : **panier → coordonnées → page de paiement hébergée (MTN MoMo ou Orange Money) → retour → suivi privé**. Aucun compte client, aucun PIN collecté. La procédure de recette et l'état des scénarios (simulés ou joués dans le bac à sable) sont dans [`docs/RECETTE-PAIEMENT.md`](docs/RECETTE-PAIEMENT.md).

- **Commande** ([`orders/`](orders/)) :
  - panier en base, rattaché à la session ;
  - à la validation, pays, devise, adresse, SKU, quantités, prix, taxes incluses et frais sont figés ;
  - ville, quartier (liste de la zone livrable) et éligibilité de chaque SKU sont contrôlés ; le repère est facultatif ;
  - téléphone normalisé en E.164 par `phonenumbers` ; e-mail requis pour le reçu ;
  - conditions acceptées horodatées, avec leur version. Les textes de [`Politique`](orders/models.py) restent « provisoires » tant qu'ils ne sont pas validés localement.
- **Réservation** : transaction courte, variantes verrouillées dans l'ordre des clés, `stock_reserve` incrémenté, durée `NEVARYS_RESERVATION_MINUTES`. La réservation est conservée jusqu'à un état terminal impayé, puis convertie en mouvement `vente` au paiement ou libérée.
- **Paiement** ([`payments/`](payments/)) :
  - tentative `NV-XXXXXX-P1` persistée avant tout appel réseau, une seule active par commande ;
  - adaptateurs `simule` (défaut hors production) et `notchpay` (documentation du 22/11/2026) ;
  - statuts normalisés ; en cas de délai dépassé, relecture par référence, une seule relance si le paiement est introuvable, sinon « à vérifier » ;
  - succès tardif et montant incohérent bloquent la préparation et apparaissent dans WORKSHOP.
- **Notifications** : `POST /paiements/notifications/<prestataire>/` sur l'hôte BEAUTY. Signature HMAC vérifiée, déduplication par identifiant d'événement, statut relu par l'API avant toute confirmation. Déstockage, statut et reçu sont écrits dans une seule transaction.
- **Suivi invité** : `/suivi/<jeton>/`, avec un jeton opaque dont seule l'empreinte est stockée. On le retrouve par référence et téléphone (5 essais). Il affiche « en attente » tant que nécessaire et vérifie le statut au retour, après une coupure. Aucune donnée personnelle dans les URL ni la chronologie.
- **Tâches** : le processus `taches` (`manage.py nevarys_taches`, service Compose dédié) fait trois choses, sans Redis ni Celery :
  - envoie la file de messages (`OutboxMessage` dédupliqué, 5 essais au plus) ;
  - vérifie les paiements en attente ;
  - annule les paiements dont la réservation est échue.
- **WORKSHOP** :
  - Commandes : files à préparer, en attente et à vérifier ; préparation, transporteur et livraison ; résolution des anomalies.
  - Remboursements : par API seulement si la capacité est validée, sinon procédure manuelle avec motif et preuve.
  - SAV et retours : un article retourné reste hors stock vendable jusqu'à l'inspection.
  - Rapprochement : encaissé, commissions, versé, remboursé ; import du relevé et export CSV.
- **API mobile** : `POST /api/checkouts` (en-tête `Idempotency-Key`, 201 puis 200 au rejeu, 409 prix ou stock, 422 coordonnées) et `GET /api/checkouts/{id}` (`Authorization: Bearer <token>`), selon [`mobile/README.md`](mobile/README.md).

## Médias et campagnes (lot 4)

Détail, procédure Cloud Storage, invalidation et recette : [`docs/MEDIAS-CAMPAGNES.md`](docs/MEDIAS-CAMPAGNES.md).

- **Médiathèque WORKSHOP** (`/medias/`) :
  - liste paginée avec aperçus, filtres (à documenter, publiés, privés, démonstration) et dépôt ;
  - le fichier est réellement décodé puis réencodé, sans métadonnées. Formats actifs ou animés refusés, une conversion à la fois (verrou PostgreSQL) ;
  - détail : texte alternatif, auteur ou source, droits, fin des droits, usages autorisés ;
  - publication des dérivés et retrait motivé, tracés. Le retrait exceptionnel d'un visuel en ligne est réservé à la Direction.
- **Deux espaces de stockage** :
  - privé : originaux et aperçus, servis seulement sur WORKSHOP ;
  - public : dérivés publiés seulement, sous une clé `derives/<uuid>/<version>/…` non prévisible et versionnée.
  - Adaptateur local en recette. Adaptateur Cloud Storage (`media.stockage.StockageGCS`) obligatoire en production : deux buckets, jeton du compte de service de la VM, aucune clé JSON.
  - BEAUTY sert les dérivés par une route dédiée et cacheable, limitée aux visuels publiés et rattachés à un contenu en ligne.
- **Campagnes d'accueil** (`/campagnes/`) :
  - brouillon, programmation, aperçu privé de l'accueil, publication immédiate, déprogrammation et retrait motivé ;
  - visuel approuvé, titre court, collection ou produit éligible, canal prévu, angle et lien UTM copiable pour une diffusion manuelle ;
  - chevauchements refusés, y compris en concurrence (contrainte d'exclusion PostgreSQL) ;
  - saisie et affichage en Africa/Douala, stockage UTC ;
  - repli sur le contenu permanent à la fin prévue ou si la destination n'est plus éligible ;
  - aucun cache serveur, donc une bascule à l'heure exacte.
- **Tableau de bord** : commandes à préparer, commandes payées (7 jours), SKU en rupture et campagne active, selon le rôle et sans donnée client.
- **Commandes d'exploitation** :
  - `nevarys_medias_orphelins` : rapport par défaut ; suppression seulement d'objets nommés et encore orphelins (`--espace … --supprimer …`) ;
  - `nevarys_medias_rattraper` : publie, une fois après mise à jour, les visuels documentés déjà en ligne.
- La démo (`nevarys_seed_demo`) crée une campagne d'accueil « Rituel Éclat » en cours pendant 14 jours, étiquetée démonstration.

## Application mobile branchée (lot 5)

Le client Expo de [`mobile/`](mobile/) utilise l’API commune : `GET /api/catalog`, `POST /api/checkouts` et `GET /api/checkouts/{id}`. Catalogue, réservations de stock et état du paiement sont ceux du web, et les commandes apparaissent dans WORKSHOP avec le canal « Application mobile ».

Côté serveur, ce lot ajoute :

- `acceptedTerms` est obligatoire (même exigence que la case CGV du web) ;
- le bloc `delivery` (zone, quartier, frais, délai, transporteur) dans le suivi ;
- `featured` dans le catalogue (même ouverture que l’accueil) ;
- un message « revenez dans l’application » sur la page web de retour du prestataire.

Profils EAS, recette, état des essais et soumission aux stores : [`mobile/README.md`](mobile/README.md). La CI vérifie les types et les tests unitaires du client, puis rejoue ses scénarios d’achat contre l’image de production (`npm run test:recette`).

## Architecture du socle

- **Une application, deux interfaces.** [`nevarys/hosts.py`](nevarys/hosts.py) valide l’hôte (ALLOWED_HOSTS), puis choisit l’URLconf : [`urls_beauty.py`](nevarys/urls_beauty.py) ou [`urls_workshop.py`](nevarys/urls_workshop.py). Un hôte inconnu reçoit 400 avant toute route. Les routes staff (`/admin/`, `/comptes/…`, sections WORKSHOP) n’existent que dans l’URLconf WORKSHOP.
- **Sondes.** `/healthz` (le processus répond) et `/readyz` (la base répond à `SELECT 1`, sinon 503) renvoient un texte court, sans version, hôte ni détail d’erreur. Les hôtes de sonde (`NEVARYS_PROBE_HOSTS`, par défaut `localhost` et `127.0.0.1`) ne servent que ces deux URL. Caddy les bloque sur les domaines publics. Elles restent joignables en HTTP sur le réseau privé.
- **Sessions propres à l’hôte.** Aucun attribut `Domain` ; en recette et en production, cookies `__Host-` en `Secure`, `HttpOnly`, `SameSite=Lax`, CSRF sur toutes les écritures, HSTS, redirection HTTPS, CSP stricte (`'self'`, sans script ni style en ligne).
- **Modules.** `core` (routage, sondes, erreurs, en-têtes), `accounts` (utilisateur nominatif par e-mail, rôles, MFA), `operations` (journal d’audit), `storefront` et `workshop` (vues séparées). `catalog`, `inventory`, `media` (lot 2), `orders` et `payments` (lot 3), `campaigns` (lot 4).
- **Statiques.** [`static/`](static/) applique la charte « Imperial Nocturne » (V5, maquettes Stitch : variables CSS `--nx-*`, Manrope et Playfair Display en local, voir [docs/stitch-integration](docs/stitch-integration/README.md)). Ils sont collectés pendant la construction de l’image et servis par WhiteNoise avec empreinte et compression. Aucune construction ne se fait sur la VM.
- **Dates** stockées en UTC, affichées dans le fuseau `Africa/Douala`. Chaînes en `gettext` (français, anglais préparé). Produire les catalogues de traduction demande `gettext` sur le poste : `manage.py makemessages -l en`.

## Configuration par environnement

| Module | Usage | Particularités |
|---|---|---|
| `nevarys.settings.local` | Développement | DEBUG, `beauty.localhost` et `workshop.localhost`, mail console ou Mailpit |
| `nevarys.settings.test` | Tests et CI | PostgreSQL obligatoire, hachage rapide, mail en mémoire |
| `nevarys.settings.production` | Production **et** recette (`NEVARYS_ENV=recette`) | Démarrage refusé si un élément requis manque ou est invalide (voir ci-dessous) ; HTTPS derrière Caddy |
| `nevarys.settings.build` | Construction de l’image | Collecte des statiques sans secret ni base |

Les variables sont décrites dans [`.env.example`](.env.example). Les secrets restent hors dépôt (`.env` local ignoré, gestionnaire de secrets en recette et en production). En production, le démarrage échoue dans les cas suivants :

- clé Django absente ou de moins de 50 caractères ;
- hôte manquant, `localhost`, `example.*`, adresse IP ou port ;
- hôtes BEAUTY et WORKSHOP identiques ;
- hôte de sonde public ;
- base incomplète.

Le message cite les noms des variables, jamais leurs valeurs. La recette utilise les mêmes réglages que la production, avec ses propres hôtes, sa propre base et ses clés de test, une fois disponibles.

## Vérifier

```bash
uv run python manage.py test --settings=nevarys.settings.test
```

```bash
uv run ruff check . && uv run ruff format --check .
```

```bash
uv run python manage.py makemigrations --check --dry-run
```

Recette HTTP de l’accès local (serveur lancé) :

```bash
python3 scripts/verifier_http.py
```

Avec les données de démonstration, ajouter `--catalogue` : le script vérifie alors le contrat `GET /catalog`, la collection, une fiche publiée, le brouillon invisible et la famille masquée. `--campagnes` contrôle l'accueil piloté par la campagne de démonstration, son visuel versionné et la protection des écrans WORKSHOP. `--achat` contrôle le panier, le suivi, le refus d'un jeton inconnu, l'exigence d'`Idempotency-Key`, le refus d'une notification non signée et la protection des commandes WORKSHOP, sans créer de paiement.

Accès de production vérifié indépendamment, sur l’image réelle :

```bash
docker build --target runtime -t nevarys:local .
```

```bash
docker run --rm --network host --env-file prod.env nevarys:local python manage.py migrate --noinput
```

```bash
docker run -d --name nevarys-prod --network host --env-file prod.env nevarys:local
```

```bash
python3 scripts/verifier_http.py --production --beauty <hôte BEAUTY de prod.env> --workshop <hôte WORKSHOP de prod.env>
```

`prod.env` contient `DJANGO_SECRET_KEY`, `NEVARYS_CLE_LIMITES` (32 caractères au moins, différente de la précédente), `NEVARYS_BEAUTY_HOST`, `NEVARYS_WORKSHOP_HOST`, `DATABASE_URL` et, sans proxy devant Gunicorn, `NEVARYS_PROXY_COUNT=0` ; il ne doit pas être commité. Le script contrôle les deux hôtes, le refus d’un hôte inattendu, les sondes, l’absence de routes staff sur BEAUTY, la protection de WORKSHOP, les cookies `__Host-` en `Secure`, HSTS et la redirection HTTPS.

La [CI](.github/workflows/ci.yml) exécute sur PostgreSQL 17 :

- lint, `check`, migrations à jour et applicables ;
- tests avec une couverture minimale de 85 % ;
- construction de l’image et refus du démarrage sans configuration ;
- `check --deploy`, Gunicorn, puis la recette HTTP de production.

Aucune image n’est publiée.

## Conventions de migrations

1. Une migration par changement de modèle, nommée : `manage.py makemigrations <app> --name ajoute_variante_sku`.
2. Ne jamais modifier une migration appliquée ailleurs qu’en local ; corriger par une nouvelle migration.
3. Les migrations de données sont réversibles (`RunPython(avant, arriere)`) et n’importent pas les modèles directement (`apps.get_model`).
4. Changements destructifs en deux temps : déployer le code compatible, puis supprimer la colonne dans une version suivante.
5. En production, les migrations s’exécutent une fois, avant le basculement : `docker compose run --rm web python manage.py migrate --noinput`, précédé d’une sauvegarde si la migration est à risque.
6. La CI échoue si un modèle change sans migration (`makemigrations --check`).

## Déploiement et exploitation (lot 6)

Mode opératoire complet : [`RUNBOOK.md`](RUNBOOK.md). Déploiement de la recette sur la VM par GitHub Actions et APK Android : [`docs/DEPLOIEMENT-VM.md`](docs/DEPLOIEMENT-VM.md). Résultats de recette : [`docs/RECETTE-EXPLOITATION.md`](docs/RECETTE-EXPLOITATION.md).

- **Pile de production** ([`deploy/compose.prod.yml`](deploy/compose.prod.yml)) : Caddy, Gunicorn (2 workers), processus de tâches et PostgreSQL 17.
  - Réseaux privés ; seul Caddy publie 80 et 443.
  - Conteneurs en lecture seule ; limites mémoire et CPU pour la VM de 4 Go ; journaux bornés ; healthchecks.
- **Caddy paramétrable** ([`deploy/Caddyfile`](deploy/Caddyfile)) : TLS ACME ou `internal`, sondes et métriques bloquées côté public, maintenance et pages 502/503/504 en français.
- **Scripts** ([`deploy/scripts/`](deploy/scripts/)) :
  - installation de la VM ;
  - release par digest, avec retour automatique ;
  - retour arrière selon le schéma ;
  - sauvegarde hors VM et alerte d'âge ;
  - restauration isolée chronométrée ;
  - état de la VM.

  Les timers systemd sont dans [`deploy/systemd/`](deploy/systemd/).
- **Publication** ([`.github/workflows/publication.yml`](.github/workflows/publication.yml)) : CI complète, puis image publiée dans Artifact Registry par Workload Identity Federation (aucune clé durable) ; le digest figure dans la fiche de release.
- **Charge** ([`scripts/charge.py`](scripts/charge.py)) : 20 consultations simultanées et dernier SKU en concurrence, depuis une autre machine.


Le [prototype du lot 0](design/prototype/) s’ouvre avec :

```bash
python3 -m http.server 8000 --directory design/prototype
```
