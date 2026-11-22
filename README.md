# NÉVARYS

Boutique **NÉVARYS BEAUTY** (web + app iOS/Android) et portail interne **NÉVARYS WORKSHOP**. Lancement B2C au Cameroun : prix en FCFA (XAF), livraison par zone, paiement MTN MoMo et Orange Money.

| Dossier | Contenu | État |
|---|---|---|
| [`CADRAGE-NEVARYS.md`](CADRAGE-NEVARYS.md), [`LIRE-MOI-FABLE.md`](LIRE-MOI-FABLE.md) | Cadrage du lancement et dossier de conception | Référence |
| [`identite/`](identite/) | Logo d’origine, planches, signatures SVG | Fourni + déclinaisons du lot 0 |
| [`design/`](design/) | Lot 0 : [spécification](design/SPEC-CONCEPTION.md), [prototype](design/prototype/), [captures](design/captures/) | Livré |
| `nevarys/`, `core/`, `accounts/`, `operations/`, `storefront/`, `workshop/` | Socle Django : deux interfaces routées par hôte, comptes staff, MFA | Lot 1 |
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

## Architecture du socle

- **Une application, deux interfaces.** [`nevarys/hosts.py`](nevarys/hosts.py) valide l’hôte (ALLOWED_HOSTS), puis choisit l’URLconf : [`urls_beauty.py`](nevarys/urls_beauty.py) ou [`urls_workshop.py`](nevarys/urls_workshop.py). Un hôte inconnu reçoit 400 avant toute route. Les routes staff (`/admin/`, `/comptes/…`, sections WORKSHOP) n’existent que dans l’URLconf WORKSHOP.
- **Sondes.** `/healthz` (le processus répond) et `/readyz` (la base répond à `SELECT 1`, sinon 503) renvoient un texte court, sans version, hôte ni détail d’erreur. Les hôtes de sonde (`NEVARYS_PROBE_HOSTS`, par défaut `localhost` et `127.0.0.1`) ne servent que ces deux URL. Caddy les bloque sur les domaines publics. Elles restent joignables en HTTP sur le réseau privé.
- **Sessions propres à l’hôte.** Aucun attribut `Domain` ; en recette et en production, cookies `__Host-` en `Secure`, `HttpOnly`, `SameSite=Lax`, CSRF sur toutes les écritures, HSTS, redirection HTTPS, CSP stricte (`'self'`, sans script ni style en ligne).
- **Modules.** `core` (routage, sondes, erreurs, en-têtes), `accounts` (utilisateur nominatif par e-mail, rôles, MFA), `operations` (journal d’audit), `storefront` et `workshop` (vues séparées). `catalog`, `inventory`, `orders`, `payments`, `media` et `campaigns` arrivent aux lots suivants.
- **Statiques.** [`static/`](static/) reprend la charte Prune & Or du lot 0 (variables CSS, Inter et Instrument Serif en local). Ils sont collectés pendant la construction de l’image et servis par WhiteNoise avec empreinte et compression. Aucune construction ne se fait sur la VM.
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

`prod.env` contient `DJANGO_SECRET_KEY`, `NEVARYS_BEAUTY_HOST`, `NEVARYS_WORKSHOP_HOST` et `DATABASE_URL` ; il ne doit pas être commité. Le script contrôle les deux hôtes, le refus d’un hôte inattendu, les sondes, l’absence de routes staff sur BEAUTY, la protection de WORKSHOP, les cookies `__Host-` en `Secure`, HSTS et la redirection HTTPS.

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

## Déploiement (modèles, non exécutés)

[`deploy/compose.production.yaml`](deploy/compose.production.yaml) (Caddy, Gunicorn, PostgreSQL 17, limites mémoire pour la VM de 4 Go), [`deploy/Caddyfile`](deploy/Caddyfile) et [`deploy/gunicorn.conf.py`](deploy/gunicorn.conf.py) (2 workers synchrones, journaux sans chaîne de requête) sont prêts. L’image `runtime` s’exécute en utilisateur non privilégié (uid 10001), avec une sonde Docker sur `/healthz`. Toute action sur une VM, les DNS ou un service réel relève d’une instruction distincte.

Le [prototype du lot 0](design/prototype/) s’ouvre avec :

```bash
python3 -m http.server 8000 --directory design/prototype
```
