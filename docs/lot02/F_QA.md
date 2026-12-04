# LOT 02 — Phase F : QA, sécurité, performance, CI navigateur

Date : 2026-12-04. Environnement : poste de développement (conteneur), PostgreSQL 17 local, données
fictives. Aucun déploiement, aucun service externe.

## Job CI navigateur (R-42)

Job `navigateur` dans `.github/workflows/ci.yml` : service PostgreSQL 17 jetable, dépendances figées
(`uv sync --frozen`, `npm ci` sur `scripts/lot02/package-lock.json`), Chromium installé par Playwright,
exécution de `scripts/lot02/parcours.sh` :

- parcours client (fiche → formulaire → erreurs → envoi → confirmation → suivi → annulation) à 320,
  375, 768, 1024, 1440 et 1920 px ;
- parcours WORKSHOP (connexion d'un compte de recette fictif au mot de passe aléatoire propre à
  l'exécution, file, fiche, rappel, confirmation, nouveau lien ouvert côté client, saisie assistée,
  réglages) à 1440 et 375 px ;
- à chaque état : débordement horizontal nul, axe-core 4.10.3 (WCAG 2.0/2.1/2.2 A et AA) sans
  violation, aucune erreur de console ;
- en fin : `verifier_invariants()` sans écart.

La MFA WORKSHOP est désactivée pour ce seul serveur local de recette (`NEVARYS_MFA_OBLIGATOIRE=0`,
refusé en production par les réglages). Aucun secret : les mots de passe sont générés à l'exécution.
Captures publiées en artefact de run (7 jours), jamais ailleurs.

Résultat local : BEAUTY OK aux 6 largeurs, WORKSHOP OK à 1440 et 375 px, 0 violation axe,
invariants OK.

## Performance

`scripts/lot02/perf.py` (bibliothèque standard), Gunicorn local 2 workers, réglages locaux, base
jetable contenant ~450 demandes (40 actives), 100 requêtes séquentielles par page :

| Page | p50 | p95 | max |
|---|---|---|---|
| BEAUTY fiche produit (bouton de réservation) | 52,5 ms | 70,1 ms | 74,5 ms |
| BEAUTY formulaire | 24,8 ms | 31,2 ms | 135,5 ms |
| BEAUTY envoi d'une demande (création, verrous, stock) | 36,9 ms | 47,9 ms | 54,6 ms |
| BEAUTY suivi (session) | 18,7 ms | 22,6 ms | 26,2 ms |
| WORKSHOP file (30 par page) | 38,4 ms | 50,7 ms | 95,5 ms |
| WORKSHOP fiche | 26,8 ms | 34,9 ms | 43,0 ms |
| WORKSHOP réglages | 58,4 ms | 66,9 ms | 97,4 ms |

p95 le plus élevé : 70,1 ms, objectif < 500 ms atteint **dans ces conditions**. Limites : un seul
client séquentiel (latence, pas tenue en charge), poste de développement, base locale sans réseau ;
ce ne sont pas des mesures de production. La tenue sous concurrence est couverte fonctionnellement
par `reservations/tests/test_concurrence.py` (phase C), pas en débit.
