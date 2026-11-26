# Rapport de non-régression

| Domaine | Vérification | Résultat |
|---|---|---|
| Routage par hôte | 54 pages servies sur `beauty.localhost` et `workshop.localhost` ; pages 404 attendues | OK, aucun changement de code de routage |
| Permissions WORKSHOP | menu mobile alimenté par les mêmes sections autorisées côté serveur ; tests d'accès Django | OK (202 tests) |
| Second facteur, sessions | écrans de vérification et d'enrôlement audités avec MFA exigé ; tests `accounts` | OK, aucun changement |
| CSRF | formulaires inchangés ; aucun style ni script en ligne (CSP `'self'` intacte) | OK |
| Prix, stock, réservations, transactions | aucun code Python métier modifié ; parcours d'achat complet rejoué à 360 px | OK |
| Paiements, webhooks, idempotence, remboursements, rapprochement | aucun code modifié ; tests `payments` | OK |
| Audit (journal) | aucun code modifié | OK |
| API mobile | aucun changement de contrat ; tests `api.unit.test.ts` | OK |
| Migrations | aucune (`makemigrations --check`) | OK |
| Statiques de production | manifeste à empreintes généré, `url()` résolues | OK |
| Compose, Caddy, scripts de déploiement | non modifiés | OK (validés par la CI à l'envoi) |
| Administration Django | gabarit `base_site.html` = copie conforme de Django 5.2 + une feuille de style | OK, connexion et protections inchangées |
| Fonctionnement sans JavaScript | menus visibles, ajout au panier fonctionnel | OK |

## Régression détectée et corrigée pendant le chantier

Une accolade orpheline, introduite en restructurant le CSS, invalidait la règle `@media (min-width: 900px)` : la barre latérale WORKSHOP s'empilait au-dessus du contenu sur ordinateur. Détectée par la revue des captures à 1 024 px, corrigée, puis contrôlée par une analyse du CSS dans le moteur du navigateur (458 règles, accolades équilibrées) et par l'audit complet relancé.
