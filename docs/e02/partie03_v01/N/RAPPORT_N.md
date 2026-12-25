# E02-N — Excellence technique et documentation

Environnement : conteneur local à 4 processeurs, PostgreSQL 17.12, données fictives. Aucune migration, aucune
dépendance ajoutée, aucun fichier de style, de script de page ou de police modifié.

## N01 — Dette d'architecture (R-115)

La file de messages importait six applications pour fabriquer leurs courriels. Chacune inscrit désormais sa fabrique
au démarrage (`operations/outbox.py`). Paires réciproques : **20 → 14** ; la file ne dépend plus que de `core`.
Gardes : `core/tests/test_architecture.py`, `operations/tests/test_e02_n_outbox.py`. Coût : une inscription par
application ; un message sans fabrique inscrite ferait échouer son envoi (gardé par le test). Retour arrière : un commit.
Les 14 paires restantes sont conservées : les lever demanderait de déplacer des règles métier.

## N02 — Requêtes et concurrence

Cinq pages WORKSHOP faisaient une ou plusieurs requêtes par ligne. Mesures avec 1 puis 6 éléments de chaque
(`REQUETES_WORKSHOP.csv`) : après correction, les 129 pages sans paramètre ont un nombre de requêtes qui ne croît plus
(`workshop/tests/test_e02_n_requetes.py`). Les valeurs affichées sont les mêmes ; la vente continue de relire le stock
en base. Le comptage groupé des promotions est comparé au comptage unitaire par un test.
Limite : `GET /api/subscriptions` reste proportionnel au nombre d'abonnements (R-150, synchronisation sous verrou ;
pagination à arbitrer). Aucun index ni migration ajouté.

**R-106 (budget global du limiteur, 8 processus, 25 000 identités)** : identités connues 1 958 op/s (p95 6 ms),
créations 284 op/s (p95 58 ms), même identité 856 op/s, refus 7 926 op/s ; aucune indisponibilité, budget exact,
limites inchangées. Mesure de conteneur, pas de la machine cible. La création d'identités reste sérialisée.

## N03 — Budgets et affichage

Aucun style, script de page ou police modifié depuis la référence `06f00b3` (une ligne de gabarit et deux fichiers
mobiles changés en phases K et L). Les budgets 24/24 sont **à remesurer sur le commit final (recette E02-O)**.
R-134, R-135, R-136, R-139, R-140, R-141, R-142, R-143, R-144, R-146 : **inchangés** (appareils et navigateurs réels
non disponibles ; arbitrages graphiques et de budget au propriétaire).

## N04 — Contrôles navigateur (R-145, R-147)

`scripts/e02/controles_navigateur.sh --mobile` enchaîne en local `gestes.js`, `barres.js`, `tables.js` et la recette
mobile `natif.js` avec son audit d'accessibilité, sur des bases jetables. Résultat : 0 geste perdu, 0 recouvrement,
155 pages et 97 tableaux empilés sans constat, 34 écrans mobiles et 333 éléments sans défaut.
R-145 et R-147 : **partiellement traités** — exécution en une commande, mais toujours hors CI distante.
Proposition (non faite) : un travail dans `ci.yml` lançant ce script. B-35 : contrôle compensatoire décrit dans
`DOCUMENTATION_TECHNIQUE.md` § 8.

`scripts/e02/controles_locaux.sh` réunit les cinq travaux de la CI (mêmes commandes) ; le workflow le signale en
commentaire et un test empêche les deux de diverger (`core/tests/test_e02_n_ci_local.py`).

## N05 — Documentation

- `DOCUMENTATION_TECHNIQUE.md` (architecture, API, flux, menaces, exploitation, secrets, migrations, tests,
  accessibilité, licences, risques, responsabilités).
- `INVENTAIRE_LICENCES.csv` : 542 paquets (`scripts/e02/licences.py`) ; licences déclarées, sans avis juridique.
- Cinq CSV mal formés corrigés sans changer leur contenu (séparateurs non protégés, deux tableaux dans un fichier,
  ligne de description en tête) ; `core/tests/test_e02_n_csv.py` vérifie désormais tous les CSV de `docs/`.
- Procédure de rotation complétée pour la clé des réservations.

## Non fait

Ajout des contrôles au workflow (accord du propriétaire) ; relecture indépendante de la documentation ; mesures sur la
machine cible ; suppression des 14 paires restantes.
