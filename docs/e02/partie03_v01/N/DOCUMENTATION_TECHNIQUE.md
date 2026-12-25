# Documentation technique — état E02 partie 03

Point d'entrée unique. Il renvoie aux documents qui font foi et complète ce qui manquait (architecture, menaces,
secrets, licences, responsabilités). En cas d'écart, le code et les tests priment.

## 1. Architecture réelle

- **Django 5.2 / Python 3.13 / PostgreSQL 17**, 30 applications (`*/apps.py`), un seul projet `nevarys`.
- **Deux sites, un processus** : BEAUTY (`nevarys/urls_beauty.py` : boutique, affiliation, `/api`) et WORKSHOP
  (`nevarys/urls_workshop.py` : équipe). Le site est choisi d'après le nom d'hôte ; la production n'accepte que les
  deux hôtes déclarés et les sondes.
- **Conteneurs** (`deploy/compose.prod.yml`) : `caddy` (TLS, en-têtes), `web` (Gunicorn), `taches`
  (`nevarys_taches`, toutes les 30 s : expirations, file de messages), `db` (PostgreSQL). Médias : volume local ou
  stockage objet (`NEVARYS_MEDIA_STOCKAGE`).
- **Application mobile** : Expo / React Native dans `mobile/`, cliente de l'API BEAUTY.
- **Dépendances entre applications** : `core/tests/test_architecture.py` interdit tout cycle au chargement et ne laisse
  que 14 paires réciproques tardives (liste dans le test ; en ajouter une fait échouer la suite). La file de messages
  (`operations.outbox`) ne connaît aucun domaine : chaque application y inscrit ses messages au démarrage.
- **Données en ajout seul** : journal d'audit (`operations`), grand livre des commissions.

## 2. API et droits

Inventaire des routes, contrats mobiles et matrice des droits : `../K/INVENTAIRE_ROUTES.csv`,
`../K/CONTRATS_MOBILE.csv`, `../K/MATRICE_DROITS_ROLES.csv`, `../K/RAPPORT_K.md`.
Accès : client par jeton porteur (application) ou session (web), commande sans compte par jeton de suivi, équipe par
session avec second facteur (passkey pour Direction et Finance).

## 3. Flux financiers

Montants en XAF entiers. États de paiement et transitions : `payments/services.py`. Contrôle de cohérence à lancer à
tout moment : `manage.py nevarys_controle_invariants`. Détail, défauts corrigés et limites : `../L/RAPPORT_L.md`.
Aucune fonction financière réelle n'est activée ; le paiement simulé est refusé en production.

## 4. Modèle de menace

| Actif | Menaces principales | Protections en place | Risque restant |
|---|---|---|---|
| Comptes clients et affiliés | essais de mots de passe et de codes, vol de session, énumération | limiteurs en base (essai compté avant vérification), codes à usage unique hachés, second facteur des affiliés actifs, révocation de session | prise de contrôle de la boîte e-mail du client |
| Comptes d'équipe | hameçonnage, élévation de droits | second facteur, passkeys Direction/Finance, rôles, double validation des actions sensibles | poste compromis d'un membre de l'équipe |
| Commandes, paiements, stock | falsification, double envoi, concurrence | prix recalculés côté serveur, idempotence, verrous ordonnés, contrôle des invariants, webhooks signés | prestataire réel jamais vérifié (R-153) |
| Liens de suivi et cartes cadeaux | devinette, fuite de la base | jetons HMAC, seules les empreintes sont stockées | quiconque détient le lien ou le code |
| Fichiers envoyés (images) | décodeur vulnérable, fichier piégé | signature puis JPEG, PNG, WebP seulement, taille bornée, ré-encodage | faille d'un de ces trois décodeurs |
| Données et sauvegardes | perte, fuite, rançongiciel | sauvegardes chiffrables (GPG), vérification de restauration, restauration à l'instant si archivage actif | archivage désactivé par défaut : jusqu'à 24 h de perte (R-155) ; alertes écrites sur la VM, non relayées (R-156) |
| Images de conteneur et dépendances | vulnérabilités connues | versions verrouillées, images par empreinte | vulnérabilités élevées ou critiques ouvertes dans les images : **aucune exposition publique sans décision** (`../M/REGISTRE_VULNERABILITES.md`, R-120, R-121, R-125) |

Hors périmètre : sécurité physique de l'hébergeur, postes du personnel, réseaux des clients, déni de service
volumétrique (aucune protection en amont n'est en place).

## 5. Exploitation, incidents, restauration

`RUNBOOK.md` (déploiement, sauvegarde, chiffrement, archivage, restauration, mise à jour),
`docs/DEPLOIEMENT-VM.md`, `../M/RUNBOOKS_INCIDENTS.md` (compromission, secrets, indisponibilité, rançongiciel).
Restauration exercée localement : `scripts/e02/exercice_restauration.sh` (mesures dans `../M/RAPPORT_M.md`).

## 6. Secrets

Aucun secret dans le dépôt. Ils sont saisis sur la machine cible (`web.env`, `db.env`, modèles dans `deploy/`).

| Variable | Usage | Rotation |
|---|---|---|
| `DJANGO_SECRET_KEY` | sessions, jetons et codes | `../M/RUNBOOKS_INCIDENTS.md` § 2 |
| `NEVARYS_CLE_LIMITES` (+ `_PRECEDENTE`) | empreintes du limiteur | idem |
| `NEVARYS_RESA_CLE_HMAC` (+ `NEVARYS_RESA_CLES_ANCIENNES`) | demandes de réservation | idem |
| `NEVARYS_ANCIENNES_CLES_CARTES` | reconnaître les codes cadeaux après rotation | retirer quand les codes concernés sont soldés ou réémis |
| `DATABASE_URL`, `POSTGRES_PASSWORD` | base | `../M/RUNBOOKS_INCIDENTS.md` § 2 |
| `NOTCHPAY_PUBLIC_KEY`, `NOTCHPAY_PRIVATE_KEY`, `NOTCHPAY_HASH_KEY` | prestataire de paiement (non activé) | idem |
| `EMAIL_HOST_PASSWORD` | SMTP (non activé) | idem |
| `NEVARYS_SAUVEGARDE_CLE_GPG` | chiffrement des sauvegardes : clé **publique** sur la VM, privée hors ligne | idem |

La configuration de production refuse au démarrage : limiteur désactivé, second facteur désactivé, paiement ou
décaissement simulé, clés de test (`nevarys/settings/production.py`).

## 7. Migrations

Additives seulement ; toute modification destructive demande un accord distinct. **La partie 03 n'ajoute aucune
migration.** Contrôle : `manage.py makemigrations --check --dry-run`. Retour arrière applicatif : image précédente
(`RUNBOOK.md`), le schéma restant compatible.

## 8. Tests et contrôles avant livraison

```bash
uv run --frozen ruff check . && uv run --frozen ruff format --check .
```

```bash
uv run --frozen python manage.py check && uv run --frozen python manage.py makemigrations --check --dry-run
```

```bash
uv run --frozen coverage run manage.py test --noinput && uv run --frozen coverage report --fail-under=93
```

```bash
(cd mobile && npm run typecheck && npm test)
```

```bash
NEVARYS_BASE_ADMIN=postgres://utilisateur:motdepasse@127.0.0.1:5432/postgres scripts/e02/controles_navigateur.sh --mobile
```

Équivalent local des cinq travaux de la CI (mobile, déploiement, tests, navigateur, image), mêmes commandes, sans
GitHub ni dépense ; `core/tests/test_e02_n_ci_local.py` échoue si le workflow gagne un travail ou un script absent ici :

```bash
NEVARYS_BASE_ADMIN=postgres://utilisateur:motdepasse@127.0.0.1:5432/postgres scripts/e02/controles_locaux.sh
```

La CI (`.github/workflows/ci.yml`) exige 85 % de couverture ; le seuil de 93 % est celui du mandat de cette partie.
Elle ne lance pas encore `controles_navigateur.sh` : l'ajout au workflow est **proposé, non fait** (minutes de CI à
accepter par le propriétaire). Les actions y sont épinglées par SHA avec des permissions minimales. La protection de
branche n'est pas disponible sur ce compte (B-35) ; contrôle compensatoire : `controles_locaux.sh` et
`controles_navigateur.sh` sur le commit exact, une branche de travail unique, aucune fusion sans accord.

## 9. Accessibilité et performance

Audits automatisés (axe, cibles, clavier, texte agrandi) et budgets : `scripts/e02/visuel/`,
`docs/e02/partie02_v02/`. Requêtes des listes : `../K/REQUETES_SQL_AVANT_APRES.csv`,
`REQUETES_WORKSHOP.csv` (tests associés). Non fait : lecteur d'écran par une personne, appareils réels, mesures de
terrain (LCP, INP, CLS au p75).

## 10. Licences

`INVENTAIRE_LICENCES.csv` (généré par `scripts/e02/licences.py`, licences **déclarées**, sans avis juridique) ;
polices sous SIL OFL 1.1 (`static/fonts/`). À examiner avant toute diffusion de l'application ou de l'image :
psycopg (LGPL-3.0), lightningcss (MPL-2.0, outil de construction), fido2 (dont MPL-2.0), caniuse-lite (CC-BY-4.0),
node-forge (au choix BSD-3-Clause). Le dépôt est privé et ne porte pas de licence de diffusion.

## 11. Risques et décisions

`docs/production/RISQUES.txt`, `DECISIONS.txt`, `BLOCAGES.txt`, `CHANGELOG.txt`.

## 12. Responsabilités (proposition à valider)

| Sujet | Décide | Exécute |
|---|---|---|
| Périmètre, budget, mise en production, règles commerciales, fiscalité | propriétaire | — |
| Code, tests, documentation, registres | propriétaire valide | développement (Claude Code) |
| Secrets, clés de sauvegarde, comptes prestataires | propriétaire | propriétaire ou exploitant désigné |
| Surveillance, restauration, incidents | propriétaire | **exploitant à désigner** |
| Revue de sécurité indépendante, avis juridique, données personnelles | propriétaire | **professionnels à mandater** |
