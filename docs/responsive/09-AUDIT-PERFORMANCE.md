# Performance

## Ce qui a été fait

- **Aucune dépendance ajoutée** (ni bibliothèque CSS, ni JavaScript) côté web et mobile.
- Poids ajoutés : `menu.js` 1,2 Ko, `sans-js.css` 0,3 Ko (chargé seulement sans JavaScript), `admin-nevarys.css` 1,4 Ko (administration seulement) ; `nevarys.css` passe de 620 à 737 lignes (non compressé).
- **Stabilité visuelle** : menus rendus repliés côté serveur (pas de saut au chargement de JavaScript) ; dimensions d'images déclarées (existant).
- Images : dérivés WebP en `srcset`/`sizes` et `loading="lazy"` hors premier écran (existant, inchangé).
- Polices locales en `woff2` avec `font-display: swap` et préchargement d'Inter (existant).
- Application : grille calculée sans re-rendus supplémentaires (fonction pure) ; aucune donnée privée mise en cache en plus.

## Ce qui n'a pas été mesuré

Les objectifs LCP ≤ 2,5 s, INP ≤ 200 ms et CLS ≤ 0,1 n'ont **pas** été mesurés : l'environnement local (serveur de développement, réseau local) ne représente ni un téléphone d'entrée de gamme ni un réseau camerounais. À faire en recette :

1. Lighthouse mobile (throttling 4G lente, Moto G Power) sur accueil, boutique, fiche, panier : données de **laboratoire**.
2. Mesures **réelles** au 75e percentile (Chrome UX Report ou outil RUM) une fois le trafic suffisant.
3. Application : profil de rendu sur un Android d'entrée de gamme (liste de 42 produits dans un `ScrollView` : à surveiller ; passer à `FlatList` si le catalogue grandit).

Aucun cache non sécurisé n'a été ajouté pour les données privées, les paiements ou WORKSHOP.
