# E02-O — Recette globale, notation et livraison

Environnement : conteneur local à 4 processeurs, PostgreSQL 17.12, Chromium sans affichage, données fictives.
CI distante **non exécutée** (facturation, B-39) : aucun résultat distant n'est revendiqué.

## 1. Commit et méthode

- Base : `06f00b39fdd8395af5f9682476aec90c9ca12fa6`. Commit livré : voir `00_INDEX.txt` du dossier remis.
- La chaîne complète (`scripts/e02/controles_locaux.sh`, les cinq travaux de la CI) est rejouée sur le commit livré.
- Recette navigateur, mobile, image, sauvegarde et charge : commits indiqués en tête de chaque preuve.
- Contrôles statiques, contrats, droits, rejeu hostile et scans : `f0bbb16`. Mutations : `542ec4d`.
- Recette navigateur (accessibilité, zoom, recouvrements, thèmes, mouvement, parcours, zones) : `f08dd47`.
- Budgets, réservation, passkeys, mobile, image, topologie, restauration, charge et zones sur base neuve : `0bee6be`.
- Depuis `f0bbb16`, le seul changement du produit est une condition dans `core/middleware.py` (plus d'identifiant de
  requête sur les fichiers statiques). Le reste porte sur des tests, des scripts de contrôle local, un commentaire du
  workflow et des documents. Les contrôles antérieurs n'en dépendent pas : ils ne sont pas rejoués, hors la chaîne
  complète.
- Trois contrôles de la recette ont d'abord été mal exécutés, puis refaits : la comparaison de pixels lancée sans numpy
  (`ecart_pixels.txt` garde l'échec ; remplacée par la comparaison sur les mêmes données) ; une partie du script de
  recette modifiée pendant son exécution (contrôles restants relancés) ; le relevé Debian lancé sans la liste des
  bibliothèques chargées (refait).

## 2. Résultats

Les preuves citées sont dans `preuves/` du dossier remis.

| Contrôle | Résultat | Commit | Preuve |
|---|---|---|---|
| Lint, format, contrôles Django, migrations, shellcheck, compose, caddy | réussis | `f0bbb16` | `statique/` |
| Suite Django sur PostgreSQL | 2 082 tests, 0 échec, 1 ignoré, couverture 93 % | `f0bbb16` | `tests/suite.txt` |
| Contrats publics et droits | identiques à la base, hors 2 commandes d'administration ajoutées ; 4 345 et 780 réponses sans différence | `f0bbb16` | `contrats/` |
| Rejeu hostile | 2 216 requêtes, 0 erreur serveur, 0 réflexion | `f0bbb16` | `securite/hostile.txt` |
| Dépendances | `pip-audit` : Pillow CVE-2026-137940 seul (R-113) ; `npm audit` : rien ; bandit : 0 élevé | `f0bbb16` | `securite/` |
| Secrets (arbre et historique) | 7 signalements nouveaux, tous faux positifs (valeurs fictives) | `0bee6be` | `securite/` |
| Défauts volontaires | 20 injectés, 20 détectés | `542ec4d` | `tests/mutations.txt` |
| Accessibilité automatique (axe) | 144 contrôles, 0 échec | `f08dd47` | `navigateur/axe_24x6.txt` |
| Zones contractuelles | 323/323 présentes, 316 à IoU ≥ 0,5 ; même résultat sur base neuve | `f08dd47`, `0bee6be` | `fidelite/` |
| Budgets, 5 modes × 2 thèmes | 24/24 au script ; écart intermittent en thème Quiet (voir section 3) | `0bee6be` | `performance/` |
| Mesures de laboratoire, profil sévère | LCP ≤ 3 668 ms, CLS ≤ 0,031, TBT ≤ 69 ms | `0bee6be` | `performance/` |
| Mobile | types, 67 tests, 3 exports ; rendu web 39/39, quatre fois | `0bee6be` | `mobile/` |
| Image de production locale | construite, saine ; refus sans configuration ; 97 paquets identiques à la base ; 636 588 881 octets (base : 635 430 213) | `0bee6be` | `image/` |
| Topologie (vrai Caddy, local) | 44 contrôles, 0 échec | `0bee6be` | `exploitation/topologie.txt` |
| Sauvegarde, restauration, incidents | 48 contrôles, 0 échec ; perte mesurée 568 s ; restauration 5,8 s ; instant choisi 2,7 s | `0bee6be` | `exploitation/restauration.txt` |
| Charge des compteurs | 358 à 7 086 opérations/s, p95 1,5 à 43 ms, 0 indisponibilité, budget exact | `0bee6be` | `exploitation/charge_limites.txt` |

Les images portent toujours des avis publiés sans correctif appliqué : Debian 12, 139 retenus (5 critiques, 27 élevés),
dont 43 dans des bibliothèques chargées (2 critiques, 12 élevés), comme à la base (R-120). Les durées et débits viennent
d'un conteneur avec des volumes fictifs : ils ne s'extrapolent pas.

## 3. Défauts trouvés pendant la phase O, et correctifs

| Défaut | Effet | Correctif et preuve |
|---|---|---|
| Aucun test statique des droits et actions du workflow (critère N-08) | une action non figée ou un droit d'écriture ajouté passait inaperçu | `core/tests/test_workflows.py` ; trois défauts injectés détectés |
| Le test des adresses publiques lisait les `node_modules` installés par le contrôle local | échec à tort au second passage | exclusion des `node_modules` ; une adresse injectée dans un script du projet reste détectée |
| `controles_navigateur.sh` (phase N) laissait en place le jeu de données de sa base jetable | jeu local désignant des commandes et une clé disparues ; recette visuelle en échec | sauvegarde puis remise en place ; `core/tests/test_e02_n_ci_local.py`, rouge avant correction |
| Phase M sans plan de mise en sécurité demandé par le mandat | livrable manquant | `M/PLAN_MISE_EN_SECURITE.md` |
| Budget des polices de B01 dépassé (60,2 Ko pour 60 ; 59,9 à la base) | l'en-tête `X-Request-ID` de la phase K, 48 octets, partait aussi avec chaque fichier statique | plus d'identifiant sur les fichiers statiques ; test rouge puis vert dans `core/tests/test_e02_k_journaux.py` ; budgets rejoués |

**Constaté et non corrigé : polices en thème Quiet (R-157).** En variante d'étude (`NEVARYS_THEMES_ETUDE`, faux en
production), la police Manrope complète est parfois demandée en plus du sous-ensemble : 62 Ko pour 60 sur `/boutique/`,
2 à 10 chargements sur 100 à processeur ×4, 0 sur 60 avec le thème par défaut. `budgets.js` retient le premier passage
pour le poids et annonce donc 24/24. Les mesures de la partie 02 contenaient les mêmes passages. Quatre essais (feuille
retardée, feuille inactive retirée, page sans JavaScript, caractères absents du sous-ensemble) n'ont pas établi la
cause. Aucun correctif : modifier les polices sans cause établie, après la recette, n'était pas justifié. Les quatre
sous-critères exigeant 24/24 (K-15, N-09, O-13, P-14) sont notés 0,5.

**Zones (O-01).** 316 zones sur 323 au-dessus du seuil (W02 8/14, W08 18/19), contre 323 à la livraison précédente. À
données égales, le code de la base et le code courant donnent les mêmes mesures ; une base neuve donne aussi 316. La
cause exacte de l'écart n'est pas isolée.

Constaté et non corrigé, comme à la livraison précédente : en A03, deux boutons de partage sont rognés quand le texte ou
le zoom est à 200 % (`zoom.txt`). Des mots coupés subsistent (4 sur ce jeu de données, 13 sur le précédent ; `mots.txt`) :
le compte dépend des données.

## 4. Contre-revue (O04)

Relecture contradictoire du différentiel sensible (paiements, commandes, essais, journaux, sauvegarde, rotation) contre
la base : aucun défaut confirmé. Deux observations mineures, non corrigées car identiques à la base ou sans effet
constaté : les clés d'idempotence de l'API restent globales ; le contrôle des remboursements exclut seulement les
remboursements échoués. **Relecture par l'auteur des changements : elle n'est pas indépendante.** Aucune revue
humaine, aucun test d'intrusion.

## 5. Non réalisé

- CI distante ; appareils et émulateur ; lecteurs d'écran ; mesures de terrain ; instance réelle ; test d'intrusion.
- Mobile : types, tests, exports et parcours en rendu web seulement.

## 6. Notation et décision

| Unité | Note | Seuil 85 |
|---|---|---|
| E02-K | 95 | atteint |
| E02-L | 100 | atteint |
| E02-M | 90,5 | atteint |
| E02-N | 83,5 | **non atteint** |
| E02-O | 84 | **non atteint** |
| Partie 03 | 80,5 | **non atteint** |

La note E02 n'est pas calculée : les trois parties doivent être admissibles. **GO technique E02 : non. Mise en
production : NO-GO.** Veto actif : avis critiques et élevés sans décision. Autre lecture, non retenue : si le seul
verdict du script de budgets faisait foi, les notes seraient K 97,5, N 86,5, O 89 et partie 03 84.

Détail par sous-critère (coefficient, preuve, commande, obtenu, limite) : `NOTATION_SOUS_CRITERES.csv`. Les grilles
originales sont inchangées (`grilles/GEL.csv`). Aucune renormalisation, aucune compensation.
