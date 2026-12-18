# B02 — Luxury Gallery (boutique) : rapport de recette

**Statut : B02 — À VALIDER** (preuves et tests complets ; écarts visuels et arbitrages ouverts). Aucune validation du propriétaire n'est enregistrée pour B02 ; B03 n'est pas commencé.

## Identification
- PNG : `01_MAQUETTES_CONTRACTUELLES/BEAUTY/B02_02_Luxury_Gallery_Boutique.png`, 1224 × 1285, SHA-256 `a94ab84977a8270f058b9e749269d0730a683d7d8495a13e76b23fad49822c7d` (vérifié).
- Code : SHA de la livraison = HEAD de la branche (indiqué dans la réponse). SHA de départ de B02 : `986d058` (B01 validé à `d0b2f7c`).
- Hôte/routes : BEAUTY ; `/boutique/` (nom `boutique`) ; liens vers `/`, `/collections/`, `/boutique/?cat=`, `/produit/<slug>/`, `/panier/`, `/compte/`, `/assistant/`.

## Fichiers remplacés / ajoutés / supprimés / conservés
- **Remplacé** : `storefront/templates/storefront/boutique.html` (barre de filtres, compteur, bascule, pagination) ; en-tête intérieur de `base.html` (data-obj, classe de corps `nv4-b02`, sprites chevron/tri/liste) ; `static/js/nv3.js` (les menus de filtres ouvrent le tiroir sur le champ ciblé).
- **Ajouté** : `static/css/nv4-b02.css` (portée `body.nv3.nv4-b02`), `storefront/tests/test_b02.py`, `scripts/r2/v4/{b02_interactions.js,a11y_page.js,dossier_page.py,matrice_page.py}`.
- **Supprimé** : `static/v3/b02-bokeh.webp` (orphelin).
- **Conservé** : `_carte.html` (cartes partagées avec B03 et les collections), tiroir de filtres B08 (V03, à reconstruire à son tour), barre basse `nv3-bas`, `nevarys.css`.
- **B01 non rouverte** : rendu et tests de B01 relancés après les changements partagés (`nv3.js`, `base.html`) : SSIM 0,4425 et ΔE00 16,92 identiques à la livraison validée ; 164 tests PASS, 0 FAIL, 2 BLOQUÉ SERVICE.

## Corrections après retour « Corriger B02 » (points non détaillés ; travail par 5 blocs puis intégration)
Cinq agents ont corrigé chacun un bloc disjoint (revue de rendu contre la maquette, mesures de zone), le coordinateur a intégré, mesuré et corrigé les régressions. Ces agents sont des auteurs : leurs mesures ne valent pas revue indépendante.
- **Bloc 1 — en-tête** : logo, lotus du logo redessiné, champ de recherche (507 × 50 à 318, 22), étincelle, ronds et avatar positionnés sur les centres mesurés ; zone 0–110 : SSIM 0,556 → 0,640, ΔE00 12,99 → 11,35. Pastilles numériques non inventées (seule celle du panier existe, si un nombre réel existe).
- **Bloc 2 — fil d'Ariane, titre, sous-titre, portrait, tuiles** : titre en Playfair italique 59 px (encre 60→290 × 161→215 contre 61→291 × 162→215), tuiles « Tous les produits » et « Parfums » à ±1 px, icônes réelles par catégorie ; fantômes de tuiles masqués dans la découpe du portrait ; zone 110–360 : SSIM 0,658 → 0,690, ΔE00 11,8 → 10,7.
- **Bloc 3 — filtres, tri, compteur, bascule** : pilules, bascule (1085, 437, 110 × 35) et compteur à ±2 px ; zone 360–480 : SSIM 0,693 → 0,739, ΔE00 9,22 → 6,34. Le tri mesure 317 px (maquette 236) car l'option honnête « Sélection NÉVARYS » est plus longue ; la marque n'apparaît pas faute de marques en base (≈ −126 px sur les pilules suivantes).
- **Bloc 4 — cartes** : colonnes 231/223/216/225/224, rayon, bordure, halo, panneau de texte, cœur, bouton panier 44 × 41 ; zone 480–1100 : SSIM 0,256 → 0,292 (photos et noms réels). Intégration : grille remontée de 3 px (cartes, visuels et boutons alignés) ; grille fluide 1101–1223 px (débordement horizontal de 96 px corrigé).
- **Bloc 5 — fond, pagination, barre basse** : fond en dégradés CSS recalé sur les aplats mesurés ; pagination 481 × 57 à 373,5 (maquette 374) ; barre basse 838 × 89 ; `scroll-margin-bottom` : aucun contrôle focalisé n'est masqué (70 tabulations à 1224 et 390 px).
- **Contrastes corrigés à l'intégration** : « 1 » actif de la pagination (4,48 → fond d'or éclairci), libellé actif de la barre basse sous 700 px (4,09), texte du champ de recherche (4,0).
- **Non corrigeable sans autorisation ou média** : pagination 10/124 (B2-1), étoiles et badges (B2-2), photos et noms des produits de la maquette, haut du portrait (B2-11), décor photographique et reflets de la maquette, 3 catégories réelles sur 7 tuiles, filtre Note et mode Liste (indisponibles).
- Après correction : 166 tests Playwright **162 PASS, 0 FAIL, 4 BLOQUÉ SERVICE** ; B01 relancée : SSIM 0,4425, ΔE00 16,92, 164 PASS, inchangée.

## Mesures visuelles (viewport natif 1224 × 1285 ; bandeaux d'environnement et d'annonce masqués pour la comparaison seulement)
| Mesure | Valeur |
|---|---|
| SSIM moyen (non un pourcentage de fidélité) | 0,446 (livraisons précédentes : 0,361 puis 0,4002) |
| ΔE00 moyen / médian (CIEDE2000 réel) | 19,96 / 12,64 (précédemment 22,99 puis 21,47) |
| Pixels ΔE00 > 3 | 83,8 % |
| Objets mesurés dans ±2 px | **9 / 70 — seuil non atteint** (précédemment 6/70) |
| Aplats ΔE00 ≤ 3 (7 zones choisies automatiquement sur la référence) | **7 / 7 conformes** (0,0 à 1,36). Correction d'une erreur précédente : « 3 conformes » avait compté des valeurs de 4,5 à 4,6 |
Causes principales : la maquette montre 10 cartes cosmétiques avec badges, étoiles, prix en euros puis la pagination ; la boutique réelle sert 42 parfums sur une page. Fond atmosphérique et lueurs reconstitués en dégradés. Les écarts perceptibles restent ouverts (ARBITRAGES.md).

## Interconnexions (MATRICE_INTERCONNEXIONS.csv, TESTS.csv)
134 objets inventoriés : 50 contrôles PASS, 4 BLOQUÉ SERVICE (bouton étincelle, menu Note, bascule Liste, pagination), 5 non applicables (catégories et marque absentes des données), 75 décoratifs ou textes. 166 tests Playwright (anonyme et client, souris, clavier, tactile 390 px, sans JavaScript, CSRF) : **162 PASS, 0 FAIL, 4 BLOQUÉ SERVICE**. Couvre : 10 cartes, 10 cœurs (visiteur : invitation à se connecter ; client : bascule puis restauration), 10 boutons panier (POST réel ou fiche), filtre prix serveur appliqué (tous les prix ≥ 20 000), tri, B07 (focus, Échap), B08 (focus sur le champ ciblé), B10, barre basse, pied de page, POST sans CSRF refusé (403), requête hostile échappée.
Défaut trouvé par ces tests et corrigé : le conteneur des ronds d'en-tête interceptait les clics sur le champ de recherche (recouvrement).

## Accessibilité
axe-core : 13 analyses (7 largeurs + B07, B10 et B08 ouverts) : **1 violation `target-size`** à 320 px, sélecteur `#tri-bar` : à scroll 0 dans une fenêtre de 900 px de haut, le sélecteur de tri (848 → 892) est sous la barre basse flottante (820 → 892), donc « partiellement masqué ». Même cause que la violation précédente (arbitrage B2-10) : dépend de la position de défilement, pas d'une taille de cible (le tri fait 44 px de haut sous 700 px) ; actions accessibles par défilement (marge) et au clavier (`scroll-margin-bottom`). Cibles tactiles : boutons panier 44 × 41 (zone étendue à 44 px), cœurs 30 px (zone étendue à 44 px), pilules de filtres 40 px (44 px sous 700 px). **Contrastes mesurés (laboratoire, 306 zones) : 0 sous le seuil hors texte en dégradé** ; la mesure signale à tort « Boutique » (titre) et « NÉVARYS » (logo) à environ 1,2 car ces textes sont peints en dégradé (`background-clip: text`) que l'outil rend transparent ; contraste calculé à la main sur les arrêts du dégradé contre le fond mesuré : 7,7 à 11,9. Débordement horizontal : 0 px de 320 à 1920 px, y compris 1101–1223 px. Focus visible partout. **NON RÉALISÉ** : lecteur d'écran, iOS/Android réels, Firefox, Safari, test utilisateur.

## Performance (laboratoire sévère, 5 répétitions ; terrain non mesuré)
| LCP médian | LOT 08 | R2 | V03 | V04 |
|---|---|---|---|---|
| B02 (ms) | 8496 | 9456 | 7124 | **7696** (CLS 0,0012 ; 658 Ko) |
Meilleur que LOT 08 et R2 ; **+8 % par rapport à la 1re livraison (7136 ms)** et proche de V03 : le portrait de hero visible et les dégradés ajoutent 53 Ko (605 → 658 Ko).

## Sécurité et non-régression
Suite complète locale PostgreSQL 16 : 1634 tests, 1 échec de sélecteur (classe du corps de la boutique, `test_r2`), corrigé ; après correction : 111 tests ciblés OK ; `collectstatic` de production (stockage à manifeste) rejoué : OK. `ruff check`, `ruff format --check`, `manage.py check`, `makemigrations --check` : OK. CSP sans script ni style inline ; POST favori et panier sans jeton refusés ; saisie hostile échappée ; aucun secret ; CI sur le SHA exact : voir la réponse.

## États
Réel (42 articles), filtré par catégorie, filtré par prix, recherche sans résultat (état vide) : capturés (`etats_et_zooms`). Erreur : sans objet sur cette page. Fermé : Note, Liste, étincelle, pagination.

## Retour arrière
`git revert` des commits V04 B02 ; B01 inchangée ; aucune migration.

## Décision attendue
« Je valide B02, passe à B03 » ou liste des corrections (réponses à `B02/ARBITRAGES.md`).
