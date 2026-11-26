# Refonte responsive — documentation

Commencer par [00-SYNTHESE-RESPONSIVE.md](00-SYNTHESE-RESPONSIVE.md), puis [15-RAPPORT-FINAL.md](15-RAPPORT-FINAL.md).

Captures (sans données personnelles, comptes et commandes fictifs) : `captures/beauty`, `captures/workshop`, `captures/mobile` ; suffixes `_avant` / `_apres` ; `_web-expo` pour l'application rendue par react-native-web.

## Rejouer l'audit

Prérequis : PostgreSQL local jetable (`max_connections` ≥ 200), Playwright et Chromium disponibles dans l'environnement (pas une dépendance du projet).

```bash
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings uv run python manage.py migrate
```

```bash
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings uv run python manage.py shell -c "exec(open('scripts/responsive/donnees_audit.py').read())"
```

```bash
scripts/responsive/serveurs.sh
```

```bash
cd scripts/responsive && DEPOT=../.. node audit.js ../../var/responsive/fixtures.json ../../var/responsive/apres.json
```

```bash
cd scripts/responsive && node parcours.js ../../var/responsive/parcours.json
```

```bash
python3 scripts/responsive/synth.py var/responsive/apres.json
```
