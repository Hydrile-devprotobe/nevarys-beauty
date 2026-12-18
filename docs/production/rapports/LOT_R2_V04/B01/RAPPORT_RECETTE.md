# B01 — Cinematic Entrance : rapport de recette

**Statut : B01 — À VALIDER** (preuves et tests complets ; écarts visuels et arbitrages ouverts). Aucune validation du propriétaire n'est enregistrée ; B02 n'est pas commencé.

## Identification
- PNG : `01_MAQUETTES_CONTRACTUELLES/BEAUTY/B01_01_Cinematic_Entrance_Accueil.png`, 1055 × 1491, SHA-256 `dcdb8e13f00ae01f42150c53288f894d6365614d55ae66240bfb9cf786080236` (vérifié ; identique à la V03).
- Code : SHA de la livraison = HEAD de la branche `refonte/r2-ecosystem-integration` (indiqué dans la réponse ; un fichier ne peut contenir l'empreinte de son propre commit). SHA initial : `c67a01d`.
- Hôte/routes : BEAUTY ; `/` (nom `accueil`) ; liens vers `/boutique/`, `/assistant/`, `/compte/`, `/panier/`, `/produit/<slug>/`.
- Entrée V04 : prompt 48 985 octets (SHA-256 `5ae927d4…0f495` conforme) ; archive : 52/52 fichiers du manifeste conformes, 24 PNG conformes à `INDEX_SHA256.json`.

## Fichiers remplacés / supprimés / conservés
- **Remplacés** : `storefront/templates/storefront/_accueil_contenu.html` (réécrit), en-tête d'accueil de `base.html`.
- **Ajoutés** : `static/css/nv4.css`, `storefront/templates/storefront/_carte_accueil.html`, `storefront/templatetags/b01.py`, `static/v3/b01-portrait.webp`, `storefront/tests/test_b01.py`, outils `scripts/r2/v4/*`.
- **Supprimés** : `static/v3/b01-modele.webp`, `b01-scene.webp`, `b01-elixirs.webp`, `b01-soin.webp` (découpes V03 remplacées) ; règles `nv3.css` devenues orphelines (84 règles, 36 511 → 27 515 octets, par `orphelins_css.py` après recherche des usages statiques et dynamiques ; `nv-sup--*` conservées car composées par `nv3.js`).
- **Conservés** : `nevarys.css` (primitives des autres interfaces non encore reconstruites), `_carte.html` (B02 et autres), `_vedette.html` (état campagne/collection), pied de page complet, back-end intégral.

## Mesures visuelles (état réel : collection mise en avant ; bandeaux d'environnement et d'annonce masqués pour la comparaison seulement)
| Mesure | Valeur |
|---|---|
| SSIM moyen (non un pourcentage de fidélité) | 0,4425 (état sobre : 0,4479) |
| ΔE00 moyen / médian (CIEDE2000 réel, vecteurs de Sharma vérifiés à 4·10⁻⁵) | 16,92 / 8,30 (sobre : 16,23 / 7,92) |
| Pixels ΔE00 > 3 | 70,6 % |
| Objets mesurés dans ±2 px (86 objets mesurés sur 129) | **17 / 86 — seuil non atteint** |
| Aplats ΔE00 ≤ 3 | 5 aplats conformes (0,46 à 1,56) ; 1 hors seuil (puce active, 8,75) ; 1 non aplat |
Cause principale des écarts : photographies de la maquette (portrait détouré mais scène produit, flacons, visuels de collections, cartes) remplacées par des médias réels ou une scène CSS ; polices estimées ; pictogrammes redessinés ; textes de produits réels. Tous les écarts perceptibles restent ouverts (ARBITRAGES.md).
Méthode, formules et versions : `scripts/r2/v4/compare.py`, `mesurer_ref.py`, `ecarts.py` (numpy 2.5.3, Pillow 12.3.0). Diff non masqué publié ; seul masque : bandeaux d'environnement/annonce (listés).

## Interconnexions (MATRICE_INTERCONNEXIONS.csv, TESTS.csv)
129 objets inventoriés : 44 contrôles PASS, 1 BLOQUÉ SERVICE (CTA Concierge : service assistant non configuré, test de non-activation), 2 NON APPLICABLES (catégories absentes du catalogue), 82 décoratifs ou textes justifiés. 166 tests Playwright (anonyme et client, souris, clavier, tactile 390 px, sans JavaScript, POST CSRF) : **164 PASS, 0 FAIL, 2 BLOQUÉ SERVICE**. Aucun lien mort (pied de page : tous les liens internes répondent ; `/application/` est servi par Caddy, vérifié par la recette HTTP de la CI).

## Accessibilité (WCAG 2.2 AA visé, pas de certification)
axe-core : 9 analyses (320/390/768/1024/1055/1440/1920 px + B07 et B10 ouverts) : **0 violation**. Débordement horizontal : 0 px à toutes les largeurs. Focus visible sur tous les éléments tabulés. Cibles : toutes ≥ 44 px (sauf lien d'évitement masqué 43 px et un lien de pied de page 41 × 44). Contrastes mesurés (208 zones) : 2 sous le seuil, artefact du titre en dégradé (contraste du dernier palier calculé > 6:1). **NON RÉALISÉ** : lecteur d'écran, iOS/Android réels, Firefox, Safari, test utilisateur.

## Performance (laboratoire sévère : 390 × 844, ≈ 50 Ko/s, latence 400 ms, CPU × 4 ; 5 répétitions ; terrain non mesuré)
| LCP médian | LOT 08 | R2 | V03 | V04 |
|---|---|---|---|---|
| B01 (ms) | 6220 | 7168 | 9580 | **7704** (max 7844 ; FCP 5740 ; 658 Ko ; CLS max 0,0012) |
Après correction (visuel du hero chargé en différé, non prioritaire) : −19 % vs V03 ; **+7,5 % vs R2 : régression résiduelle déclarée** (CSS historique de 105 Ko encore chargé ; polices Playfair). Ouvertures de superpositions : recherche 282 ms, panier 358 ms (inclut l'attente réseau).

## Sécurité et non-régression
Tests : suite complète PostgreSQL 16 = **1627 tests OK** (1 ignoré) sur la version précédant les derniers ajustements de style ; après ceux-ci : 207 tests ciblés OK (storefront, CSP des gabarits, contrat R2, campagnes, coffrets, entreprise). CI : le run sur `d39fd7b` a signalé 4 jobs verts sur 5 ; le job « Image et recette HTTP de production » a échoué (`collectstatic` à manifeste : `nv3.css` référençait `v3/b01-modele.webp`, découpe supprimée par B01). Défaut réel, non détecté en local car la collecte locale n'utilise pas le stockage à manifeste ; corrigé (règles `.nv3-hero__modele` et `.nv3-hero__scene` retirées), test `RessourcesCssPresentes` ajouté et collecte de production rejouée localement. CI sur le SHA final : voir la réponse. `ruff check`, `ruff format --check`, `manage.py check`, `makemigrations --check` : OK. CSP sans script ni style inline (test des gabarits) ; POST favori sans jeton CSRF refusé (403) ; saisie de recherche hostile échappée. Bandit (périmètre storefront et scripts V04) : 0 élevé, 0 moyen ; aucun secret détecté dans le diff.

## États
Réel (collection en cours) et sobre (aucune collection) : capturés. Vide (aucun produit publié) : couvert par test (« La boutique se prépare », aucune carte). Erreur : sans objet sur cette page (aucun formulaire d'envoi) ; POST favori invalide couvert. Fermé : concierge indisponible.

## Retour arrière
`git revert` des commits V04 B01 ; tag local `r2-avant-v04` (c67a01d, non poussé) ; aucune migration, aucune donnée modifiée. Fichiers V03 supprimés récupérables par `git checkout c67a01d -- <chemin>`.

## Décision attendue
« Je valide B01, passe à B02 » ou liste des corrections (réponses à ARBITRAGES.md A1–A14).
