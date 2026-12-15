# R2 — première intégration (pilote)
Base : 42f1fa87daabf9631f83cb372ad6b22369bae51f. R1 V02 validé le 15/12/2026.
Branche isolée : refonte/r2-ecosystem-integration. Aucun déploiement autorisé.
- Trois gabarits réels : storefront (Beauty et Affiliation identifiés par nom de route), Workshop et passerelle de connexion.
- CSS additionnelle, opt-in, chargée après la feuille existante. Valeurs issues du R1 V02.
- Les logos, polices locales, formulaires, CSRF, routes, données, permissions, prix XAF et états restent inchangés.
- A06 reste sur l'hôte Workshop ; aucun changement de routage.
- Ce commit ne constitue pas l'intégration haute fidélité des 24 écrans. Les overlays, la composition de chaque écran, les médias autorisés et les tests de comparaison sont à réaliser.
- CI et tests sur données fictives à vérifier avant toute fusion ; contrôle manuel accessibilité, contraste sur composants réels, captures et performances.
- Retour arrière : revert de ce commit (aucune migration ni dépendance).
