# Audit d'accessibilité (WCAG 2.2 AA, critères liés à l'adaptation)

Statuts : **VALIDÉ** = mesuré et conforme ; **PARTIEL** = conforme sur ce qui a été mesuré, reste à confirmer ; **NON TESTÉ**.

| Critère | Statut | Preuve |
|---|---|---|
| 1.3.4 Orientation | VALIDÉ (web) / PARTIEL (application) | web : portrait et paysage mesurés ; application : rotation déverrouillée, rendu web vérifié, natif à tester |
| 1.4.4 Redimensionnement du texte | VALIDÉ (web) | racine à 200 % à 320 px : aucun débordement sur accueil, boutique, fiche, panier, suivi, aide |
| 1.4.10 Redistribution (320 px) | VALIDÉ | 1 134 mesures, aucun débordement de page ; tableaux en cartes ; seuls défilements restants : tableaux de résultats de l'administration Django (contenu bidimensionnel, exception admise) |
| 1.4.12 Espacement du texte | VALIDÉ | interlignage 1,5, lettres 0,12 em, mots 0,16 em, paragraphes 2 em injectés à 320 px : aucun débordement |
| 1.4.11 Contraste non textuel | VALIDÉ (existant) + renfort | contours de champs 3:1 ; `prefers-contrast: more` et `forced-colors` ajoutés |
| 2.1.1 Clavier | VALIDÉ | menus au clavier, Échap referme et rend le focus ; lien d'évitement en premier arrêt |
| 2.4.7 / 2.4.11 Focus visible et non masqué | PARTIEL | focus existant conservé ; en paysage plus aucun en-tête collant ne peut masquer le focus ; vérification manuelle complète au clavier à faire |
| 2.5.8 Taille des cibles (minimum) | VALIDÉ | 0 cible < 24 px sur 1 134 mesures (exception d'espacement appliquée) |
| 2.5.5 Taille des cibles (AAA, visé) | PARTIEL | 44 px sur pointeur grossier ; restent 51 liens en ligne dans des phrases (exception) et des cases de l'administration Django |
| 4.1.2 Nom, rôle, valeur | VALIDÉ | boutons de menu avec `aria-expanded`/`aria-controls` et libellé mis à jour ; tableaux empilés avec rôles ARIA explicites |
| 1.3.1 Information et relations (tableaux en cartes) | VALIDÉ | en-têtes conservés pour les lecteurs d'écran ; libellés visuels masqués aux lecteurs d'écran pour éviter les doublons |
| Lecteurs d'écran réels (TalkBack, VoiceOver, NVDA) | NON TESTÉ | à réaliser sur appareils |

## Points d'attention

- Le badge d'environnement WORKSHOP garde son texte complet pour les lecteurs d'écran sous 600 px (seul le mot « LOCAL » est affiché).
- L'information n'est jamais transmise par la couleur seule (statuts avec icône et libellé, existant).
- Les animations restent neutralisées avec `prefers-reduced-motion`.
