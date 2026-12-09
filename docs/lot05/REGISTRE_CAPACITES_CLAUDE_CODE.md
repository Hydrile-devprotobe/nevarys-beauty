# LOT 05 — Registre des capacités Claude Code (directive permanente, DEC-332)

Date : 2026-12-09. Branche `claude/nevarys-cameroun-b2c-fnskkl`. Rédigé par le coordinateur (agent IA) ; ce registre
n'est pas une revue indépendante. Aucun secret n'a été lu ni recopié ; seuls des noms de fichiers ou d'outils figurent ici.

Légende des états : **installé** (présent dans l'environnement) · **activé** (chargé dans la session) · **accessible**
(appelable sans nouvelle autorisation) · **autorisé** (compatible avec le mandat) · **testé** (opération minimale non
destructive exécutée) · **utilisé** (employé pour une tâche du LOT 05, avec preuve). Une capacité découverte n'est jamais
présentée comme utilisée.

## 1. Inventaire vérifié

Vérifications réellement faites : listage de `~/.claude/` (noms seulement), clés de `~/.claude/settings.json` (seule
`modelSettings` est présente : aucun hook ni permission déclarés dans ce fichier), `command -v` sur les outils en ligne
de commande, versions (`uv --version`, `ruff --version`, `coverage --version`, `psql --version`, versions des paquets
Node `playwright` et `axe-core`), liste des outils exposés à la session.

| Catégorie | Élément | Installé | Accessible | Autorisé | Testé | Utilisé au LOT 05 |
|---|---|---|---|---|---|---|
| Agents | `general-purpose` (sous-agents) | oui | oui | oui | oui | **oui** : 6 recherches (R5–R10), 1 nouvel essai R6, 5 revues indépendantes |
| Agents | `web-fetch`, `Explore`, `Plan`, `claude-code-guide`, `statusline-setup` | oui | oui | oui | non | non (recherches confiées à `general-purpose` ; pas de besoin de planification séparée) |
| Agents | Agent Teams | non vérifié comme disponible | — | — | non | non |
| Outils | Bash, Read, Write, Edit, Grep, Glob | oui | oui | oui | oui | **oui** (code, tests, scripts) |
| Outils | Monitor, TaskCreate/TaskUpdate, ToolSearch, SendUserFile | oui | oui | oui | oui | **oui** (suivi, livraison du rapport) |
| Outils | SendMessage (relance d'agents) | oui | oui | partiellement | oui | **oui** ; deux relances refusées par le contrôle automatique (voir §4) |
| Outils | WebFetch / WebSearch (session principale) | oui | WebFetch : échec DNS des hôtes hors liste | — | oui | indirectement, par les agents de recherche |
| Skills | `security-review`, `code-review`, `simplify`, `run`, `init`, `loop`, `update-config`, `fewer-permission-prompts`, `claude-api`, `dataviz`, `artifact-*`, `plugin-authoring`, `session-start-hook`, `anthropic-skills:*` (docx, pdf, pptx, xlsx, deep-research…), `threejs-skills:*` | oui (listés) | oui | oui | non | **non** (voir §3) |
| Plugins | `~/.claude/plugins` (dossiers `store`, `synced`) ; skills `threejs-skills` et `anthropic-skills` issus de plugins | oui | oui | oui | non | non |
| Hooks | `~/.claude/stop-hook-git-check.sh`, `~/.claude/user-prompt-submit-reply-reminder.py` (noms seulement) | oui | s'exécutent d'eux-mêmes | oui | — | actifs ; non modifiés (interdit par la politique de la session) |
| MCP | `claude-code-remote` (environnement, documentation, sessions) | oui | oui | oui | oui | **oui** : `get_environment`, `update_environment` (ajout d'hôtes de recherche approuvé par le propriétaire) |
| MCP | GitHub (`mcp__github__*`) | oui (selon la session) | oui | oui | oui | **oui** : suivi des exécutions CI de la branche |
| MCP | Supabase, Vercel | oui | oui | **non** pour le LOT 05 (cloud reporté au LOT 08) | oui, lecture seule (listes d'organisations et de projets, 2026-12-04, avant le LOT 05) | non |
| MCP | Gmail, Google Calendar/Drive/Docs/Sheets/Slides, Figma, Claude Docs, T3 Code | listés dans la session | oui | **non** (notification réelle, données personnelles ou hors périmètre) | non | non |
| CLI | `uv` 0.11.32, `ruff` 0.17.6, `coverage` 7.17.4, PostgreSQL 16.15 (`psql`, `pg_dump`, `pg_restore`), `git`, `node`/`npm`, Playwright 1.63.0, axe-core 4.10.3 | oui | oui | oui | oui | **oui** |
| CLI | `gh` | oui | `gh api` seulement | oui | non | non (MCP GitHub utilisé) |
| CLI sécurité | `pip-audit`, `bandit`, `semgrep`, `gitleaks`, `trivy`, `osv-scanner`, `shellcheck`, `lighthouse` | **absents** | — | installation soumise à autorisation | `command -v` : absents | non |
| CI/CD | `.github/workflows/ci.yml` (lint, format, check, migrations, tests PostgreSQL 17, couverture, navigateur, mobile, déploiement) | oui | oui | oui | oui | **oui** (preuve CI sur le commit final) |

## 2. Matrice d'affectation (mission → ressource → résultat → preuve)

| Phase | Mission | Ressource | Résultat attendu | Preuve |
|---|---|---|---|---|
| A | Inventaire, directive permanente | Bash, Read ; CLAUDE.md | registre, directive persistée | `CLAUDE.md`, ce fichier, DEC-332 |
| A | R-53 récupération / vérifications | Agent R8 (16 docs) ; code ; tests | canaux simulés, jetons HMAC | `affiliation/recuperation.py`, `affiliation/tests/test_lot05.py` |
| A | R-60 réseau lent | Agent R10 (18 docs) ; Playwright + CDP | mesure reproductible | `scripts/lot05/perf_reseau_lent.{sh,js}` |
| B | Dossier d'arbitrage | Agents R5 (13), R7 (11) ; R6 (0) | questions, alternatives, exemples fictifs | `docs/lot05/B_DOSSIER_ARBITRAGE_COMMISSIONS.md` |
| C | Ledger partie double | Agent R9 (18 docs) ; PostgreSQL | append-only, équilibre différé, idempotence | `commissions/`, `test_ledger.py`, `test_proprietes.py`, `test_concurrence.py` |
| D | Écrans WORKSHOP et affilié | code ; Playwright + axe-core | 7 rubriques, 10 largeurs | `scripts/lot05/parcours.sh`, `commissions_lot05.js` |
| E | Rapprochement, contrat LOT 06 | code ; doc | lecture seule, arrêt sûr | `commissions/rapprochement.py`, `docs/lot05/E_RAPPROCHEMENT_ET_CONTRAT_LOT06.md` |
| F | Revues indépendantes | 5 agents distincts (sécurité, architecture/concurrence, comptabilité, fraude, UX/QA), auteurs ≠ relecteurs | constats classés | `docs/lot05/F_QA.md` §4 |
| F | Migrations | `pg_dump`/`pg_restore`, Django | répétition avec retour arrière | `scripts/lot05/migration_copie.sh` |
| F | Couverture, tests PostgreSQL | coverage, PostgreSQL 16 local, CI PostgreSQL 17 | ≥ 91 % global, ≥ 95 % chemins critiques | `docs/lot05/F_QA.md` §2 |

## 3. Capacités pertinentes non utilisées (justification)

- **Skill `security-review` / `code-review`** : ils portent sur l'écart avec la branche principale, qui couvre tous les lots
  depuis le LOT 00 (diff très large, coût élevé, doublon avec les cinq revues indépendantes ciblées sur `6c04574..HEAD`).
- **Analyseurs `pip-audit`, `bandit`, `semgrep`, `gitleaks`, `trivy`** : absents ; leur installation (même éphémère via
  `uvx`/`npx`) ajoute une dépendance tierce non autorisée explicitement → NON FAIT, à décider par le propriétaire.
- **Lighthouse** : absent ; la mesure LCP/CLS est faite par Playwright + Chrome DevTools Protocol (même moteur).
- **Supabase, Vercel, Google, Gmail, Figma** : hors mandat (cloud reporté au LOT 08 ; aucune notification ni donnée réelle).
- **Agent Teams** : non vérifié comme disponible ; le parallélisme a été obtenu par des sous-agents en arrière-plan.

## 4. Incidents et limites (aucun contournement)

- WebFetch de la session principale : échec DNS (`ENOTFOUND`) des hôtes hors liste ; l'ajout d'hôtes a été proposé et
  approuvé par le propriétaire (`update_environment`) ; certains hôtes restent bloqués (B-18).
- Trois actions ont été **refusées par le contrôle automatique** de la session et n'ont pas été contournées : la relance
  de l'agent R6 par message, le lancement d'un nouvel agent R6, et un message proposant à l'agent R9 une autre méthode
  de lecture (outil en ligne de commande). R6 reste à 0 document lu :
  **non conforme** au seuil de 10 documents.
- Les revues sont faites par des agents IA : elles ne remplacent ni un expert-comptable, ni un avocat, ni un auditeur
  de sécurité, ni un test humain.
