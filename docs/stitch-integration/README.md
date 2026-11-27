# Intégration Stitch « Imperial Nocturne » — documentation (V5, novembre 2026)

Source : archive `stitch_plateforme_digitale_n_varys_beauty.zip` (29 exports `code.html` + `screen.png`, 5 planches, `DESIGN.md`, brief des 60 interfaces) et consignes `PROMPT_CLAUDE_NEVARYS_V5_STITCH_AVEC_ARCHIVE.txt`.

Lire d'abord [00-SYNTHESE.md](00-SYNTHESE.md).

| Fichier | Contenu |
|---|---|
| [00-SYNTHESE.md](00-SYNTHESE.md) | Ce qui a été fait, statuts globaux, décisions à prendre |
| [01-MATRICE-EXPORTS.md](01-MATRICE-EXPORTS.md) | Matrice des 29 exports Stitch : écran NÉVARYS, existant, écart, décision, preuve, statut |
| [02-INVENTAIRE-60-INTERFACES.md](02-INVENTAIRE-60-INTERFACES.md) | Les 60 interfaces du brief et les routes supplémentaires du dépôt |
| [03-JETONS.md](03-JETONS.md) | Jetons DESIGN.md → variables CSS `--nx-*` → thème React Native ; typographie, rayons, ombres, motion |
| [04-CAPTURES.md](04-CAPTURES.md) | Captures aux dimensions de référence et méthode de comparaison avec `screen.png` |
| [05-ECARTS-ET-ARBITRAGES.md](05-ECARTS-ET-ARBITRAGES.md) | Fonctions présentes dans Stitch mais absentes du code : à arbitrer, non simulées |
| [06-PERFORMANCE.md](06-PERFORMANCE.md) | Mesures avant / après (FCP, LCP, CLS, poids) et correctifs appliqués |
| [07-ACCESSIBILITE.md](07-ACCESSIBILITE.md) | Contrastes WCAG 2.2 AA, focus, cibles, mouvement réduit, reflow |
| [08-NON-REGRESSION.md](08-NON-REGRESSION.md) | Tests Django, lint, parcours, audit responsive, mobile, CSP |
| [09-CHANGELOG.md](09-CHANGELOG.md) | Fichiers modifiés et raison |
| [10-RISQUES.md](10-RISQUES.md) | Risques et mesures |
| [11-RECETTE-ET-ROLLBACK.md](11-RECETTE-ET-ROLLBACK.md) | Scénarios de recette et retour arrière |

Statuts employés : **VALIDÉ**, **PARTIEL**, **NON VALIDÉ**, **NON TESTÉ**, **NON APPLICABLE**, toujours avec la preuve ou la raison.

## Rejouer les vérifications

Prérequis identiques à [docs/responsive/README.md](../responsive/README.md) (PostgreSQL local jetable, `max_connections` ≥ 200, Chromium de Playwright).

```bash
DATABASE_URL=postgres://nevarys:nevarys-local@localhost:5432/nevarys DJANGO_SETTINGS_MODULE=nevarys.settings.test uv run python manage.py test --noinput
```

```bash
scripts/responsive/serveurs.sh
```

```bash
node scripts/responsive/audit.js var/responsive/fixtures.json var/responsive/stitch-apres.json
```

```bash
python3 scripts/responsive/synth.py var/responsive/stitch-apres.json
```

```bash
cd scripts/responsive && node parcours.js ../../var/responsive/stitch-parcours.json
```

```bash
cd mobile && npm run typecheck && npm test
```
