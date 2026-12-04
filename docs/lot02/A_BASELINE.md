# LOT 02 — Phase A : baseline reproductible (2026-12-04)

| Élément | Valeur vérifiée |
|---|---|
| Départ | `9ebdd36` (CI 47227442421 : 4 jobs verts, vérifiés par l'API) |
| Python | 3.13.18 (venv, `uv sync --frozen`) |
| Django | 5.2.19 → **5.2.20** (commit `9d3fdcf`) |
| Pillow | 12.3.0 → **13.0.0** (commit séparé) |
| PostgreSQL | 17.12 (conteneur local `postgres:17-alpine`, base fictive) ; CI : `postgres:17-alpine` |
| Node | 22.23.5 |
| uv | lockfile figé, empreintes sha256 PyPI vérifiées à l'installation |

## Contrôles exécutés (base fictive locale)
- `ruff check .` et `ruff format --check .` : OK (516 fichiers).
- `manage.py check --fail-level WARNING` : aucun problème.
- `makemigrations --check --dry-run` : aucun changement.
- `migrate` : OK depuis zéro.
- Suite complète : **994 tests OK** sous 5.2.19 (466 s), **994 OK** sous 5.2.20 (380 s), couverture 91 %.

## Avis de sécurité
- Django 5.2.20 (2026-12-02, notes officielles docs.djangoproject.com lues) : 7 CVE, dont 2 hautes. Exposition
  du code : aucune utilisation de `__range`, `truncatechars_html`, `cache_page`, `RasterField`, `OGRGeometry`.
  Le billet du blog www.djangoproject.com n'a pas pu être lu (hôte hors du réseau autorisé).
- `pip-audit` (OSV/PyPI) sur le lockfile : 42 vulnérabilités Pillow 12.3.0, corrigées en 13.0.0 ;
  aucune autre dépendance signalée. Après mise à jour : aucune vulnérabilité connue.

## Retour arrière
Chaque mise à jour est un commit isolé : `git revert <commit>` puis `uv sync --frozen`.
Aucune migration de données n'accompagne ces commits.
