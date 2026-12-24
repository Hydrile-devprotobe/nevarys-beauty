# C04 — Ergonomie et fidélité (E02 partie 02 V02, 2026-12-24)

**BROUILLON — vérification finale en cours.** Les chiffres viennent des passes précédentes ; les fichiers de preuve cités, la
matrice et la suite Django complète ne sont pas encore produits.

Mesures de laboratoire en local, base et comptes fictifs, Chromium sous Linux. Rien n'a été déployé ni activé.
La validation graphique reste à la décision du propriétaire (`matrice_24.csv`, colonne `validation_proprietaire`).

## Résultat

| Contrôle | Avant C04 | Après C04 | Preuve |
|---|---|---|---|
| Zones des 24 maquettes présentes avec IoU ≥ 0,5 | 322/323 (W01 13/14) | **323/323** | `mesures.txt` |
| Actions principales sous 44 px au tactile (320 et 390 px) | 102/488 | **0/488** | `cibles_avant.txt`, `cibles.txt` |
| Texte doublé et zoom 200 % : mesures à revoir sur 72 | 26 | **3, faux positifs** | `zoom_avant.txt`, `zoom.txt` |
| 24 écrans × 320, 390, 768, 1280, 1920 px : axe, débordement, espacement 1.4.12, cibles < 24 px, focus absent | — | **0** | `controle_page.txt` |
| Paysage 844 × 390 : mêmes critères, puis recouvrements | — | **0** | `controle_page.txt`, `recouvrements.txt` |
| Recouvrements de texte ou de commande (320, 390, 1280 px) | — | **0** | `recouvrements.txt` |
| Montants 128 589 100 FCFA et compteurs à 4 chiffres : 231 indicateurs, débordements | — | **0** | `grands_nombres.txt` |
| États vides, erreurs, ajout, chargement : 12 états × 2 thèmes × 2 largeurs | — | **48/48** | `etats.txt` |
| Recette navigateur BEAUTY (clavier, achat invité avec et sans JavaScript) | — | **139/139** | `recette.txt` |
| Parcours à quatre plateformes | — | **15/15** | `recette.txt` |
| Budgets de poids, deux thèmes | 24/24 | **24/24** | `poids_imperial.txt`, `poids_quiet.txt` |

Les « avant » des cibles tactiles et de l'agrandissement rejouent le même code de mesure sur les feuilles CSS d'avant C04.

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
- **W05, puce de statut** : à texte agrandi elle passe sous le titre au lieu de le recouvrir (elle débordait de 129 px
  à 1280). Une première correction la renvoyait aussi à la ligne à la taille normale dès que la référence contenait des
  lettres larges : **régression introduite puis corrigée pendant C04**. La règle ne s'applique plus que si le panneau
  fait 20 em ou moins ; à 1672 px il est identique à l'état d'avant C04 sur sept commandes.
- **W05, boutons** : « Marquer expédiée » débordait de son bouton à 200 % (+27 px). Le contrôle ne mesurait que la
  commande affichée par défaut ; `statuts_w05.js` mesure désormais une commande par statut.
- **Panier vide** : « 0 articles » devient « 0 article » (titre et annonce aux lecteurs d'écran) ; test écrit avant.
- **Anneau en thème cible (R-138)** : les trois premiers segments étaient trois beiges voisins (ΔE 8,6 entre les deux
  premiers, 15 attendu). Cinq teintes sourdes écartées par la clarté, propres à l'anneau ; test écrit avant. Imperial
  Nocturne et les pastilles de statut ne changent pas.

Aucune vue, règle métier, permission, modèle, migration ni dépendance n'est modifié : des feuilles de style, des jetons du
thème cible et le libellé du compteur du panier dans deux gabarits. Les sept rubriques WORKSHOP sont inchangées.

## Faux positifs expliqués

`zoom.txt` relève trois mesures sur A03 : les légendes « Copier le lien » et « WhatsApp », placées sous des boutons ronds
de 44 px, dépassent le cadre du bouton sans être coupées (vérifié sur capture aux deux agrandissements). Le contrôle n'a
pas été modifié pour les masquer.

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
- **À VALIDER PAR LE PROPRIÉTAIRE** : les 23 écrans en attente, le delta de B01, les cinq écrans mobiles dérivés.
- Quelques adresses électroniques et numéros passent à la ligne au milieu dans des cellules étroites (A06 et W08, 320 et
  390 px) : texte entier, comportement inchangé.
- W05 utilise une requête de conteneur : un navigateur antérieur à 2023 garde la mise en page d'avant C04 (sans effet
  à la taille normale).
- Les contrôles navigateur mesurent les données du moment (R-139) : seule la fiche W05 est mesurée statut par statut.
- Relecture par le coordinateur : elle n'est pas indépendante.
