# LOT 07 — Registre des capacités (nouveautés seulement ; référence : `docs/lot06/REGISTRE_CAPACITES_CLAUDE_CODE.md`)

| Capacité | État | Usage au LOT 07 | Preuve |
|---|---|---|---|
| Sous-agent `general-purpose` (revue indépendante, lecture seule) | utilisé (1) | revue ciblée du diff `cd26023..HEAD` financier / sécurité : 0 bloquant, 4 importants et 6 mineurs, tous traités | `F_QA.md` §3 |
| pip-audit 2.10.1, bandit 1.9.4, detect-secrets 1.5.0, shellcheck 0.11 | réutilisés (venv du LOT 06, hors dépôt) | une passe : 0 vulnérabilité Python, bandit 0 élevé (4 moyens inchangés et justifiés), 0 secret, 0 avertissement shell | `F_QA.md` §2 |
| npm audit (mobile) | utilisé | 8 → 0 vulnérabilité (R-68) | `F_QA.md` §2 |
| Playwright 1.63.0 + axe-core 4.10.3 + CDP | réutilisés | parcours 70 contrôles, clavier/focus/zoom (nouveau script), LCP à froid | `scripts/lot06/`, `scripts/lot07/` |
| gunicorn + `scripts/charge.py` | réutilisés | charge locale limitée (20 utilisateurs virtuels) | `scripts/lot07/charge_locale.sh` |
| coverage.py 7.17.4 | réutilisé | couverture par module (branches) | `F_QA.md` §4 |
| semgrep, gitleaks, trivy, lighthouse | NON installés | doublons ou binaires hors registre (B-22) | — |
| Skills, plugins, MCP, hooks, Agent Teams | non utilisés | aucun besoin ; aucune activation persistante ; aucune modification de hook | — |
| Prestataires de paiement (réels ou sandbox) | interdits, non utilisés | simulateur local seulement ; absence de sortie réseau testée | `payments/tests/test_lot06.py` |
| Métriques de consommation (jetons, coût) | NON MESURÉ | aucune mesure vérifiée disponible dans la session | — |
