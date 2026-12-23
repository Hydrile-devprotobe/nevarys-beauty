# Architecture : cycles d'import, dépendances, duplications et responsabilités (E02 V02 §1)

Analyse statique, rejouable avec `python scripts/e02/graphe_imports.py --details` et
`python scripts/e02/duplications.py`. V01 = commit `a332e0d`. 29 applications locales installées (le paquet
`nevarys` est compté en plus par l'outil, soit 30).

## Cycles d'import

| Mesure | V01 | V02 |
|---|---|---|
| Imports entre applications au chargement | 149 | 127 |
| Paires réciproques au chargement | 16 | **0** |
| Paires réciproques, imports tardifs compris | 35 | 20 |
| Imports entre applications, tardifs compris | 196 | 180 |

`core/tests/test_architecture.py` interdit tout cycle au chargement et fige les 20 paires restantes : en ajouter
une fait échouer la suite.

## Les 20 paires restantes

Dans chacune, au moins un sens est un import **tardif** (dans une fonction) : aucune ne peut bloquer le démarrage.
Elles sont conservées parce que les rompre demande de changer un flux métier, pas de déplacer un fichier.

| Famille | Paires | Pourquoi elles restent | Pour les rompre |
|---|---|---|---|
| Journal et file d'envoi (`operations`) | accounts, boxes, customers, messaging, orders, reservations | `operations` fournit le journal d'audit et la file d'envoi à tous ; ses tâches rappellent ensuite chaque domaine | registre de gestionnaires déclarés par chaque application |
| Commande et argent | orders ↔ payments, giftcards ↔ orders, giftcards ↔ payments, loyalty ↔ payments | un paiement confirmé agit sur la commande, la carte et la fidélité, et inversement à l'annulation | événements de domaine ; touche aux flux financiers, à arbitrer |
| Avantages | loyalty ↔ promotions, customers ↔ loyalty, core ↔ promotions, promotions ↔ reservations | calcul du prix et des avantages croisé entre les domaines | service de tarification unique |
| Affiliation | affiliation ↔ commissions, affiliation ↔ reservations, commissions ↔ retraits | attribution, commission et retrait forment une même chaîne comptable | à traiter avec le registre comptable, pas avant |
| Catalogue | catalog ↔ media, catalog ↔ orders, campaigns ↔ media | droits d'accès aux médias et ventes par fiche | interfaces de lecture dans `catalog` |

Priorité proposée : `operations`, qui retirerait 6 paires sans toucher à un calcul financier. **Non fait en V02.**

## Dépendances

- `core` dépendait de 16 applications, il dépend de 5 (`entreprise`, `operations`, `orders`, `payments`,
  `promotions`) : les vues publiques et la composition des écrans sont passées dans `storefront` et `customers`.
- En contrepartie, `storefront` passe de 14 à 21 applications importées. C'est assumé : c'est la couche de
  présentation BEAUTY, comme `workshop` (25) pour l'atelier. Le couplage n'a pas disparu, il est placé au bon niveau.
- Les plus importées : `operations` (24), `orders` (19), `catalog` (15), `core` (12), `customers` (11).

## Duplications

- Aucune paire de fonctions identiques (au moins 5 instructions, docstring ignorée) sur 864 fonctions. L'outil ne
  voit pas les copies retouchées ni les répétitions dans les gabarits.
- Doublon connu : `affiliation.LimiteAffilie` et `customers.LimiteClient` sont deux compteurs de même nature.
  Les fusionner demande une migration de données : **non fait**.

## Responsabilités et taille

Quatre modules dépassent 800 lignes : `reservations/services.py` (1 312), `retraits/services.py` (1 016),
`commissions/services.py` (1 008), `customers/services.py` (887) ; `workshop/sections.py` suit (831). Ils portent
des transactions et un ordre de verrous : les découper sans besoin fonctionnel apporte plus de risque que de gain.
**Non fait.**

## Ce qui a été préservé

Routes, permissions, exemptions CSRF, modèles, migrations et API comparés automatiquement avant et après les
déplacements (`scripts/e02/contrats.py`) ; suite complète verte.
