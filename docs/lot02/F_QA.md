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

Une seule erreur de console est tolérée : `InvalidStateError: Transition was aborted because of invalid state`,
émise par Chromium quand une transition de page CSS (`@view-transition`, amélioration progressive, aucun script
du site) est interrompue par une navigation rapide. Observée une fois en CI (run 47247154786, 320 px), sans
effet pour l'utilisateur. Toute autre erreur de console ou de page fait échouer le job.

La MFA WORKSHOP est désactivée pour ce seul serveur local de recette (`NEVARYS_MFA_OBLIGATOIRE=0`,
refusé en production par les réglages). Aucun secret : les mots de passe sont générés à l'exécution.
Captures publiées en artefact de run (7 jours), jamais ailleurs.

Résultat CI : job vert sur le run 47245316735 (0b31549). Résultat local : BEAUTY OK aux 6 largeurs, WORKSHOP OK à 1440 et 375 px, 0 violation axe,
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

## Revues indépendantes (agents IA, pas un audit humain)

Deux revues en lecture seule du diff `cdc9cd3..HEAD` par des sous-agents (modèle de langage) : une revue
sécurité, une revue d'exactitude. **Ce ne sont pas des audits humains** ; elles complètent, sans les
remplacer, une revue humaine qui reste à faire avant toute mise en production.

| Constat (source) | Gravité annoncée | Vérifié | Suite |
|---|---|---|---|
| Limiteur réseau sur `REMOTE_ADDR` : derrière Caddy, un seul compteur pour tout le site (les deux) | haute | oui | corrigé : `core.reseau.ip_client` + IPv6 regroupée par /64 (`securite.reseau_de`) |
| POST soumis à `reservable()` : le rejeu de la dernière unité répondait 404, un stock épuisé aussi (exactitude) | haute | oui | corrigé : en POST seul le service tranche (rejeu 303, stock 409) |
| Une demande en erreur bloquait toute la passe d'expiration (exactitude) | moyenne | oui | corrigé : erreur isolée par demande, journal ERROR, compteur `resa_expiration_erreurs` |
| Jour absent des horaires affichés au client (exactitude) | moyenne | oui | corrigé : `PlageHoraire.libelle_jour` |
| Rejeu d'une demande terminée : session écrasée, suivi perdu (exactitude) | moyenne | oui | corrigé : 409 explicite, session intacte |
| Jeton de suivi en clair dans `django_session` (sécurité) | moyenne | oui | corrigé : la session ne garde que la clé du `JetonSuivi` ; jeton brut retiré après le premier affichage |
| Blocage du stock par des demandes fictives (sécurité) | moyenne | oui | **ouvert (R-45)** : seuils métier à décider, voir ci-dessous |
| Accusés envoyés à des adresses non vérifiées (sécurité) | basse | oui | corrigé : quota par adresse sur 24 h (`NEVARYS_RESA_ACCUSES_PAR_JOUR`, défaut 3) |
| Jeton dans le journal `django.request` (404) (sécurité) | basse | oui | corrigé : filtre `core.journal.FiltreSansSecret` sur la console ; masque aussi le jeton de suivi de commande qui apparaissait dans un journal CSRF (antérieur au LOT 02) |
| Rejeu sans limite (nouveau jeton à chaque rejeu) (sécurité) | basse | oui | corrigé : le rejeu passe par le limiteur réseau |
| Lien privé réaffiché toute la session (sécurité) | basse | oui | corrigé : affiché une fois |
| `annuler` d'une demande échue la passait en « annulée » (exactitude) | basse | oui | corrigé : elle est expirée, refus levé après validation |
| Plafond par numéro remis à zéro par une rotation de clé (exactitude) | basse | oui | corrigé : comptage sur toutes les clés acceptées ; anciennes clés < 32 caractères ignorées |
| Battement écrit malgré l'échec de l'expiration (exactitude) | basse | oui | corrigé : battement seulement si tout le passage réussit |
| 500 sur plage non numérique, page énorme (les deux) | info / basse | oui | corrigé |
| N+1 dans les réglages (exactitude) | basse | oui | atténué : marché calculé une fois ; reste une requête de prix par variante (200 au plus) |
| Codes HTTP « occupé » / « idempotence » (exactitude) | basse | oui | corrigé : 503 / 409 |
| Prix promotionnel de la fiche ≠ prix figé de la demande (exactitude) | basse | oui | **limite documentée** : l'application des promotions aux réservations est une décision commerciale, non prise ici ; le formulaire affiche le prix retenu |
| Actions CI référencées par tag (sécurité) | info | oui | inchangé, cohérent avec le reste du fichier |

Chaque correction a un test de non-régression (`reservations/tests/test_revues_f.py`).

### R-45 (ouvert) : blocage du stock par des demandes fictives

Une demande ne coûte rien et le numéro n'est pas vérifié. Bornes actuelles : limite par réseau et par
heure, 3 demandes actives par numéro, quantité maximale par demande, détention de 4 h (hypothèses pilotes).
Un acteur disposant de plusieurs réseaux peut encore retenir une part du stock vendable. Mesures possibles,
**à décider par la direction** (seuils métier, aucun fixé ici) : part maximale du disponible d'une
variante détenable par des demandes, plafond de demandes actives par réseau, quantité maximale plus basse,
alerte WORKSHOP au-delà d'un taux de détention, activation pilote sur un sous-ensemble d'articles.
Garde-fou existant : le parcours reste désactivé par défaut (drapeau en base, historisé) et le retour
arrière rend tout le stock détenu.

## Suite complète après corrections

1107 tests OK (452 s, PostgreSQL 17 local), couverture globale 93 % (seuil CI 85 %), code des réservations
(`reservations/*`, `workshop/reservations.py`) 96 %. `ruff check .` et `ruff format --check .` : OK.
