# Synthèse — refonte responsive de NÉVARYS

État au 27 novembre 2026. Branche de travail `claude/nevarys-cameroun-b2c-fnskkl`. **Aucun déploiement effectué.**

## En une phrase

La plateforme (BEAUTY, WORKSHOP, administration, pages statiques, application mobile) est désormais utilisable de 320 à 3840 px de large, en portrait comme en paysage, au doigt, à la souris et au clavier, y compris avec un texte agrandi. Aucune fonctionnalité, route, API ni règle de sécurité n'a été modifiée.

## Ce qui a été mesuré

| Indicateur (54 pages × 21 viewports = 1 134 mesures) | Avant | Après |
|---|---|---|
| Débordement horizontal de page | 0 | 0 |
| Cibles interactives < 24 px (WCAG 2.5.8) | 45 (administration) | **0** |
| Éléments interactifs masqués par un autre | 9 (administration) | **0** |
| Cibles de 24 à 44 px sur écran tactile, hors administration | 1 711 | **51** (liens en ligne dans une phrase, exception WCAG) |
| Mesures avec tableau à défilement horizontal, hors administration | 338 | **0** |
| Parcours fonctionnels responsive | — | **43 / 43** |
| Tests Django (PostgreSQL 17) | 202 | **202 réussis** |
| Tests application mobile | 5 | **9 réussis** (+ 4 sur la mise en page) |

## Principales corrections

1. **Panier** : le total n'est plus tronqué dans la barre d'achat mobile (« 35 000 FCF »).
2. **WORKSHOP mobile** : en-tête ramené de ~180 px à 60 px ; menu repliable vertical qui montre toutes les sections (au lieu d'une barre défilante cachant 10 entrées sur 12).
3. **BEAUTY mobile** : vrai menu (collection, catégories, suivi, aide) ; auparavant la collection n'était accessible que depuis l'accueil.
4. **Tableaux WORKSHOP** : passage en cartes selon la largeur réellement disponible (*container queries*), y compris sur tablette ; plus aucun défilement horizontal.
5. **Zones sûres** (encoche, bords arrondis) respectées en paysage.
6. **Taille de caractères** : polices en `rem` (préférence du navigateur respectée) ; aucun débordement avec un texte doublé à 320 px.
7. **Paysage** : rien de collant en haut, fiche produit sur deux colonnes.
8. **Très grands écrans** : largeur et colonnes élargies au lieu d'un grand vide.
9. **Application mobile** : rotation libre, mise en page calculée sur la fenêtre (2 à 4 colonnes), fiche produit en deux colonnes sur tablette, clavier géré, cibles ≥ 44 pt.
10. **Administration Django** : filtres repositionnés sur tablette, cibles agrandies.

## Ce qui reste à faire (voir 14-POINTS-OUVERTS.md)

- Tests sur **appareils physiques** et sur **Safari, Firefox, Samsung Internet** : non réalisés (seul Chromium est disponible ici).
- **iPad natif** (`supportsTablet`) : décision de publication App Store à prendre.
- Mesures de performance **réelles** (75e percentile) après mise en recette.

## Prêt pour la recette ?

Oui, sous réserve des tests sur appareils réels listés ci-dessus. Le déploiement sur la VM de recette reste soumis à votre autorisation ; rien n'a été déployé.
