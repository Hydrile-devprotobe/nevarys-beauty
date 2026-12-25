# E02-M — Registre des vulnérabilités au 2026-12-25 (UTC)

Sources (téléchargées le 2026-12-25) : suivi Debian `debian.json` (SHA-256 `bcbefef5…`), base Go `vulndb.zip` (`2a891a18…`),
flux NVD (2026 : `156722fe…`), bases de correctifs Alpine (secdb 3.22, 3.24, 3.25), API PyPI, registre d'images.
Comparaisons : `scripts/e02/vulnerabilites/`. **Les comptes sont des paquets ou avis, pas des preuves d'exploitabilité.**

## Images

| Image | Correctifs publiés non appliqués | Avis ouverts sans correctif | Dans les bibliothèques chargées |
|---|---|---|---|
| Application, Debian 12 (**actuelle**) | 0 | 139 (5 critiques, 27 élevés, 66 moyens, 12 faibles, 29 non notés) | 43 (2 C, 12 É) |
| Application, Debian 13 (candidate) | non mesuré séparément | 102 (2 C, 22 É) | 23 (0 C, 9 É) |
| Caddy 2.10.2, Alpine 3.22.3 (**actuelle**, seul service exposé) | 150 avis Go ; 8 paquets Alpine / 78 identifiants | — | applicabilité TLS/HTTP non déterminée |
| Caddy 2.11.9, Alpine 3.24.4 (candidate) | 18 avis Go ; 3 paquets / 19 identifiants | — | — |
| postgres:17-alpine 17.12 | busybox 4 identifiants, krb5 1, sans correctif publié | — | base non exposée |

Depuis le 2026-12-23 : 120 → 139 avis Debian 12 retenus ; les 19 nouveaux ne sont ni critiques ni élevés et ne touchent
aucune bibliothèque chargée. Verdicts détaillés antérieurs (R-120) : `docs/e02/partie01_v02/FAILLES_DEBIAN12.csv` ;
**les 19 nouveaux n'ont pas reçu de verdict d'atteignabilité individuel.**

## Dépendances Python (17 distributions)

Une seule : Pillow 13.0.0, CVE-2026-137940 (ImageMath), sans correctif ; fonction non utilisée, garde automatique
`core/tests/test_dependances.py`.

## Interpréteur et bibliothèques embarquées (R-125)

| Composant | Version | Résultat (NVD + suivi Debian) | Atteignabilité |
|---|---|---|---|
| CPython | 3.13.18 | CVE-2026-3087 (élevée) | Windows uniquement : sans objet |
| OpenSSL dans `psycopg_binary` 3.3.9 | 3.5.9 | **13 failles corrigées seulement en 3.5.10** (9 élevées, 4 moyennes, d'après les correctifs Debian 13 ; bulletins amont non consultés, hôtes non autorisés) | non engagée : base sans TLS (`ssl=off`, 0 connexion TLS sur 3 observées) ; les appels HTTPS sortants utilisent l'OpenSSL Debian |
| krb5 dans `psycopg_binary` | 1.22.2 | CVE-2026-40355/6 (élevées) | code serveur GSSAPI (`gss_accept_sec_context`) ; libpq est cliente |
| libpq dans `psycopg_binary` | 18.6 | avis PostgreSQL surtout côté serveur | **non triés** pour la partie cliente |
| Bibliothèques de Pillow | voir `vulnerabilites/composants_nvd.py` | libtiff, openjpeg, lcms2, libpng, xz, zstd : avis moyens ou faibles | depuis E02-M, seuls les décodeurs JPEG, PNG et WebP sont sollicités par les envois |

Limite : les intervalles exacts de versions affectées d'OpenSSL (enregistrements CVE, bulletins amont) n'ont pas été
obtenus. La comparaison avec la branche 3.6 de Debian « sid » surévalue ; seule la comparaison de branche 3.5 est retenue.

**Si la base devient distante avec TLS**, l'OpenSSL embarqué devient atteignable : mettre à jour avant.

## Décisions proposées (aucune appliquée ; images et dépendances de production sous arbitrage)

| N° | Proposition | Preuve locale | Retour arrière |
|---|---|---|---|
| A-M1 | Caddy → `2.11-alpine`, épinglé par empreinte | topologie 44/44 avec Debian 13 | variable `CADDY_IMAGE` |
| A-M2 | Image applicative → Debian 13 | topologie 44/44, retour à Debian 12 exercé | image précédente par empreinte |
| A-M3 | `psycopg` 3.3.9 → 3.3.11 (OpenSSL 3.5.10) | suite complète dans une copie isolée : 2076 tests, 0 échec, 3 ignorés (dont 2 faute de dépôt Git dans la copie) ; topologie non refaite avec ce pilote | `uv.lock` précédent |
| A-M4 | Aucune exposition publique tant que A-M1 et A-M2 ne sont pas tranchés | — | — |
