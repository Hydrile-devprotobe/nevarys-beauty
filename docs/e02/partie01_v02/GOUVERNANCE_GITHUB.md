# Protections GitHub disponibles (E02 V02 §11) — lecture seule du 2026-12-23

Dépôt privé d'un compte personnel. Aucun réglage modifié, aucun abonnement souscrit.

| Protection | Constat | Source |
|---|---|---|
| Protection de branche, règles (« rulesets ») | refusées : « Upgrade to GitHub Pro or make this repository public » (403) | API |
| Alertes Dependabot | désactivées ; gratuites pour un dépôt privé, **activables par le propriétaire** | API et documentation GitHub |
| Analyse de code (CodeQL) | non activée ; payante sur un dépôt privé | API |
| Détection de secrets GitHub | état non lisible d'ici ; payante sur un dépôt privé | accès refusé |
| Permissions des Actions, environnements, variables | non lisibles d'ici | accès refusé |

Branche par défaut : `claude/nevarys-cameroun-b2c-fnskkl`.

## Ce qui est déjà en place sans abonnement

`CODEOWNERS` (signale, n'impose pas), CI sur chaque envoi, actions épinglées par SHA et permissions déclarées dans les
workflows, images de production jamais publiées par la CI de branche.

## À la main du propriétaire, sans coût

1. Activer les alertes Dependabot (Settings → Advanced Security).
2. Vérifier la double authentification du compte GitHub.
3. Ne jamais fusionner sans une CI verte sur le commit exact (règle non imposable sur cette offre).
