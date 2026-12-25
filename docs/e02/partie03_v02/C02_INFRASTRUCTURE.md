# C02 — Durcissement de l'infrastructure (dépôt et recette seulement, aucune mise en production)

## Candidats et décisions
| Composant | Avant | Après | Retour arrière |
|---|---|---|---|
| Caddy | image officielle 2.11.9-alpine (go1.27.3) | recompilé depuis `deploy/caddy-image` (go1.27.5, modules corrigés), image finale `scratch`, sonde `caddy sonde` | image précédente par digest (`CADDY_IMAGE`) |
| Application | python:3.13-slim-bookworm | python:3.13-slim-trixie épinglée par digest | image a4a7df7 reconstruite, essayée (topologie) |
| psycopg | 3.3.9 | 3.3.11 (roue binaire) | `uv.lock` précédent |
| PostgreSQL | postgres:17-alpine (étiquette) | même image épinglée par digest 84962f84… | digest |
| libpq | GSSAPI possible | `gssencmode=disable`, `require_auth=!gss,!sspi` | réglage |

Écartés : caddy 2.11.9 officiel (18 avis Go et paquets Alpine non corrigés) ; alpine 3.23/3.24 comme base finale (pas
encore reconstruites) ; aucune image postgres:17-alpine plus récente au 2026-12-25 (vérifié).

## Résultats
- govulncheck 1.11.0 sur le `go.mod` final : 4 avis, tous go-jose v3 sans correctif (serveur ACME non configuré,
  interdit par test) ; aucun autre.
- Debian 13 : 61 paquets sources, 0 correctif publié manquant, 102 avis ouverts, chacun motivé dans le registre.
- PostgreSQL : 5 correctifs Alpine publiés après l'image (busybox, krb5), non atteignables ou non applicables.
- Au moment de C02 : topologie locale 44/44, restauration 48/48 (image du commit abf2d2d), accès Caddy 13/13,
  construction de Caddy sur hôte sans image, déploiement `--no-build` fermé si l'image manque. Rejoués à la recette
  finale (C09, commit 5134610) : topologie 45/45 (retour arrière compris), restauration 65/65.
- Registre : `C02_REGISTRE_VULNERABILITES.csv` (une ligne par avis et par composant).

## Risques résiduels et arbitrage à proposer
- La roue psycopg-binary 3.3.11 embarque des bibliothèques de CentOS 7, en fin de vie (cyrus-sasl 2.1.26, libcom_err,
  keyutils) et krb5 1.22.2. Elles ne sont pas sollicitées (aucun greffon SASL, GSSAPI désactivé), mais ne reçoivent
  que les correctifs que l'éditeur de la roue reprend. **Alternative à valider (non faite)** : psycopg avec la libpq
  de Debian 13, mise à jour par les correctifs Debian ; elle change la dépendance arbitrée (A-M3) et demande une
  nouvelle recette.
- Publication de l'image Caddy par digest : à ajouter à la publication avant toute production (CI distante bloquée).
- Exposition publique : NO-GO maintenu (A-M4).

## Licences (complément C09)

`INVENTAIRE_LICENCES.csv` : 789 lignes (18 Python, 524 mobile, 160 modules Go compilés dans le serveur web, 87 paquets
Debian de l'image applicative). Modules Go : aucun GPL ni AGPL, aucune licence non reconnue ; un module sous MPL 2.0
(`go-sql-driver/mysql`, apporté par Caddy). Paquets Debian : 82 licences déclarées en format lisible, 5 fichiers en texte
libre. Psycopg reste sous LGPL-3.0. Relevé automatique : ce n'est pas un avis juridique.
Méthode et résultats : `preuves/c09_licences_images.txt`.
