# C05 — Mouvement (E02 partie 02 V02, 2026-12-24)

Mesures de laboratoire en local, base et comptes fictifs, Chromium sous Linux. Aucune bibliothèque ajoutée.

## Résultat

| Contrôle | Avant | Après | Preuve |
|---|---|---|---|
| Animations et transitions inventoriées | 39 | 30 | `INVENTAIRE_MOTION.csv` |
| Limitées à transform et opacity | 21/39 (54 %) | **28/30 (93 %)** | idem |
| Niveaux, mouvement réduit, fenêtres réversibles, Échap, focus rendu, attente sans faux succès, onglet masqué, toucher, navigation | 9/9 | **10/10, trois passes** | `mouvement.txt` |
| Réponses arrivées dans le désordre (aperçu, variante, compteur de filtres) | 3 défauts | **0** | `mouvement.txt` |
| Repeints au focus d'un champ / survol d'un indicateur / d'une ligne de tableau | 22 / 23 / 14 | **2 / 3 / 2** | `peinture.csv` |
| Écouteurs et nœuds après 20 ouvertures de fenêtre de plus | — | **constants** | `fluidite.txt` |
| Décalage de mise en page non sollicité pendant les gestes | — | **0** | `fluidite.txt` |
| Application : tests unitaires, recette navigateur | 60, 39/39 | **65, 39/39** | `mobile.txt` |
| Recette BEAUTY ; 24 écrans à 390 et 1280 px (axe, débordement, focus) | 142/142 ; 0 | **142/142 ; 0** | `recette.txt` |

## Ce qui change pour la personne

- **Couleurs, bordures et ombres changent sans fondu.** Les 16 transitions qui les interpolaient sont retirées ou réduites
  à transform et opacity. L'état au survol et au focus est identique, affiché tout de suite. C'est un choix visible, à
  **valider par le propriétaire** ; l'annuler revient à restaurer quatre feuilles de style.
- Les durées, les courbes, les trois niveaux, le plafond standard d'AFFILIER et WORKSHOP et la priorité du mouvement
  réduit ne changent pas.

## Les deux transitions restantes hors transform et opacity

Les fenêtres (`dialog` et son voile) gardent `display` et `overlay`. Ces deux propriétés ne sont pas interpolées : elles
retardent la disparition pour que la fermeture reste visible et réversible. Les retirer supprimerait l'animation de
sortie. Le critère F-MO2 de la grille de phase atteint donc le palier « au moins 90 % », pas les 100 %. La note de
mouvement de la grille de la partie était déjà à son maximum : elle ne change pas.

## Défauts trouvés et corrigés

Tous antérieurs à C05, chacun reproduit par un contrôle vu en échec avant le correctif.

- **Aperçu rapide** : après deux ouvertures rapides, la réponse lente de la première remplaçait la seconde. La personne
  voyait un autre produit que celui demandé, avec son bouton d'ajout au sac.
- **Variante dans l'aperçu** : même cause, la variante affichée n'était pas la dernière choisie.
- **Compteur des filtres** : l'échec tardif d'une demande dépassée vidait le compte de la demande réussie.
- **Message bref de l'application** : la fin d'animation du premier message, si elle arrivait après l'affichage du second,
  l'effaçait. Le cycle de vie est sorti dans `mobile/src/messageBref.ts`, testé à horloge maîtrisée. Ce retard est
  reproduit par le test ; il **n'a pas été observé sur un appareil**.

Les messages du web ne sont pas concernés : chacun retire son propre élément.

## Fluidité sur profil modeste

Processeur ralenti quatre fois, 390 × 844 : chaque ouverture de fenêtre (recherche, filtres, aperçu, sac) coûte une tâche
longue de 59 à 150 ms et une à deux images de plus de 50 ms ; la galerie n'en produit aucune. Aucune mesure comparable
n'existe avant C05. Ces valeurs de laboratoire ne prouvent ni l'INP réel ni la fluidité sur un appareil.

## Limites

- **NON TESTÉ** : appareils réels, autres navigateurs que Chromium, lecteurs d'écran, haptique.
- Six des seize sélecteurs retouchés n'étaient affichés sur aucune page sondée : leur coût n'est pas mesuré.
- La recette BEAUTY a été rejouée une fois ; la recette mobile une fois. Les passes répétées sont prévues en C07.
- Relecture par le coordinateur : elle n'est pas indépendante.

`peinture.csv` — Événements de peinture pendant les 500 ms qui suivent le survol (le focus pour .saisie), médiane de 3 essais, 1280 x 900, Chromium.
