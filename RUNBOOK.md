# RUNBOOK — exploitation de NÉVARYS

Mode opératoire de la VM GCP (2 vCPU, 4 Go de RAM, 30 Go de disque) qui sert NÉVARYS BEAUTY et NÉVARYS WORKSHOP. Toute action sur la vraie VM, le DNS, un compte de paiement réel ou un envoi externe relève d'une instruction distincte du propriétaire. Ce document décrit les commandes à exécuter ce jour-là. Les mesures portées ici viennent de la recette locale du 22 novembre 2026 (§ 13).

## 1. Vue d'ensemble

```
Internet ──80/443──▶ Caddy ──bordure──▶ Gunicorn (2 workers) ──donnees (interne)──▶ PostgreSQL 17
                        │                     │      tâches (1 processus) ──┘
                        │                     └──sortie──▶ Notch Pay, e-mail, Cloud Storage
                        └─ pages 502/503/504 et maintenance en français
```

| Élément | Fichier | Rôle |
|---|---|---|
| Compose de production | [`deploy/compose.prod.yml`](deploy/compose.prod.yml) | Caddy, web, tâches et base. Réseaux privés, conteneurs en lecture seule, limites mémoire et CPU, journaux bornés (5 × 10 Mo par service), healthchecks, redémarrage automatique |
| Proxy HTTPS | [`deploy/Caddyfile`](deploy/Caddyfile), [`deploy/caddy/`](deploy/caddy/) | TLS automatique (ou `internal` en recette). Bloque `/healthz`, `/readyz` et `/metriques` côté public. Mode maintenance. Pages d'erreur en français |
| Gunicorn | [`deploy/gunicorn.conf.py`](deploy/gunicorn.conf.py) | 2 workers synchrones, délai de 30 s, recyclage toutes les 1 000 requêtes. Journal d'accès sans chaîne de requête et avec jetons de suivi masqués |
| Configuration | [`deploy/.env.example`](deploy/.env.example), [`deploy/web.env.example`](deploy/web.env.example), [`deploy/db.env.example`](deploy/db.env.example) | Modèles de `/etc/nevarys/{compose,web,db}.env` (root, 0600, hors dépôt) |
| Scripts | [`deploy/scripts/`](deploy/scripts/) | `installer-vm`, `deployer`, `retour-arriere`, `maintenance`, `sauvegarder`, `verifier-sauvegarde`, `restaurer`, `etat-vm` |
| Timers | [`deploy/systemd/`](deploy/systemd/) | Export quotidien à 02:15 (heure de Douala), contrôle horaire de l'âge de la sauvegarde, contrôle de l'état toutes les 5 min, alerte sur échec |
| CI et publication | [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`.github/workflows/publication.yml`](.github/workflows/publication.yml) | Tests PostgreSQL, image, recette HTTP et mobile, puis publication par digest dans Artifact Registry |
| Charge | [`scripts/charge.py`](scripts/charge.py) | Consultations simultanées et dernier SKU en concurrence, depuis une autre machine |

Budget mémoire (cadrage § 5) : Caddy 150 Mio, web 850 Mio, tâches 350 Mio, PostgreSQL 900 Mio (`shared_buffers` 256 Mo, 30 connexions), soit 2,25 Gio de plafond. En recette, la consommation réelle est d'environ 260 Mio au repos et sous 20 consultations simultanées (§ 13).

Délais des appels externes :

- Notch Pay et Cloud Storage : 10 s ;
- SMTP : 10 s ;
- connexion PostgreSQL : 5 s ; requête : 30 s (`statement_timeout`) ;
- Caddy vers Gunicorn : 3 s de connexion, 35 s de réponse ;
- Gunicorn : 30 s par requête.

Statiques : WhiteNoise sert les fichiers collectés dans l'image. Leurs noms contiennent une empreinte, d'où `Cache-Control: max-age=31536000, immutable`. Caddy compresse. Aucune construction ne se fait sur la VM.

## 2. Dépendances Google Cloud

Ressources à créer une fois, dans le projet GCP de NÉVARYS. La région est à arrêter avec le juriste (§ 4) ; les commandes ci-dessous supposent `europe-west1`.

| Ressource | Paramètres | Commande indicative |
|---|---|---|
| APIs | Compute, Artifact Registry, Storage, IAM Credentials, Logging, Monitoring | `gcloud services enable compute.googleapis.com artifactregistry.googleapis.com storage.googleapis.com iamcredentials.googleapis.com logging.googleapis.com monitoring.googleapis.com` |
| Compte de service de la VM | `nevarys-vm@…` : `artifactregistry.reader` sur le dépôt ; `storage.objectAdmin` sur les deux buckets médias ; `storage.objectCreator` + `storage.objectViewer` sur le bucket de sauvegardes (**sans droit de suppression**) ; `logging.logWriter` et `monitoring.metricWriter` | `gcloud iam service-accounts create nevarys-vm` puis `gcloud storage buckets add-iam-policy-binding …` |
| VM | `e2-medium` (2 vCPU, 4 Go), Debian 12, disque `pd-balanced` de 30 Go, Shielded VM, aucune clé SSH de projet, étendue `cloud-platform` avec le compte ci-dessus | `gcloud compute instances create nevarys-prod --machine-type=e2-medium --image-family=debian-12 --image-project=debian-cloud --boot-disk-size=30GB --service-account=nevarys-vm@… --scopes=cloud-platform --shielded-secure-boot --tags=nevarys-web` |
| IP externe | IP statique réservée, attachée à la VM | `gcloud compute addresses create nevarys-ip --region=europe-west1` |
| Pare-feu | 80 et 443 ouverts à tous (tag `nevarys-web`). SSH (22) seulement depuis IAP `35.235.240.0/20`. Rien d'autre | `gcloud compute firewall-rules create nevarys-web --allow=tcp:80,tcp:443,udp:443 --target-tags=nevarys-web` ; `… nevarys-iap --allow=tcp:22 --source-ranges=35.235.240.0/20` |
| Accès administrateur | SSH par IAP et OS Login, comptes nominatifs, `roles/iap.tunnelResourceAccessor` | `gcloud compute ssh nevarys-prod --tunnel-through-iap` |
| DNS | `A boutique.<domaine>` et `A atelier.<domaine>` vers l'IP réservée ; CAA `letsencrypt.org` | chez le registraire, instruction distincte |
| TLS | Let's Encrypt par Caddy (défi HTTP-01 : le port 80 doit rester ouvert). Le volume `caddy_data` conserve certificats et clés | automatique |
| Artifact Registry | Dépôt Docker `nevarys`, même région. Nettoyage des images non étiquetées de plus de 90 jours, en conservant les 10 dernières | `gcloud artifacts repositories create nevarys --repository-format=docker --location=europe-west1` |
| Identité de la CI | Pool Workload Identity Federation `github`, fournisseur OIDC limité à `repository == "<org>/nevarys-beauty"` et `ref` tag `v*`. Compte `publication-ci@…` avec `artifactregistry.writer` sur le dépôt. **Aucune clé JSON** | voir [la documentation de google-github-actions/auth](https://github.com/google-github-actions/auth#workload-identity-federation-through-a-service-account) |
| Bucket médias privés | `<projet>-nevarys-medias-prives` : accès uniforme, prévention de l'accès public, gestion des versions (30 jours pour les versions non courantes) | `gcloud storage buckets create gs://… --uniform-bucket-level-access --public-access-prevention` |
| Bucket médias publiés | `<projet>-nevarys-medias-publies` : mêmes réglages (servi par la route Django, pas en lecture publique) | idem |
| Bucket sauvegardes | `<projet>-nevarys-sauvegardes` : autre bucket, cycle de vie « suppression après 14 jours », règle de conservation de 13 jours (impossible d'effacer plus tôt), classe Standard | `gcloud storage buckets update gs://… --lifecycle-file=cycle.json --retention-period=13d` |
| Supervision | Ops Agent sur la VM (journal système et métriques mémoire, disque et CPU) ; métrique basée sur les journaux « nevarys-alerte » avec règle d'alerte ; vérification de disponibilité HTTPS sur les deux hôtes ; alerte de budget | `curl -sSO https://dl.google.com/cloudagents/add-google-cloud-ops-agent-repo.sh && sudo bash add-google-cloud-ops-agent-repo.sh --also-install` |
| Secrets | Valeurs de `web.env` et `db.env` conservées dans Secret Manager (copie de secours), recopiées sur la VM à l'installation | `gcloud secrets create nevarys-web-env --data-file=…` |

Fichier `cycle.json` du bucket de sauvegardes :

```json
{"rule": [{"action": {"type": "Delete"}, "condition": {"age": 14}}]}
```

### Vérifications avant la recette et avant l'ouverture

- **Mobile Money.** Recette : `NEVARYS_ENV=recette`, adaptateur `simule` ou clés `pk_test_`, `sk_test_` et `hsk_test_` (la configuration refuse une clé réelle). Production : clés réelles (la configuration refuse une clé de test et l'adaptateur simulé).
  - URL de retour envoyée à Notch Pay : `https://<hôte BEAUTY>/commande/retour/`.
  - Webhook à déclarer : `https://<hôte BEAUTY>/paiements/notifications/notchpay/`, signé HMAC SHA-256 avec la clé de hachage.
  - Vérifier un paiement, un refus et un rapprochement par opérateur ([`docs/RECETTE-PAIEMENT.md`](docs/RECETTE-PAIEMENT.md)).
- **E-mail transactionnel.** Fournisseur SMTP retenu ; enregistrements SPF (`include:` du fournisseur), DKIM (clé publiée) et DMARC (`p=quarantine`, rapport `rua`) sur le domaine expéditeur. Envoi test vers une boîte interne.
- **Stockage.** Avec le compte de la VM : écrire et lire dans les buckets médias ; écrire dans le bucket de sauvegardes ; vérifier que la suppression y est refusée : `gcloud storage rm gs://<sauvegardes>/postgres/x` doit échouer (`403`).
- **CI.** Une publication `workflow_dispatch` produit un digest ; `docker pull <image>@sha256:…` fonctionne depuis la VM.

## 3. Installation initiale (instruction distincte)

1. Créer les ressources du § 2.
2. Sur la VM : `git clone` du dépôt (ou copie de la release), puis `sudo deploy/scripts/installer-vm.sh europe-west1-docker.pkg.dev`. Le script installe Docker et Compose, Google Cloud CLI, des journaux bornés, 1 Gio d'échange, `/etc/nevarys` (0700) et les timers.
3. Renseigner `/etc/nevarys/compose.env`, `web.env` et `db.env` à partir des modèles : secrets réels, buckets, hôtes, `NEVARYS_TLS=<e-mail d'exploitation>`.
   **Image Caddy** (`deploy/caddy-image` : Caddy recompilé, sans distribution). Le déploiement ne construit jamais sur la VM (`--no-build`) et échoue si l'image manque. Avant la production : la publier par digest et renseigner `CADDY_IMAGE` dans `compose.env` (**étape de publication non faite**). En recette seulement : `docker build -t localhost/nevarys-caddy:2.11.9-n1 deploy/caddy-image`. Retour arrière : remettre le `CADDY_IMAGE` précédent, puis relancer le déploiement.
4. Première release : `sudo NEVARYS_CONTROLE_CATALOGUE=0 /opt/nevarys/deploy/scripts/deployer.sh <image>@sha256:<digest>`. Le catalogue répond 503 tant que le marché CM n'est pas configuré.
5. Créer le compte Direction : `docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env run --rm web python manage.py nevarys_bootstrap_direction`. Configurer ensuite le marché, les zones validées et le catalogue dans WORKSHOP.
6. Vérifier : `sudo /opt/nevarys/deploy/scripts/etat-vm.sh`, première sauvegarde manuelle (`sauvegarder.sh`), restauration isolée (§ 9).

## 4. Résidence des données et sous-traitants

À compléter et à faire valider avant tout chargement de données réelles. La loi camerounaise n° 2024/017 prévoit des formalités préalables au traitement et une autorisation préalable au transfert vers un État étranger, selon les conditions du texte.

| Donnée | Où elle réside | Région | Statut |
|---|---|---|---|
| Commandes, coordonnées de livraison, SAV, journal d'audit | PostgreSQL, disque de la VM | région de la VM (`europe-west1` par défaut) | à valider |
| Sauvegardes quotidiennes (14 jours) | bucket de sauvegardes | même région | à valider |
| Visuels et médias (aucune donnée client) | buckets médias | même région | — |
| Journaux applicatifs (sans corps de requête, jetons masqués) et métriques | disque de la VM (json-file), Cloud Logging et Monitoring | bucket de journaux `_Default` (à régionaliser) | à valider |
| Images de l'application (code, aucune donnée client) | Artifact Registry | même région | — |
| Paiements (téléphone, montant, référence) | Notch Pay et ses partenaires opérateurs | à demander au prestataire | à valider (contrat, sous-traitance) |
| E-mails transactionnels (e-mail, contenu du reçu) | fournisseur SMTP retenu | à choisir | à valider |
| Code source | GitHub | États-Unis | aucune donnée client |
| Builds mobiles | Expo / EAS, App Store Connect, Google Play | États-Unis | aucune donnée client |

## 5. Release

Toute image est publiée par la CI (`publication.yml` : tests verts obligatoires) et déployée **par digest**.

1. **Classer le changement de schéma** à partir de la sortie `migrate --plan` (affichée et archivée dans `/etc/nevarys/releases/plan-*.txt`) :
   - *additif ou compatible* (nouvelle table, colonne nullable ou avec valeur par défaut, index) : l'ancien code tourne sur le nouveau schéma ; retour arrière immédiat possible ;
   - *incompatible* (suppression ou renommage de colonne, contrainte plus stricte, migration de données) : se fait en deux releases. D'abord le code compatible avec les deux schémas, puis la suppression dans une release suivante. Sinon, maintenance et sauvegarde obligatoires.
2. **Annoncer la fenêtre** si la release est incompatible : heure creuse, pas de campagne en cours.
3. **Déployer** :

   ```bash
   sudo /opt/nevarys/deploy/scripts/deployer.sh <image>@sha256:<digest> --sauvegarde
   ```

   Ajouter `--maintenance` pour un changement incompatible. Le script :
   - lit le plan avec la nouvelle image ;
   - sauvegarde (option) et active la maintenance (option ; le public voit la page 503 et les contrôles du script passent avec l'en-tête secret `NEVARYS_JETON_CONTROLE`) ;
   - applique `migrate` une seule fois ;
   - bascule web et tâches, attend les healthchecks, contrôle les deux hôtes en HTTPS ;
   - en cas d'échec, revient automatiquement au digest précédent ;
   - sinon, enregistre `courante`, `precedente` et `historique` dans `/etc/nevarys/releases/`.
4. **Après la release** : `etat-vm.sh`, achat simulé en recette ou contrôle fonctionnel en production, lecture des journaux pendant 15 min.

## 6. Retour arrière

```bash
sudo /opt/nevarys/deploy/scripts/retour-arriere.sh          # vers le digest précédent
sudo /opt/nevarys/deploy/scripts/retour-arriere.sh <image@sha256:…>
```

Le script compare les migrations appliquées en base à celles connues de l'image cible.

| Cas | Effet | Décision |
|---|---|---|
| Aucune migration inconnue (release sans migration, ou migrations déjà défaites) | bascule immédiate, aucune donnée touchée | exploitant |
| Migrations additives inconnues de l'image cible | **refus** | Préférer une correction en avant (nouvelle release). À défaut : maintenance, `migrate <app> <migration précédente>` avec la *nouvelle* image si les migrations sont réversibles, puis retour arrière |
| Migration incompatible ou de données | **refus** | Correction en avant, ou restauration de la sauvegarde prise par `--sauvegarde` juste avant la release (§ 9). Les écritures intervenues depuis sont perdues : **décision du propriétaire**, suivie de la reprise des paiements (§ 10) |

## 7. Supervision quotidienne

- `sudo /opt/nevarys/deploy/scripts/etat-vm.sh` : mémoire (alerte sous 512 Mio disponibles), disque (alerte à 75 %, escalade à 85 %), conteneurs, image, dernière sauvegarde, métriques.
- WORKSHOP, tableau de bord : commandes à préparer, paiements « à vérifier », ruptures.
- Rapprochement des paiements en attente et des versements : au moins chaque jour (WORKSHOP › Rapprochement).

## 8. Sauvegardes

- **Quand** : timer `nevarys-sauvegarde` chaque jour à 02:15 (heure de Douala), et avant chaque release à risque (`--sauvegarde`).
- **Quoi** : `pg_dump` au format personnalisé, compressé et cohérent (instantané MVCC, sans arrêt), accompagné d'un manifeste JSON : taille, SHA-256, image, dernière migration, durée.
- **Où** : `NEVARYS_SAUVEGARDE_DESTINATION`, bucket distinct. Rétention de 14 jours (cycle de vie) ; le compte de la VM ne peut pas supprimer. Copie locale de 2 jours au plus.
- **Alerte** : `nevarys-verif-sauvegarde` vérifie chaque heure l'âge de la dernière sauvegarde dans le bucket. Au-delà de 26 h, le service échoue, `nevarys-alerte@` écrit une ligne `user.crit` « nevarys-alerte », et la règle de journaux Cloud Monitoring prévient l'astreinte.
- **Chiffrement (facultatif en recette)** : `NEVARYS_SAUVEGARDE_CLE_GPG=<chemin d'une clé PUBLIQUE>` dans `compose.env`. Les exports et les journaux quittent la VM chiffrés (`.gpg`). Avec `NEVARYS_CHIFFREMENT_REQUIS=1`, rien ne part en clair : sans clé, le script échoue et efface son export. La clé **privée** ne va jamais sur la VM ni dans le dépôt ; garde, rotation et destruction : `docs/e02/partie03_v02/C05_REPRISE.md` (proposition à valider). Sans clé privée, une sauvegarde chiffrée est perdue : tester le déchiffrement à chaque exercice.
- **Médias** : avec l'adaptateur local (recette), `sauvegarder.sh` exporte aussi les volumes `medias` et `medias_public` (`nevarys-medias-*`, chiffrés comme le reste, avec manifeste). En production ils sont dans Cloud Storage (versions) : non couverts par ces scripts.
- **Hors périmètre** : secrets (Secret Manager) ; certificats (réémis automatiquement si le volume est perdu).

### Archivage des journaux PostgreSQL (restauration à un instant) — désactivé par défaut

Sans lui, la perte maximale est de **24 h**. Avec lui, elle est de **10 min** par construction (journal clos au plus tard après 5 min, expédition toutes les 5 min), hors durée de copie. Activation, en maintenance (la base redémarre) :

```bash
sudo /opt/nevarys/deploy/scripts/archivage-wal.sh activer
```

```bash
sudo /opt/nevarys/deploy/scripts/sauvegarder-base.sh
```

```bash
sudo systemctl enable --now nevarys-wal.timer nevarys-base.timer
```

Ensuite, ajouter `NEVARYS_ARCHIVAGE_REQUIS=1` dans `compose.env` : un archivage désactivé par la suite devient un échec (`expedier-wal.sh`) et une alerte (`etat-vm.sh`), au lieu d'un silence.

Contrôle : `archivage-wal.sh etat`. La restauration refuse un journal corrompu ou un trou dans la suite des journaux, que PostgreSQL prendrait sinon pour la fin des archives. Exercice des pannes : `scripts/e02/exercice_journaux.sh <image>`. Retour arrière : `systemctl disable --now nevarys-wal.timer nevarys-base.timer` puis `archivage-wal.sh desactiver`. Les journaux copiés (`<destination>/wal`) et les sauvegardes de base (`nevarys-base-*`) suivent la règle de cycle de vie du bucket : **durée à arbitrer**, au moins 28 jours pour les bases et les journaux qui les suivent.

**Non fait** : la copie isolée et immuable (verrou de rétention, projet et identités séparés) demande l'infrastructure réelle.

## 9. Restauration

### Test régulier, chaque mois et après tout changement de schéma important

```bash
sudo /opt/nevarys/deploy/scripts/restaurer.sh gs://<sauvegardes>/postgres/nevarys-AAAAMMJJTHHMMSSZ.dump
```

Le script crée une base neuve, nommée `nevarys-restauration-<horodatage>`, sur un réseau Docker interne sans accès extérieur. Il vérifie l'empreinte, restaure, contrôle les migrations avec l'image courante et affiche les comptages : commandes, dernière commande, tentatives non terminées, stock réservé, journal d'audit. **Aucun processus de tâches** n'est lancé : ni e-mail ni appel au prestataire ne peut partir. L'environnement reste en place pour inspection ; le script affiche ensuite les commandes d'effacement.

### Sinistre (VM perdue ou base corrompue)

Objectifs : **reprise en 4 h** ; **perte de données de 15 min au plus** si l'archivage des journaux est activé (§ 8), **24 h** sinon. Ces objectifs sont vérifiés en laboratoire (§ 13 et `scripts/e02/exercice_restauration.sh`), pas sur l'infrastructure réelle.

Export chiffré : présenter la clé privée à `restaurer.sh` avec `NEVARYS_SAUVEGARDE_GNUPGHOME=<dossier gpg temporaire>`, puis effacer ce dossier. L'application à la base se fait sans fichier en clair sur le disque : `gpg --decrypt nevarys-….dump.gpg | docker compose … exec -T db sh -c 'pg_restore …'`.

1. **0 h 00** : déclarer l'incident, désigner le responsable. Si le site répond encore : `maintenance.sh on`.
2. **0 h 15** : si la VM est perdue, recréer la VM (§ 2, commandes prêtes), puis `installer-vm.sh` et les fichiers `/etc/nevarys/*.env` depuis Secret Manager. Prévoir environ 30 min.
3. **0 h 45** : déployer l'image courante (`/etc/nevarys/releases/courante`, ou le dernier digest publié) **sans ouvrir** : `maintenance.sh on`, puis `deployer.sh <digest>`. Arrêter tâches et web : `docker compose … stop web taches`.
4. **1 h 00** : valider l'export avec `restaurer.sh` (environnement isolé), puis l'appliquer à la base de production :

   ```bash
   docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env exec -T db \
     sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges' < nevarys-….dump
   ```

5. **1 h 15** : reprise des événements et rapprochement (§ 10), **site toujours en maintenance**.
6. **Avant 4 h 00** : démarrer web et tâches, contrôles fonctionnels, `maintenance.sh off`, information des clients concernés.

Les mesures en recette sont au § 13. Avec un export quotidien seul, la perte maximale est de 24 h par construction ; un export manuel avant chaque release la réduit pour les releases.

### Restauration à un instant (archivage activé)

À utiliser quand la base a été détruite ou altérée après le dernier export. Récupérer la dernière sauvegarde de base **antérieure** à l'instant visé et le dossier `wal/`, puis :

```bash
sudo -E /opt/nevarys/deploy/scripts/restaurer-instant.sh ./nevarys-base-….tar.gz.gpg ./wal "AAAA-MM-JJ HH:MM:SS+00"
```

Sans instant, tous les journaux disponibles sont rejoués. La base obtenue est isolée (`nevarys-instant-<horodatage>`) : la contrôler (`manage.py nevarys_controle_invariants` depuis un conteneur sur son réseau), l'exporter (`docker exec nevarys-instant-…-db pg_dump -U nevarys -Fc nevarys`), puis l'appliquer comme à l'étape 4. Ensuite, refaire une sauvegarde de base.

### Médias (adaptateur local seulement)

Depuis l'export de la même nuit (`nevarys-medias-…`), après contrôle de l'empreinte avec son manifeste :

```bash
gpg --decrypt nevarys-medias-….tar.gz.gpg | docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env run --rm --no-deps -T web tar -C /data -xzf -
```

Les fichiers ajoutés après l'export sont perdus (jusqu'à 24 h) : la restauration à un instant ne couvre que la base.

## 10. Reprise des événements et rapprochement avant réouverture

Après une restauration, la base ignore tout ce qui s'est passé entre l'heure de l'export (`horodatage` du manifeste) et l'incident. Les étapes suivantes se font avant de lever la maintenance, Direction présente.

1. **Exporter les transactions du prestataire** depuis l'heure de l'export : tableau de bord Notch Pay, export CSV des paiements et des versements.
2. **Rejouer les notifications** de la période depuis le tableau de bord du prestataire. Le webhook est idempotent (déduplication par identifiant d'événement) et relit le statut par l'API : un rejeu ne déstocke ni ne confirme deux fois.
3. **Rapprocher les références** :
   - transactions dont la référence marchande `NV-XXXXXX-Pn` **existe** en base : **après le contrôle de la file de messages (étape 6)**, `manage.py nevarys_taches --une-fois` relit chaque statut auprès du prestataire et met à jour commande et stock ;
   - transactions **payées dont la commande n'existe plus** (créée après l'export) : anomalie à traiter une par une. Recontacter le client (téléphone et e-mail figurent chez le prestataire), puis soit recréer la commande dans WORKSHOP avec le paiement rapproché, soit rembourser selon la procédure validée. Tracer le motif et la preuve ;
   - commandes **en attente** en base mais absentes ou échouées chez le prestataire : elles expireront au rapprochement suivant, et la réservation sera libérée.
4. **Importer les versements** de la période (WORKSHOP › Rapprochement › Importer) et vérifier que l'encaissé, les commissions et le versé correspondent au relevé.
5. **Contrôler le stock** : réservations actives correspondant à des commandes en attente, aucune variante avec un réservé supérieur au physique.
6. **Contrôler la file de messages avant tout passage de tâches, y compris celui de l'étape 3** : un message resté « en attente » dans l'export a pu être envoyé entre l'export et l'incident. Comparer la liste des messages en attente avec le journal d'envoi du fournisseur. Marquer « envoyé » ceux déjà partis pour éviter un doublon :

   ```bash
   docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env run --rm web \
     python manage.py shell -c "from operations.models import OutboxMessage as M; [print(m.pk, m.type, m.cle_dedup, m.cree_le) for m in M.objects.filter(statut='en_attente')]"
   ```

   ```bash
   docker compose … run --rm web python manage.py shell -c "from operations.models import OutboxMessage as M; M.objects.filter(pk__in=[<identifiants déjà envoyés>]).update(statut='envoye')"
   ```

   Les reçus des commandes recréées partent une seule fois (clé de déduplication).
7. **Rouvrir** : `maintenance.sh off`, puis un achat de contrôle avec une petite somme si la production est concernée.

## 11. Supervision et alertes

| Signal | Source | Seuil | Action |
|---|---|---|---|
| Disponibilité HTTPS des deux hôtes | vérification Cloud Monitoring (toutes les minutes, plusieurs régions dont l'Afrique si disponible) | 2 échecs consécutifs | astreinte |
| Âge de la dernière sauvegarde | `nevarys-verif-sauvegarde` (journal « nevarys-alerte ») | > 26 h | relancer `sauvegarder.sh`, vérifier le timer et les droits |
| Archivage et expédition des journaux (si activé) | `nevarys-wal`, `nevarys-etat` (journal « nevarys-alerte ») | archivage en échec, ou dernière expédition > 30 min | disque, droits sur le bucket, `archivage-wal.sh etat` |
| Mémoire disponible | Ops Agent | < 512 Mio pendant 10 min | `etat-vm.sh`, journaux, éventuellement réduire `GUNICORN_WORKERS` |
| Disque | Ops Agent | 75 % (alerte), 85 % (escalade) | images Docker anciennes : `docker image prune` (garder courante et précédente) |
| Réponses 5xx | journal Gunicorn (Cloud Logging) | > 1 % sur 5 min | journaux, retour arrière si la cause est la release |
| Conteneur en échec | `docker compose ps` (healthchecks) ; journal Docker | « unhealthy » | redémarrage automatique ; sinon intervention |
| File de messages | `/metriques` : `nevarys_messages_attente_age_secondes`, `nevarys_messages{statut="echec"}` | > 15 min ; > 0 | vérifier le SMTP, SPF et DKIM |
| Paiements à vérifier | `/metriques` : `nevarys_commandes{paiement="a_verifier"}` | > 0 | WORKSHOP › Commandes « à vérifier » |

Conduite à tenir en cas d'incident (compromission, rançongiciel, indisponibilité, rotation des secrets) : `docs/e02/partie03_v01/M/RUNBOOKS_INCIDENTS.md`.

### Transmission des alertes

`deploy/scripts/alertes.py` reçoit toutes les alertes des scripts d'exploitation : un seul envoi tant que l'alerte reste ouverte, nouvel essai si l'envoi échoue, rappel à l'escalade sans acquittement, message de résolution quand la mesure redevient normale. Tant que `NEVARYS_ALERTE_COMMANDE` n'est pas renseignée, rien n'est envoyé : les lignes `nevarys-alerte` du journal restent la seule trace, et les alertes attendent.

| Réglage (`compose.env`) | Rôle | Défaut |
|---|---|---|
| `NEVARYS_ALERTE_COMMANDE` | exécutable fourni par l'exploitant ; reçoit l'alerte en JSON sur l'entrée standard, code retour 0 si elle est partie | vide |
| `NEVARYS_ALERTE_DESTINATAIRE`, `NEVARYS_ALERTE_ESCALADE` | noms transmis à la commande (à désigner) | `astreinte`, `direction` |
| `NEVARYS_ALERTE_RENOTIFIER_MIN` | délai avant rappel à l'escalade d'une alerte non acquittée | 30 |
| `NEVARYS_SEUIL_VERROUILLAGES`, `NEVARYS_SEUIL_ERREURS` | nombre d'événements en 6 minutes qui déclenche l'alerte | 5, 5 |

```bash
sudo /opt/nevarys/deploy/scripts/alertes.py etat
```

```bash
sudo /opt/nevarys/deploy/scripts/alertes.py acquitter <clé> <nom>
```

`nevarys-invariants` (toutes les 15 min) exécute `nevarys_controle_invariants` et alerte en `critique` sur tout écart. Si la VM elle-même est arrêtée, aucune de ces alertes ne part : seule la vérification externe de disponibilité ci-dessus le signale.

`/metriques` (format Prometheus) n'est joignable que dans le conteneur web : hôte de sonde `localhost`, réseau privé, bloqué par Caddy côté public. Le timer `nevarys-etat` (toutes les 5 min) lit ces métriques par `docker exec`, contrôle mémoire, disque et healthchecks, et écrit chaque dépassement en `user.crit` avec l'étiquette `nevarys-alerte`. L'Ops Agent remonte ces lignes ; une seule règle d'alerte basée sur les journaux couvre donc sauvegarde, mémoire, disque, conteneurs, file de messages et paiements à vérifier.

## 12. Test de charge (depuis une autre machine)

Préparer la recette : données fictives (`nevarys_seed_demo`) et adaptateur simulé. Ne jamais lancer le scénario d'achat en production.

```bash
python3 scripts/charge.py consultations --base https://boutique.<recette>.cm --utilisateurs 20 --duree 900 --json consultations.json
```

Avant le scénario du dernier SKU, mettre le disponible du SKU à 1 dans WORKSHOP (Stock › mouvement motivé).

```bash
python3 scripts/charge.py dernier-sku --base https://boutique.<recette>.cm --sku ECLAT-30 --concurrents 20 --stock-attendu 1
```

Pendant le test, relever sur la VM `etat-vm.sh` toutes les minutes (mémoire disponible, CPU des conteneurs).

Cibles :

- p95 du catalogue (boutique, fiches, `/api/catalog`) < 500 ms ;
- moins de 1 % de 5xx ;
- une seule commande acceptée sur le dernier SKU, réservé = 1, aucune anomalie de stock ;
- mémoire disponible ≥ 512 Mio.

Le script sort avec le code 1 si une cible est manquée.

## 13. Résultats de la recette locale (22 novembre 2026)

Environnement : conteneur de développement (pas une VM équivalente). Pile `deploy/compose.prod.yml` complète, Caddy en TLS interne, configuration `recette`, données fictives, prestataire simulé. **Les chiffres de charge et de mémoire sont indicatifs ; ils sont à mesurer sur la VM de recette GCP avec le protocole du § 12.**

| Contrôle | Résultat |
|---|---|
| `docker compose config` | valide |
| `caddy validate` | valide |
| `shellcheck` des scripts | aucun avertissement |
| Première release, puis release sans migration | réussies (7 s pour la seconde) |
| Release avec migration additive et sauvegarde préalable | réussie (13 s) |
| Retour arrière vers une image plus ancienne que le schéma | refusé, migration inconnue listée |
| Retour arrière sans écart de schéma | réussi (10 s) |
| Image dont le plan de migration échoue | aucune bascule |
| Image qui démarre mais refuse les hôtes publics | contrôles en échec, retour automatique au digest précédent (12 s) |
| Maintenance | 503 en français avec `Retry-After`, sur les deux hôtes |
| Django arrêté | 502 avec la page en français |
| Sondes et métriques côté public | 404 |
| Sauvegarde | 0,2 Mo en moins d'une seconde, manifeste et empreinte |
| Alerte d'âge | sauvegarde de 30 h → échec et message d'alerte |
| Restauration isolée vérifiée (petite base fictive) | 6 s |

| Charge, 20 utilisateurs pendant 15 min (indicatif) | p95 catalogue 60 ms ; 0 % de 5xx ; 270 Mio au plus pour l'ensemble des conteneurs |
| Dernier SKU, 20 acheteurs simultanés | 1 accepté, 19 refusés (409), aucune anomalie de stock |
| Recette navigateur à travers Caddy | 15 contrôles sur 15 (achat, axe, clavier, WORKSHOP) |
| Webhooks à travers Caddy | signé 200, rejoué sans effet, falsifié 403 |
| Client mobile contre la pile | 6 scénarios sur 6 |
| Exercice de reprise sur VM existante | 19 s ; perte limitée aux écritures postérieures à l'export |

Détail : [`docs/RECETTE-EXPLOITATION.md`](docs/RECETTE-EXPLOITATION.md).

## 14. Liste de validation de mise en service

L'activation de la production se fait à la demande du propriétaire, avec les paramètres réels. Chaque ligne a un responsable et une date.

| Domaine | Point à valider | Responsable |
|---|---|---|
| Juridique | CGV, retours et rétractation validés localement ; textes de [`orders.Politique`](orders/models.py) passés à « validée » | Direction, juriste |
| Juridique | Formalités de la loi n° 2024/017 accomplies : déclaration ou autorisation du traitement ; autorisation de transfert si la région de la VM, des sauvegardes, des journaux ou des sous-traitants est hors du Cameroun (§ 4) | Direction, juriste |
| Produits | Fiches complètes et conformes : INCI, précautions, homologation DPML selon la gamme ; visuels réels avec droits consignés ; aucune fiche ni visuel de démonstration publié | Catalogue |
| Logistique | Zones et quartiers validés avec le transporteur ; accord par type de produit (parfums) ; procédure de retour | Logistique |
| Fiscalité | Statut fiscal, classes de taxe et taux configurés ; mentions du reçu et facturation validées par le comptable | Direction |
| Paiement | Compte marchand Notch Pay activé ; opérateurs MTN MoMo et Orange Money actifs ; plafonds et commissions connus | Direction |
| Paiement | Sur chaque opérateur, en production avec une petite somme : paiement, webhook reçu, rapprochement, versement importé | Direction, référent technique |
| Paiement | Procédure de remboursement validée (API ou manuelle tracée) et essayée une fois | Direction |
| E-mail | SPF, DKIM et DMARC publiés ; reçu reçu sur Gmail et Outlook sans passer en indésirables | Référent technique |
| Mobile | Achat sur iPhone et Android au Cameroun, sur réseau mobile (MTN et Orange), avec le build de recette puis la production | Référent technique |
| Exploitation | Restauration chronométrée en recette dans les objectifs (24 h, 4 h) ; alertes reçues par l'astreinte ; sauvegarde du jour présente dans le bucket | Référent technique |
| Exploitation | Responsables nommés : astreinte technique, validation des paiements à vérifier, SAV, Direction pour les décisions de restauration | Direction |
| Accès | Comptes WORKSHOP nominatifs avec MFA, rôles minimaux, aucun compte de test actif en production | Direction |

## 15. Mobile : voies de test et stores

Détail dans [`mobile/README.md`](mobile/README.md) et [`mobile/STORES.md`](mobile/STORES.md). En résumé :

- profil EAS `recette` pour TestFlight et les tests internes ;
- profil `production` signé avec les comptes NÉVARYS ;
- captures à faire avec le vrai catalogue ;
- soumission en action de mise en service.
