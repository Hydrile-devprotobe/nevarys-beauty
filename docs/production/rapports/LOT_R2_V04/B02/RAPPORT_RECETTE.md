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

## Mesures visuelles (viewport natif 1224 × 1285 ; bandeaux d'environnement et d'annonce masqués pour la comparaison seulement)
| Mesure | Valeur |
|---|---|
| SSIM moyen (non un pourcentage de fidélité) | 0,361 |
| ΔE00 moyen / médian (CIEDE2000 réel) | 22,99 / 15,50 |
| Pixels ΔE00 > 3 | 96,6 % |
| Objets mesurés dans ±2 px | **6 / 70 — seuil non atteint** |
| Aplats ΔE00 ≤ 3 (7 zones choisies automatiquement sur la référence) | 3 conformes (0,63 à 4,62 selon les zones) ; 4 hors seuil (11,4 à 13,5) |
Causes principales : la maquette montre 10 cartes cosmétiques avec badges, étoiles, prix en euros puis la pagination ; la boutique réelle sert 42 parfums sur une page. Fond atmosphérique et lueurs reconstitués en dégradés. Les écarts perceptibles restent ouverts (ARBITRAGES.md).

## Interconnexions (MATRICE_INTERCONNEXIONS.csv, TESTS.csv)
134 objets inventoriés : 50 contrôles PASS, 4 BLOQUÉ SERVICE (bouton étincelle, menu Note, bascule Liste, pagination), 5 non applicables (catégories et marque absentes des données), 75 décoratifs ou textes. 166 tests Playwright (anonyme et client, souris, clavier, tactile 390 px, sans JavaScript, CSRF) : **162 PASS, 0 FAIL, 4 BLOQUÉ SERVICE**. Couvre : 10 cartes, 10 cœurs (visiteur : invitation à se connecter ; client : bascule puis restauration), 10 boutons panier (POST réel ou fiche), filtre prix serveur appliqué (tous les prix ≥ 20 000), tri, B07 (focus, Échap), B08 (focus sur le champ ciblé), B10, barre basse, pied de page, POST sans CSRF refusé (403), requête hostile échappée.
Défaut trouvé par ces tests et corrigé : le conteneur des ronds d'en-tête interceptait les clics sur le champ de recherche (recouvrement).

## Accessibilité
axe-core : 13 analyses (7 largeurs + B07, B10 et B08 ouverts) : **1 violation `target-size`** (320 px, bouton Filtres « partiellement masqué » : il se trouve au bord bas de la fenêtre de mesure, sous la barre basse flottante) ; aux autres largeurs, au plus des boutons panier recouverts temporairement par cette même barre selon la position de défilement. Cause unique : barre basse flottante de la maquette (arbitrage B2-10) ; actions accessibles par défilement (marge de 120 px) et au clavier. Cibles tactiles : boutons panier 42 px et cœurs 34 px (zone étendue à 44 px), pilules de filtres 40 px (44 px sous 700 px). Contrastes mesurés (324 zones) : 0 sous le seuil. Débordement horizontal : 0 px (144 captures de la série B02 : 6 largeurs). Focus visible partout. **NON RÉALISÉ** : lecteur d'écran, iOS/Android réels, Firefox, Safari, test utilisateur.

## Performance (laboratoire sévère, 5 répétitions ; terrain non mesuré)
| LCP médian | LOT 08 | R2 | V03 | V04 |
|---|---|---|---|---|
| B02 (ms) | 8496 | 9456 | 7124 | **7136** (CLS 0 ; 605 Ko) |
Équivalent à V03, meilleur que LOT 08 et R2.

## Sécurité et non-régression
Suite complète locale PostgreSQL 16 : 1634 tests, 1 échec de sélecteur (classe du corps de la boutique, `test_r2`), corrigé ; après correction : 111 tests ciblés OK ; `collectstatic` de production (stockage à manifeste) rejoué : OK. `ruff check`, `ruff format --check`, `manage.py check`, `makemigrations --check` : OK. CSP sans script ni style inline ; POST favori et panier sans jeton refusés ; saisie hostile échappée ; aucun secret ; CI sur le SHA exact : voir la réponse.

## États
Réel (42 articles), filtré par catégorie, filtré par prix, recherche sans résultat (état vide) : capturés (`etats_et_zooms`). Erreur : sans objet sur cette page. Fermé : Note, Liste, étincelle, pagination.

## Retour arrière
`git revert` des commits V04 B02 ; B01 inchangée ; aucune migration.

## Décision attendue
« Je valide B02, passe à B03 » ou liste des corrections (réponses à `B02/ARBITRAGES.md`).
