# ÉTAT V7 — reprise entre sessions

Dernière mise à jour : voir `git log -1 -- docs/v7/ETAT.md`. Ce fichier doit permettre de reprendre sans relire la conversation.

## Socle

- Branche `claude/nevarys-cameroun-b2c-fnskkl`. Base vérifiée : `5893d91` (poussée, CI verte, run 46072670846). V5 `62ff668`, V6 `c20d903`.
- Les commits V7 sont **locaux** tant que vous n'avez pas autorisé le push (voir `git status -sb` / `git log origin/…..HEAD`).
- Interdits sans autorisation distincte : push, fusion, déploiement, publication d'APK, paiement réel, activation de service externe.

## Registre permanent

- `docs/v7/inventaire-344.csv` : 344 lignes, un ID chacune. Mise à jour par `python3 scripts/v7/registre.py maj <ID> statut_global="complet testé" preuve="…" tests="…"` (refuse « complet testé » sans preuve ni tests).
- Bilan : `python3 scripts/v7/registre.py bilan` ; prochains éléments indépendants : `python3 scripts/v7/registre.py suivant [L1|L6|…]`.
- Éléments V6 sans ID : `inventaire-hors-referentiel.csv`. Correspondance V6→V7 : `03-CORRESPONDANCE-V6.md`.

## Phases

| Phase | État |
|---|---|
| 0 — registre 344, correspondance V6, bilan initial | **FAITE** (commit « V7 phase 0 et 1 ») |
| 1 — fiche de décision groupée (D01–D19) | **FAITE, EN ATTENTE DE VOTRE VALIDATION** (`01-FICHE-DECISIONS.md`) |
| 2 — lots indépendants (L1, L6, L7, L8 hors décisions) | **EN COURS** — voir « Journal des lots » |
| Lots dépendants (L2–L5, parties de L3/L4/L7/L8) | **BLOQUÉS** jusqu'à validation des domaines D01–D19 |
| L9 — recette globale | à faire en dernier (ré-audit des 344 avec preuves) |

## Décisions

Aucune validation de domaine reçue à ce jour. Quand vous répondez à `01-FICHE-DECISIONS.md`, consigner ici domaine par domaine : `Dxx : VALIDÉ / MODIFIÉ / REPORTÉ / EXCLU` + options retenues + réponses.

## Blocages

- D01–D19 : validation métier (voir la fiche).
- Externes : fournisseur SMS/e-mail de production (D01, D10, D13), service de push (D18), IA (D04), contrat Notch Pay (prélèvement récurrent D05, remboursement API D17), avis juridique (D19).
- Environnement local : la base PostgreSQL locale s'arrête à chaque redémarrage du conteneur : `pg_ctlcluster 16 main start` (rôle `nevarys`, base `nevarys`, `max_connections=300`).

## Commandes de vérification (résultats de référence : 226 tests Django, 9 tests mobile)

```bash
pg_ctlcluster 16 main start
export DATABASE_URL=postgres://nevarys:nevarys-local@localhost:5432/nevarys DJANGO_SETTINGS_MODULE=nevarys.settings.test
uv run ruff check . && uv run ruff format --check . && uv run python manage.py check --fail-level WARNING && uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test --noinput
```

Audit navigateur : `bash scripts/responsive/serveurs.sh` puis `node scripts/responsive/audit.js var/responsive/fixtures.json var/…json` et `node scripts/responsive/parcours.js`. Exploration par rôle : `scripts/interface-audit/explorer.py`.

## Journal des lots

(à compléter à chaque lot : commit, éléments livrés, preuves, résultats de tests)

### Lot L6 — stock (session 1)
- Livrés (complet testé) : **W040** lots (vue globale), **W041** réservations, **W042** stock bas, **W043** ruptures, **W045** historique global des mouvements ; **W037** renforcé. Routes `/stock/mouvements/`, `/stock/reservations/`, `/stock/lots/` (permission `voir_stock`, lecture seule, pagination).
- Tests : `workshop/tests/test_stock_v7.py` (8). Captures : `docs/v7/captures/W040|W041|W045-*`.
- Garde-fous outils : `initialiser_registre.py` et `ecrire_bilan.py` refusent de réécrire sans `--force` (le registre est vivant, le bilan initial est figé).

### Lot L1 — confirmations (session 1)
- Livrés (complet testé) : **T007** modale, **T011** confirmation d'action, **T012** confirmation de retrait. Composant `data-confirmer` dans `static/js/menu.js` (dialog natif) appliqué à 6 actions sensibles de WORKSHOP.
- Tests : `workshop/tests/test_composants_v7.py` (5) ; navigateur : `node scripts/interface-audit/confirmation.js ../../var/responsive/fixtures.json` (8/8, idempotent).
