# Journal des modifications responsive

## Web — styles et scripts

- `static/css/nevarys.css` : jetons `--marge-g/--marge-d` (zones sûres), `--largeur-max`, `--largeur-max-w` ; polices en `rem` ; `svh`/`dvh` ; barre d'achat (total jamais coupé) ; menu mobile BEAUTY ; barre compacte et menu vertical WORKSHOP ; tableaux en cartes par *container query* ; grille produits intrinsèque ; filtres compacts ; cibles 44 px sur pointeur grossier ; paysage bas ; très grands écrans ; `prefers-contrast`, `forced-colors`, impression.
- `static/css/sans-js.css` (nouveau) : menus dépliés sans JavaScript.
- `static/css/admin-nevarys.css` (nouveau) : administration Django sur tablette et au doigt.
- `static/js/menu.js` (nouveau) : menus repliables (`aria-expanded`, Échap, retour du focus).
- `static/js/workshop.js` : rôles ARIA explicites des tableaux empilés.

## Web — gabarits

- `templates/includes/tete.html` : feuille `<noscript>` et `menu.js`.
- `templates/admin/base_site.html` (nouveau) : copie conforme Django + feuille d'adaptation.
- `storefront/templates/storefront/base.html` : bouton et menu mobile (boutique, collection, catégories, suivi, aide).
- `storefront/templates/storefront/boutique.html` : tri et « Appliquer » sur une ligne.
- `workshop/templates/workshop/base.html` : bouton Menu, menu repliable, détail d'environnement.
- `workshop/templates/workshop/{campagnes/liste,catalogue/collection,catalogue/liste,catalogue/produit,commandes/detail,commandes/sav_detail}.html` : tableaux empilables et libellés de cellules.

## Application mobile

- `mobile/src/layout.ts` (nouveau) et `mobile/tests/layout.unit.test.ts` (nouveau).
- `mobile/src/App.tsx` : mise en page adaptative, clavier, cibles, paysage, tablette.
- `mobile/app.config.js` : orientation libre.
- `mobile/package.json` : script de test incluant la mise en page.

## Outils et documentation

- `scripts/responsive/` (nouveau) : données d'audit jetables, serveurs d'audit, harnais multi-écrans, parcours, synthèse.
- `docs/responsive/` (nouveau) : 16 documents et captures avant/après.

Aucune migration, aucune dépendance ajoutée, aucune modification de route, d'API, de modèle, de permission ou de configuration de déploiement.
