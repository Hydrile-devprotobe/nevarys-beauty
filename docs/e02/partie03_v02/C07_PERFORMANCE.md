# P03 V02 — C07 Performance : R-157 et budgets jugés sur tous les passages

Mesures de laboratoire (Chromium piloté, profil `nevarys.settings.perf`, serveur local, données fictives). Elles ne disent
rien du terrain (p75 LCP, INP, CLS) ni d'un appareil réel.

## 1. R-157 — police complète téléchargée en plus du sous-ensemble

**Cause établie.** Le navigateur peut calculer la mise en page avant que toutes les feuilles bloquantes soient arrivées
(observé dans une trace : tâche issue de la file des évènements de saisie, avant le premier affichage). Les polices
originales complètes étaient déclarées dans `nevarys.css`, arrivée avant les faces réduites de `nb.css` : à cet instant, la
seule face connue d'une famille était la complète, donc demandée. L'évènement déclencheur exact n'est pas identifié.

**Reproduction déterministe.** `nb.css` et `nv-composants.css` retardées de 400 ms, mise en page forcée par script :
police complète demandée 10 fois sur 10 sur `/boutique/` dans les deux thèmes (témoin 0/10) ; sur `/`, quatre originaux en
trop (`preuves/c07_r157_force_avant.txt`, `preuves/c07_r157_familles_avant.txt`). Pistes écartées avant cela : retard d'un
sous-ensemble ou de `nb.css` seule (0/20 chacun), mouvements de souris (0/20).

**Correction.** Une famille réduite arrive désormais d'un seul bloc avec ses replis : les déclarations d'originaux sont
générées (`scripts/e02/polices/generer.py`) dans `nb.css` (avant les faces réduites), `nv-espaces.css` (WORKSHOP,
AFFILIER) et `nv-polices.css` (connexion et pages autonomes). `nevarys.css` n'en déclare plus. Ce correctif ne modifie
aucun fichier de police, ne retire aucune variante et ne touche ni aux licences ni aux noms réservés.

**Après.** Même reproduction : 0/10 partout (`preuves/c07_r157_force_apres.txt`) ; aucune police en plus, toutes familles,
y compris en retardant une seule feuille (`preuves/c07_r157_familles_apres.txt`, `preuves/c07_r157_retard_une_feuille.txt`).

**Fréquence sans interception**, boutique Quiet (`preuves/c07_r157_frequences_apres.txt`) :

| Condition (`/boutique/`, thème Quiet) | Chargements fautifs | Borne à 95 % |
|---|---|---|
| Processeur ×4, 1224×1285 | 0/150 | < 2,0 % |
| Sans ralenti, 1224×1285 | 0/60 | < 5,0 % |
| Profil sévère 390×844 (50 Ko/s, 400 ms, ×4) | 0/60 | < 5,0 % |
| Profil sévère, 2e visite | 0/60 | < 5,0 % |
| Profil sévère, 2e visite, cache désactivé | 0/60 | < 5,0 % |

Un premier essai sévère a donné 1/27, avec 33 chargements en erreur, pendant un redémarrage du serveur de mesure ; rejoué
seul : 0/60 (`preuves/c07_r157_severe_rejeu.txt`). Ces fréquences précèdent l'allègement de Manrope (§ 2) ; la
reproduction forcée, plus sévère, a été rejouée avec les polices finales : 0/10 partout
(`preuves/c07_r157_force_final.txt`).

La borne « < x % (95 %) » est la règle des trois : zéro observé ne veut pas dire impossible.

**Limite restante.** Les deux aperçus internes WORKSHOP (campagne, catalogue) chargent `nv-espaces.css` puis `nb.css` : la
même course y reste possible, comme avant ce correctif. Pages de personnel, hors budgets et hors des 24 écrans.

**Gardes.** `core/tests/test_polices.py` (`ArriveeDesPolicesTests`) : une famille réduite arrive d'une seule feuille, un
seul exemplaire de chaque original par page, mêmes replis qu'avant, tout gabarit hors boutique lie une feuille d'originaux.

**Coût.** Budget R2 (feuilles et script de la boutique, gzip) : 36 213 octets pour 35 840 après le premier correctif ;
ramené à 35 699 en retirant un sélecteur mort et en raccourcissant cinq commentaires, seuil inchangé. Page de connexion :
+0,47 Ko de CSS (23,5 Ko pour 35), comptée désormais par son test de budget.

## 2. Garde-fou des budgets : tous les passages, à l'octet près

**Premier défaut.** `budgets.js` retenait le premier passage pour le poids : un dépassement intermittent passait. Le
verdict est désormais dans `scripts/e02/visuel/verdict.js` : conforme seulement si **chaque** passage respecte chaque
seuil ; passage manquant ou en erreur, ressource non terminée, mesure absente ou nulle : refus.

**Second défaut.** Les poids étaient arrondis à 0,1 Kio **avant** la comparaison : jusqu'à 51 octets de dépassement
passaient (CLS et durées étaient aussi arrondis). La comparaison porte maintenant sur les octets reçus, l'arrondi ne sert
qu'à l'affichage. 13 tests (`core/tests/test_p03v2_budgets.py`), dont 61 440 octets acceptés et 61 441 refusés ; essai de
bout en bout avec dépassement injecté au deuxième puis au troisième passage seulement, script restauré à l'identique
(`preuves/c07_injection_budgets.txt`).

**Ce que la correction a révélé (R-141).** B01 dépassait réellement le budget des polices sur certains passages (61 463
octets pour 61 440). Le profil de mesure compresse aussi les polices (`GZipMiddleware`) et ajoute à chaque réponse 1 à 100
octets tirés au hasard : la marge de l'accueil (59,9 Kio annoncés en V02) était plus petite que ce tirage. Les résultats
« 24/24 » antérieurs à cette correction reposaient sur l'arrondi et ne sont pas retenus.

**Correction de la marge, sans toucher au seuil ni au dessin.** Les instances nommées des deux sous-ensembles Manrope
(menus des logiciels de mise en page, sans rôle en CSS) sont retirées : glyphes, métriques, crénage, axe de graisse, table
STAT, noms de famille et licence sont identiques ; les huit autres fichiers sont inchangés. B01 sur 60 passages : 60 910 à
61 303 octets. Garde : `core/tests/test_polices.py`, marge d'au moins trois écarts-types du tirage. La marge reste faible
(un passage sur quelques milliers pourrait encore dépasser en laboratoire) ; il n'y a pas de garantie absolue. Le serveur
de production (Caddy) ne compresse pas le WOFF2 par défaut et n'ajoute rien ; ce point est à vérifier sur la topologie.

**Écarté.** Retirer aussi le nom complet des polices rendait le résultat indépendant du tirage, mais son effet sur Safari
et iOS ne peut pas être testé ici. Compacter le crénage grossit les fichiers ; réduire l'axe de Manrope gagne 40 octets et
change la déclaration des graisses.

## 3. Matrice complète

24 écrans × 2 thèmes × 5 modes × 3 passages, soit 720 passages sur le serveur de laboratoire
(`preuves/c07_matrice_execution.log`, `preuves/c07_analyse.txt`, chaque passage dans `preuves/c07_matrice_passages.tar.gz`) : **240 combinaisons écran-thème-mode, toutes conformes,
aucune bloquée.**

| Budget (premier rendu) | Seuil | Pire passage | Écran | Marge |
|---|---|---|---|---|
| Polices | 60 Kio (61 440 o) | 59,92 Kio | B01 | 84 o |
| CSS | 35 Kio | 34,58 Kio | W08 | 0,42 Kio |
| JavaScript | 40 Kio | 19,05 Kio | B01 | 20,9 Kio |
| Total | 300 Kio | 177,6 Kio | W03 | 122 Kio |

| Temps et stabilité | Seuil | Pire passage | Écran, mode |
|---|---|---|---|
| LCP (réseau ralenti) | 4 s | 3,52 s | A01, sévère |
| CLS | 0,1 | 0,031 | A05 |
| TBT | 200 ms | 74 ms | W08, processeur ×4 |

**Passages lents (R-143).** Au-dessus de 2,5 s de LCP : 88 des 144 passages en réseau ralenti du thème par défaut, 94 des
144 en Quiet ; aucun dans les trois autres modes. Médianes et pires valeurs proches de la V01, mesurée avec le même
protocole. Ces temps de laboratoire ne disent pas si le terrain tient p75 LCP ≤ 2,5 s : ce n'est pas acquis.

## 4. Marges et choix graphiques (R-141, R-142, R-144, R-146)

- **R-141, marges.** Polices de B01 : 84 octets au pire passage observé ; en moyenne environ 270 octets, à cause du tirage
  du laboratoire (§ 2). CSS de W08 : 0,42 Kio. Marges faibles, surveillées par le garde-fou ; seuils inchangés.
- **R-142, après défilement.** Neuf écrans transfèrent plus de 300 Kio une fois défilés (B09 : jusqu'à 654 Kio), dont au
  plus 240 Kio de chargements tardifs ; écart avec la V01 inférieur à 0,8 Kio. La définition gelée du budget ne compte pas
  les images différées : indicateur suivi à part, à trancher avant toute mise en production.
- **R-144, B01 à la première visite.** Playfair s'affiche dès le premier chargement (V01 : repli Cormorant). Inchangé ; le
  rendu reste à valider par le propriétaire (retour possible par `font-display: optional`).
- **R-146, thème Quiet.** Les titres en Cormorant ajoutent des polices par écran, budget tenu. Inchangé : garder ou
  revenir à Playfair est un choix du propriétaire.
