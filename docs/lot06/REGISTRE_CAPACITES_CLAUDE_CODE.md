# LOT 06 — Registre des capacités (nouveautés seulement ; référence : `docs/lot05/REGISTRE_CAPACITES_CLAUDE_CODE.md`)

Directive « qualité maximale, consommation minimale » (CLAUDE.md, DEC-345) : aucun réinventaire.

| Capacité | État | Usage au LOT 06 | Preuve |
|---|---|---|---|
| Sous-agent `general-purpose` (modèle Sonnet) | utilisé | 1 recherche (R11 prestataires de décaissement) ; 1 revue indépendante ciblée du diff financier / sécurité | `docs/lot06/recherches/R11_*`, `F_QA.md` §4 |
| pip-audit 2.10.1, bandit 1.9.4, detect-secrets 1.5.0, shellcheck-py 0.11.0.1 | installés (autorisation du propriétaire ; venv hors dépôt ; versions et hachages épinglés ; PyPI) et utilisés | scanners locaux | `scripts/lot06/outils/req.lock`, `F_QA.md` §3 |
| npm audit | utilisé (lecture) | audit des dépendances mobiles | R-68 |
| Playwright 1.63.0 + axe-core 4.10.3 + CDP | utilisés (existants) | parcours 10 largeurs, mesure LCP à froid | `scripts/lot06/` |
| PostgreSQL 16 (psql, pg_dump, pg_restore) | utilisés (existants) | répétition rôle SQL, sauvegarde, restauration | `scripts/lot06/copie_roles_restauration.sh` |
| semgrep, gitleaks, trivy, osv-scanner, lighthouse | NON installés | doublon (bandit), binaires hors registre de paquets, remplacé par Playwright + CDP | B-22 |
| Skills, plugins, MCP, hooks | non utilisés | aucun besoin ; hooks existants non modifiés ; aucune activation persistante | — |
| Agent Teams | non utilisé | non nécessaire | — |
| Prestataires de paiement (réels ou sandbox distants) | interdits, non utilisés | simulateur local seulement ; garde et test d'absence de sortie réseau | `payments/tests/test_lot06.py` |
