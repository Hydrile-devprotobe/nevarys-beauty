# Audit de complétude des interfaces (V6, novembre 2026)

État des lieux vérifiable de NÉVARYS (BEAUTY, WORKSHOP, application mobile), puis complément des interfaces manquantes ou partielles **du périmètre déjà autorisé**, dans le langage visuel Imperial Nocturne déjà réalisé (V5). Aucun déploiement, aucun push, aucun paiement réel.

| Fichier | Contenu |
|---|---|
| [00-BILAN.md](00-BILAN.md) | Bilan chiffré initial / final, créés / corrigés / préservés, statut de clôture |
| [01-ETAT-INITIAL.md](01-ETAT-INITIAL.md) | Méthode, architecture vérifiée, constats avant modification |
| [inventaire.csv](inventaire.csv) | Une ligne par interface ou état significatif (98 lignes, 21 colonnes) |
| [02-ROUTES-ET-PARCOURS.md](02-ROUTES-ET-PARCOURS.md) | Cartographie des routes par hôte et par rôle, parcours métier |
| [03-MATRICE-REFERENCES.md](03-MATRICE-REFERENCES.md) | 29 références Stitch → lignes de l'inventaire |
| [04-DESIGN-SYSTEM.md](04-DESIGN-SYSTEM.md) | Référentiel commun et composants ajoutés |
| [05-BACKLOG.md](05-BACKLOG.md) | Plan P0–P3, dépendances, état |
| [06-TESTS-ET-PERFORMANCE.md](06-TESTS-ET-PERFORMANCE.md) | Commandes, résultats, mesures |
| [07-ECARTS-ET-ARBITRAGES.md](07-ECARTS-ET-ARBITRAGES.md) | Ce qui relève d'une décision métier |
| [08-CHANGELOG.md](08-CHANGELOG.md) | Fichiers modifiés |
| [09-RECETTE-ET-ROLLBACK.md](09-RECETTE-ET-ROLLBACK.md) | Procédure de recette et retour arrière |
| `captures/avant`, `captures/apres` | Écrans modifiés, avant et après (données fictives) |

## Rejouer l'état des lieux

Base locale **jetable** uniquement (jamais recette ni production) :

```bash
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings NEVARYS_MFA_OBLIGATOIRE=0 uv run python manage.py shell -c "exec(open('scripts/interface-audit/explorer.py').read())"
```

Le script parcourt en GET chaque route accessible, en anonyme sur BEAUTY puis avec chaque rôle WORKSHOP (Direction, Catalogue et Communication, Logistique), et écrit `var/interface-audit/exploration.json` : code HTTP, gabarits rendus, liens internes, formulaires, liens `#`, mentions d'attente, contrôles inactifs. Les autres vérifications sont décrites dans [06-TESTS-ET-PERFORMANCE.md](06-TESTS-ET-PERFORMANCE.md).
