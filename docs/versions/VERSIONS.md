# Versions de NÉVARYS BEAUTY et versions restaurables

| Version | Étiquette Git | Commit | Image (GHCR) | Statut |
|---|---|---|---|---|
| V7 (recette précédente, « 0.7.0 ») | `archive-v7-recette` | `0c60e4a` (référence de code ; le commit exact déployé est relevé sur la VM dans l'archive `images.txt`) | condensé relevé par l'archivage avant remplacement | archivée, restaurable par l'archive de la VM et du bucket |
| **V1.1.0** | `v1.1.0` | voir le rapport final | `ghcr.io/hydrile-devprotobe/nevarys-beauty:v1.1.0-<commit court>` + condensé immuable | **active après déploiement** |

Le déploiement ne crée plus d'étiquette Git ni de GitHub Release (DEC-459) : `GITHUB_TOKEN` n'y est pas autorisé (HTTP 403) et l'étape faisait échouer un déploiement réussi. Une version déployée se retrouve par son étiquette d'image GHCR (`v<version>-<commit court>` ou SHA) et par la branche `release`. `publication.yml` ne se déclenche que sur une étiquette poussée à la main.

Règles : jamais de renommage ni de réécriture ; chaque déploiement publie l'image par SHA ET par `v<version>-<commit court>` ; le condensé (`@sha256:…`) est la
référence immuable. Les futures versions suivent le versionnage sémantique (V1.1.1 correctif, V1.2.0 fonctionnalité, V2.0.0 rupture) : mettre à jour `VERSION`,
`CHANGELOG.md`, créer l'étiquette `vX.Y.Z` (déclenche la publication de l'image si configurée, jamais un déploiement), puis lancer à la main le workflow de déploiement.
Versions restaurables = étiquettes d'image présentes dans GHCR et archives `avant-*` de la VM (`/var/lib/nevarys/archives`, copie dans le bucket de sauvegarde).
