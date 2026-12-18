# R2 — Ecosystem Integration (24 interfaces)

Branche : `refonte/r2-ecosystem-integration`. Base LOT 08 : `42f1fa87daabf9631f83cb372ad6b22369bae51f`. Pilote : `a3b9cf28`.
R1 V02 validé le 15/12/2026 (ZIP `NEVARYS_LOT_R1_GLOBAL_DESIGN_FOUNDATION_V02.zip`, SHA-256 `45fa4298…fb42e`, 54 sommes valides).
Aucun déploiement, aucune fusion, aucun tag : voir `rapports/LOT_R2/GUIDE_RECETTE_ET_ROLLBACK_R2.md`.

## Architecture de la couche
- `static/css/nevarys-r2.css` — couche **bornée à `.nv-r1`**, chargée après `nevarys.css` ; primitives V02, thèmes
  `data-nv-theme` (`beauty`, `affiliation`, `workshop`) et scène `data-nv-scene="entree"` (B01 noir/or). Aucun style global.
- `static/js/r2.js` — superpositions B07 recherche, B08 filtres, B09 aperçu rapide, B10 panier : `<dialog>` natif modal
  (focus initial, Échap, arrière-plan inerte, focus restitué). Sans JavaScript : champ de recherche, colonne de filtres,
  fiche produit et page `/panier/` fonctionnent comme avant. Aucun stockage navigateur, aucun appel hors de l'origine.
- Gabarits : `storefront/base.html` (thème par route, barre flottante mobile, script), `boutique.html` (bouton Filtres,
  pastilles de catégorie), `affiliation/presentation.html` (héros A01) ; `comptes/base.html`, `workshop/base.html`.
- Aucune migration, aucun modèle, aucune route, aucune dépendance, aucune police externe, aucun changement de permission.

## Contrôles reproductibles (`scripts/r2/`)
`donnees_r2.py` (données fictives), `capture.js` (24 interfaces × largeurs), `controles.js` (axe-core WCAG 2.2 AA,
superpositions, CSP, repli sans JS), `contrastes.js` + `contrastes.py` (contrastes sur couleurs rendues), `perf.js`
(laboratoire), `inventaire.py` (registre 24 lignes). Test Django : `core/tests/test_r2.py`.

## Retour arrière
Par couche : retirer `.nv-r1` des trois gabarits de base, ou `git revert` du commit R2 ; aucune donnée à restaurer.
