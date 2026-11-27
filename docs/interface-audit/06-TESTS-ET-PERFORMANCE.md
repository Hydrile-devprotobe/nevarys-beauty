# Tests et performance

Distinction : **réel** = exécuté sur le code et une base PostgreSQL locale ; **émulation** = navigateur Chromium aux dimensions d'appareils, ou application rendue par react-native-web ; **non testé** = non exécuté.

| Contrôle | Commande | Résultat | Nature | Statut |
|---|---|---|---|---|
| Lint, format | `uv run ruff check .` ; `uv run ruff format --check .` | 0 erreur ; 221 fichiers conformes | réel | VALIDÉ |
| Vérifications Django | `manage.py check --fail-level WARNING` | 0 problème | réel | VALIDÉ |
| Migrations | `makemigrations --check --dry-run` | à jour (`operations/0005` ajoutée) | réel | VALIDÉ |
| Tests Django (PostgreSQL) | `coverage run manage.py test --noinput` | **225 tests OK** (211 avant + 14 V6), 132 s | réel | VALIDÉ |
| Couverture | `coverage report --fail-under=85` | **89 %** (88 % avant) | réel | VALIDÉ |
| Exploration par rôle | `scripts/interface-audit/explorer.py` | 864 pages ; 0 erreur 500 ; 0 lien mort ; 0 page d'attente ; 0 lien `#` ; 403 conformes | réel (client Django) | VALIDÉ |
| Parcours navigateur | `node scripts/responsive/parcours.js` | **43/43** | émulation Chromium | VALIDÉ |
| Audit responsive | `node scripts/responsive/audit.js` | **1 155 mesures** (55 pages × 21 formats, 320 × 568 → 3840 × 2160, paysages) : 0 débordement, 0 élément hors écran, 0 cible < 24 px, 0 élément masqué | émulation Chromium | VALIDÉ |
| Double soumission | double-clic sur « Créer le brouillon » (Chromium) | 1 seule requête POST | émulation | VALIDÉ |
| Mobile | `npm run typecheck` ; `npm test` | types OK ; 9/9 | réel | VALIDÉ |
| Mobile sur appareil Android / iOS | — | APK non reconstruit | — | NON TESTÉ |
| Lecteurs d'écran, zoom 400 % réel | — | — | — | NON TESTÉ |
| CI GitHub, image Docker, Caddy | — | aucun push | — | NON TESTÉ |

## Performance

Les changements V6 portent sur WORKSHOP (rendu serveur) et sur deux fichiers servis à toutes les pages :

| Ressource | Avant (gzip) | Après (gzip) | Écart |
|---|---|---|---|
| `static/js/menu.js` (chargé en `defer`) | 596 o | 1 033 o | +437 o |
| `static/css/nevarys.css` | 17 963 o | 18 152 o | +189 o |

Effet attendu sur BEAUTY : négligeable (+0,6 Ko, script différé, aucune image ni police ajoutée). Les mesures de laboratoire V5 (LCP ≤ 2,2 s en « 3G rapide », CLS ≤ 0,001, [docs/stitch-integration/06-PERFORMANCE.md](../stitch-integration/06-PERFORMANCE.md)) restent la référence ; elles n'ont pas été rejouées en V6. INP : aucun gestionnaire coûteux ajouté (un écouteur `submit`). Côté WORKSHOP, la pagination réduit le rendu des files de commandes (50 lignes au lieu de 200) ; le rapprochement calcule désormais les totaux sur toute la période (coût linéaire, acceptable aux volumes actuels ; à surveiller au-delà de quelques milliers de transactions par période).

Objectifs V6 (LCP ≤ 2,5 s, CLS ≤ 0,1) : tenus sur les pages mesurées en V5 ; 60 images/s et INP réels sur appareil Android modeste : **NON TESTÉ**.
