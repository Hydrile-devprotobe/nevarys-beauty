# Vulnérabilités des trois images (E02 V02) — relevé du 2026-12-23

Aucune faille listée ici n'est tenue pour résolue : « non applicable » signifie que le chemin d'attaque n'existe pas
dans la configuration actuelle, et le paquet reste vulnérable. Revue faite par l'auteur, non indépendante.

## Sources (téléchargées, comparées sur place ; rien n'a été transmis)

| Source | Empreinte SHA-256 (début) |
|---|---|
| security-tracker.debian.org (`data/json`) | 2fbbe6ba3fef157d |
| Flux NVD 2016, 2023-2026 (nvd.nist.gov) | 2026 : 3bee071e9497f0fd |
| secdb.alpinelinux.org v3.22 / v3.24 / v3.25 | 6d9d35714c055faa / fa231074227c7381 / 8c716ba15cea4ba9 |
| vuln.go.dev `vulndb.zip` | 2a891a181d0cb0ea |

Scripts : `scripts/e02/vulnerabilites/`.

## Image de l'application

| | Debian 12 (actuelle) | Debian 13 (candidate, locale) |
|---|---|---|
| Correctifs publiés manquants | 0 | 0 |
| Ouvertes retenues (hors « sans importance » Debian) | 120 | 83 |
| Critiques / élevées (NVD, sinon éditeur) | 5 / 27 | 2 / 22 |
| Dans le paquet source d'une bibliothèque chargée | 43 (2 critiques, 12 élevées) | 23 (0 critique, 9 élevées) |

Bibliothèques Debian réellement chargées : libc6, libssl3, zlib1g, libstdc++6, libgcc-s1, libffi8, liblzma5,
libbz2-1.0, libuuid1 (13 : aussi libzstd1). Ni SQLite, ni Perl, ni les outils en ligne de commande visés.
Conteneur : racine en lecture seule, utilisateur 10001, aucune capacité, `no-new-privileges`.

### Critiques et élevées des bibliothèques chargées (Debian 12)

Méthode : symboles importés par les 91 binaires chargés (`nm -D`), formats recherchés, configuration relue.

| Faille | Score | Condition d'exploitation | Constat | Verdict | Debian 13 |
|---|---|---|---|---|---|
| glibc CVE-2026-5450 | 9,8 | `scanf` avec `%mc` | aucun format `%m…c` dans les importateurs de `sscanf` | non applicable | corrigée |
| zlib CVE-2023-45853 | 9,8 | MiniZip | MiniZip absent de `libz.so.1` | non applicable | corrigée |
| gcc-12 CVE-2026-95619 | 7,7 | très grande allocation C++ alignée | libstdc++ chargée (Pillow) ; tailles d'image bornées | **non exclue** | ouverte |
| glibc CVE-2026-19499 | 7,7 | `strfmon` | aucun importateur | non applicable | corrigée |
| openssl CVE-2026-107493 | 7,7 | `PEM_X509_INFO_read_bio_ex` | aucun importateur | non applicable | corrigée |
| glibc CVE-2026-5928 | 7,5 | `ungetwc`, jeux de caractères à recouvrement | importé par libstdc++ seulement ; locale C.UTF-8 | non applicable | corrigée |
| openssl CVE-2026-107496 | 7,5 | chiffrement CMS | `CMS_encrypt` sans importateur | non applicable | corrigée |
| openssl CVE-2026-120664 | 7,5 | vérification qui accepte les erreurs | aucun `CERT_NONE` dans l'application | non applicable | ouverte |
| openssl CVE-2026-84786 | 7,5 | client TLS DANE | `SSL_dane_enable` sans importateur | non applicable | corrigée |
| glibc CVE-2026-146838 | 7,4 | jeu CP1255 | `LANG=C.UTF-8` | non applicable | ouverte |
| glibc CVE-2026-5435 | 7,3 | `ns_printrr`, `fp_nquery` | aucun importateur | non applicable | corrigée |
| gcc-12 CVE-2026-102010 | 7,0 | `erase_if` d'une file C++ (patron) | code compilé avec ce patron : non recherché | **non exclue** | ouverte |
| glibc CVE-2026-146837 | 7,0 | `catopen` et `LANG` contrôlé | aucun importateur | non applicable | ouverte |
| glibc CVE-2026-84243 | 7,0 | `gettext` et `LANGUAGE` contrôlé | environnement fixé par le déploiement | non applicable | corrigée |

En Debian 13, les élevées de `util-linux` (CVE-2026-76642, -78408, -78409, -78410) visent `mount` et `nsenter`,
jamais appelés ; seule `libuuid` est chargée.

### Les 120 failles une à une : `FAILLES_DEBIAN12.csv`

Gravité, applicabilité, base du verdict, exploitabilité, mesure compensatoire et état en Debian 13 pour chacune.

| Groupe | Nombre | Verdict |
|---|---|---|
| Paquet sans bibliothèque chargée | 77 | non atteignable à distance : exploitable seulement après une prise d'exécution dans le conteneur |
| Bibliothèque chargée, non applicable | 37 | fonction non importée ou configuration contraire |
| Bibliothèque chargée, **non exclue** | 3 | CVE-2026-95619 et -102010 (élevées), -114691 (moyenne), toutes dans libstdc++ |
| Bibliothèque chargée, non déterminée | 3 | entrées provisoires Debian sur xz, sans description |

Un verdict « non applicable » par fonction non importée ne couvre pas un appel résolu à l'exécution (`dlsym`).

### Migration Debian 13 (essai local)

Construction réussie avec `--build-arg PYTHON_IMAGE=python:3.13-slim-trixie`, sans changer le `Dockerfile`. Suite
complète exécutée DANS l'image sur PostgreSQL 17 (commit `9b38a98`) : 1 847 tests, 1 845 réussis du premier coup ;
les 2 erreurs lisaient des fichiers exclus de l'image (`.github`, `mobile`) et passent une fois ces fichiers montés.
Couverture non mesurée dans l'image. Topologie : voir le rapport. **Aucune image de production n'est modifiée** :
arbitrage demandé.

### Non couvert

Interpréteur CPython 3.13.18 compilé dans l'image de base ; bibliothèques embarquées dans les roues binaires
(`psycopg_binary` : libpq, OpenSSL, Kerberos ; `pillow`) que ni Debian ni `pip-audit` ne suivent.

## Caddy (`caddy:2.10-alpine`, seul service exposé)

| | 2.10-alpine (actuelle) | 2.11-alpine (candidate) |
|---|---|---|
| Caddy / Go | 2.10.2 / 1.25.0 | 2.11.9 / 1.27.3 |
| Avis Go applicables à la version | 150 (dont 16 sur Caddy, 58 sur la bibliothèque standard) | 18 |
| Paquets Alpine sans un correctif publié | 8 (78 identifiants) | 3 (19 identifiants) |
| Répétition de topologie avec notre `Caddyfile` | 44/44 | 42/42 (avant l'ajout de la commande web) |

Les 16 avis propres à Caddy visent des fonctions que notre `Caddyfile` n'utilise pas (mTLS, FastCGI, `forward_auth`,
`vars_regexp`, gabarits, API d'administration distante, motifs `%xx`, listes de plus de 100 hôtes, serveur Windows) ;
l'API d'administration n'écoute que sur 127.0.0.1. Les avis de la bibliothèque standard Go et de `x/net` / `x/crypto`
touchent le serveur TLS et HTTP/2 exposé : **applicabilité non déterminée** (aucune analyse d'appel), à considérer comme
applicables. **Recommandation : passer à 2.11-alpine, avec votre autorisation.**

## PostgreSQL (`postgres:17-alpine`, réseau interne seulement)

PostgreSQL 17.12, image du 2026-12-16. Sans un correctif publié : busybox (4 identifiants), krb5 (1 ; GSSAPI non
configuré). `gosu` (Go 1.24.6) porte 66 avis de bibliothèque : il change d'utilisateur au démarrage et n'ouvre aucune
connexion. Verdict : pas de chemin d'attaque identifié ; reconstruire l'image dès qu'une nouvelle version paraît.
