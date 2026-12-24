# C04 — Ergonomie et fidélité (E02 partie 02 V02, 2026-12-24)

Mesures de laboratoire en local, base et comptes fictifs, Chromium sous Linux. Rien n'a été déployé ni activé.
La validation graphique reste à la décision du propriétaire (`matrice_24.csv`, colonne `validation_proprietaire`).

## Résultat

| Contrôle | Avant C04 | Après C04 | Preuve |
|---|---|---|---|
| Zones des 24 maquettes présentes avec IoU ≥ 0,5 | 322/323 (W01 13/14) | **323/323** | `mesures.txt` |
| Actions principales sous 44 px au tactile (320 et 390 px) | 102/488 | **0/488** | `cibles_avant.txt`, `cibles.txt` |
| Texte doublé et zoom 200 % : mesures à revoir sur 72 | 26 | **3, faux positifs** | `zoom_avant.txt`, `zoom.txt` |
| 24 écrans × 320, 390, 768, 1280, 1920 px et paysage 844 × 390 : axe, débordement, espacement 1.4.12, cibles < 24 px, focus absent | — | **0** | `controle_page.txt` |
| Recouvrements de texte ou de commande (320, 390, 844, 1280 px) | — | **0** | `recouvrements.txt` |
| Montants 128 589 100 FCFA et compteurs à 4 chiffres : 231 indicateurs, débordements | — | **0** | `grands_nombres.txt` |
| États vides, erreurs, ajout, chargement : 12 états × 2 thèmes × 2 largeurs | — | **48/48** | `etats.txt` |
| Fiche W05 à texte agrandi, une commande par statut | — | **0** | `statuts_w05.txt` |
| Recette navigateur BEAUTY (clavier, achat invité avec et sans JavaScript) | — | **en cours de rejeu** | `recette.txt` |
| Parcours à quatre plateformes | — | **15/15** | `recette.txt` |
| Budgets de poids, deux thèmes | 24/24 | **24/24** (CSS 34,7 · JS 18,3 · polices 59,9 · total 152,8 Ko au plus) | `poids_imperial.txt`, `poids_quiet.txt` |
| Suite Django complète (PostgreSQL 17) | 1 979 tests | **1 981, 0 échec, 1 ignoré, 93 %** | `suite_complete.txt` |

Les « avant » des cibles tactiles rejouent le même code de mesure sur les feuilles CSS d'avant C04 ; celui de
l'agrandissement a été pris sur l'état d'avant C04, avec les données du moment.

## Écrans dont le rendu change à la taille contractuelle

Comparaison à **données égales** : les feuilles CSS d'avant C04 sont servies à la place des nouvelles sur la même base.
Un seul changement de mise en page : **W01**, zone « aides » (séparateurs verticaux de la maquette, 26 px de haut au lieu
de 63). Les autres écarts sont du lissage et des photographies (au plus 17/255), du même ordre qu'entre deux captures
identiques (B01 : 154 pixels au-dessus de 8/255 d'une passe à l'autre sans rien changer, 44 entre l'ancien et le nouveau
CSS). **B01 ne change pas en C04** : son seul écart avec la V01 reste l'italique (C02). B02 est conservé (P2-08).

## Corrections

- **W01** : zone « aides » remise à la disposition de la maquette.
- **Texte agrandi (P2-68)** : menu et tuiles de BEAUTY, fenêtres d'aperçu, écrans AFFILIER, menu latéral et panneaux
  WORKSHOP passent à la ligne ou s'élargissent au lieu de couper un libellé. Aucun montant n'est réduit ni abrégé.
- **Cibles tactiles** : au pointeur grossier seulement, boutons, champs, puces et onglets atteignent 44 px. Les captures à
  la souris ne changent pas. Les poignées du curseur de prix restent à 28 px (seuil AA 24 px tenu) ; des champs de prix
  de 44 px donnent le même réglage.
- **Téléphone** : les champs de recherche de WORKSHOP prennent toute la ligne (libellés d'aide tronqués sur W07 et W08).
- **Panier vide** : « 0 articles » devient « 0 article » (titre et annonce aux lecteurs d'écran) ; test écrit avant.
- **Anneau en thème cible (R-138)** : les trois premiers segments étaient trois beiges voisins (ΔE 8,6 entre les deux
  premiers, 15 attendu). Cinq teintes sourdes écartées par la clarté, propres à l'anneau ; test écrit avant. Imperial
  Nocturne et les pastilles de statut ne changent pas.
- **W05, puce de statut** : à texte agrandi elle passe sous le titre au lieu de le recouvrir (elle débordait de 129 px
  à 1280). Une première correction la renvoyait aussi à la ligne à la taille normale dès que la référence contenait des
  lettres larges : **régression introduite puis corrigée pendant C04**. La règle ne s'applique plus que si le panneau
  fait 20 em ou moins ; à 1672 px il est identique à l'état d'avant C04 sur sept commandes (au plus 1/255).
- **W05, boutons** : « Marquer expédiée » débordait de son bouton à 200 % (+27 px). Le contrôle ne mesurait que la
  commande affichée par défaut ; `statuts_w05.js` mesure désormais une commande par statut.
- **Galerie produit (B03), défaut antérieur à C04** : si le défilement animé marquait une pause (machine chargée, appareil
  lent), la galerie retenait l'image intermédiaire et la flèche suivante repartait de là. La recette avait échoué une fois
  pour cette raison. Deux cas ajoutés à la recette, vus en échec avant d'être verts.

Aucune vue, règle métier, permission, modèle, migration ni dépendance n'est modifié : des feuilles de style, des jetons du
thème cible, le libellé du compteur du panier dans deux gabarits et la galerie de `nb.js`. Les sept rubriques WORKSHOP
sont inchangées.

## Échecs rencontrés et non corrigés parce qu'attendus

- `zoom.txt` relève trois mesures sur A03 : les légendes « Copier le lien » et « WhatsApp », placées sous des boutons ronds
  de 44 px, dépassent le cadre du bouton sans être coupées (vérifié sur capture aux deux agrandissements). Le contrôle n'a
  pas été modifié pour les masquer.
- Enchaîner plusieurs recettes en moins de dix minutes fait échouer « code promotionnel inconnu » : la limite réelle de
  10 essais par adresse répond « Trop d'essais ». Elle n'a pas été désactivée ; la recette a été rejouée après la fenêtre.

## Ordre des preuves

La passe de contrôles et la suite complète ont été jouées sur `cc96545` / `e55f3ee` (mêmes sources ; `e55f3ee` n'ajoute que
ce rapport). Le correctif de la galerie (`da22807`, `nb.js` seulement) est venu ensuite : budgets, recette BEAUTY, parcours
et le test Django qui lit ce script (`core.tests.test_r2`, 12 réussis) ont été rejoués après lui. La suite complète sera
rejouée sur le commit candidat (C07).

## Planches

24 planches maquette / V01 / V02, captures natives sans masque ni retouche, produites par
`scripts/e02/visuel/planches.py`. Elles pèsent 25 Mo et rejoindront l'archive finale ; leurs empreintes sont dans
`planches_empreintes.sha256`. La conformité de zones, le SSIM et les écarts de pixels sont trois mesures différentes :
aucune n'est un pourcentage de fidélité. Les photographies et les montants diffèrent des maquettes parce que ce sont les
données réelles du catalogue ; aucun produit, avis, stock ni statistique n'a été inventé.

## Limites

- **NON TESTÉ** : lecteurs d'écran, appareils réels, autres navigateurs que Chromium.
- **NON TESTÉ** : recette mobile rejouée — le code mobile n'a pas changé depuis C03 (preuves C03 applicables) ; elle sera
  rejouée en C07.
- **À VALIDER PAR LE PROPRIÉTAIRE** : les 23 écrans, les écarts de B01 depuis sa validation du 17/12, les cinq écrans
  mobiles dérivés.
- Quelques adresses électroniques et numéros passent à la ligne au milieu dans des cellules étroites (A06 et W08, 320 et
  390 px) : texte entier, comportement inchangé.
- W05 utilise une requête de conteneur : un navigateur antérieur à 2023 garde la mise en page d'avant C04 (sans effet à la
  taille normale).
- Les contrôles navigateur mesurent les données du moment (R-139) : seule la fiche W05 est mesurée statut par statut.
- Relecture par le coordinateur : elle n'est pas indépendante.
