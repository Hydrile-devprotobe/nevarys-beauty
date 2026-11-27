# Journal des modifications (V5 — Imperial Nocturne)

## Fondations

- `static/css/nevarys.css` : en-tête et `@font-face` (Manrope, Playfair Display, italique) ; jetons `--nx-*` ; rôles historiques réaffectés ; `color-scheme: dark` ; typographie (échelles DESIGN.md, chiffres tabulaires) ; boutons (or, discret impérial, magenta, danger, lien), champs, options, avis, statuts, chronologie, accordéons, `dialog` ; jetons de motion et bloc « motion et compléments Stitch » ; contraste renforcé ajusté au thème sombre ; vitrine plafonnée à 1440 px même au-delà de 2400 px (WORKSHOP reste fluide).
- `static/fonts/` : ajout `manrope-latin-wght.woff2`, `playfair-display-latin-wght.woff2`, `playfair-display-latin-wght-italic.woff2`, licences OFL ; suppression des deux fichiers Instrument Serif devenus inutiles (le prototype `design/prototype` garde sa copie) ; Inter conservée pour les visuels de démonstration générés.
- `templates/includes/tete.html` : `theme-color` nocturne, `color-scheme`, feuille de style avant le préchargement, préchargement de Manrope seule.
- `static/img/` : variantes claires des logos et monogramme or aux teintes de la charte ; le filigrane BEAUTY utilise le monogramme or.
- `static/css/admin-nevarys.css` : variables de l'administration Django (en-tête, fil d'Ariane, boutons).

## BEAUTY

- `storefront/templates/storefront/base.html` : bandeau d'annonce, logo clair, recherche dans l'en-tête et dans le menu mobile, devise, réassurance, pied en 4 colonnes, bas de pied avec paiements.
- `_accueil_contenu.html`, `_ouverture_campagne.html`, nouveaux `_atouts.html` et `_vedette.html` : ouverture en deux colonnes (conteneur `ouverture-conteneur` + container query), section « Nos univers », bandeau paiement ; l'attribut `data-campagne` et le titre de campagne sont conservés.
- `_carte.html` : carte Stitch, format, ajout rapide pour une variante unique en stock (POST CSRF vers `panier_ajouter`), « Choisir un format » sinon, bouton inactif en aperçu WORKSHOP.
- `collection.html`, `produit.html` (« Complétez votre rituel »), `_fiche.html` (prix dans le bouton à partir de 1024 px), `achat/commande.html` (cartes opérateur MTN / Orange avec marque), `500.html` (logo clair).
- `storefront/views.py` : `accueil` calcule une seule fois la liste des produits et ajoute `univers` (fonction `univers_de`) ; `produit` ajoute `associes` (même catégorie, au plus 4).

## WORKSHOP

- Bloc WORKSHOP de `nevarys.css` réécrit : barre latérale nocturne, en-tête vitré, KPI, panneaux, onglets, tableaux, médias, frise, aperçu, connexion vitrée ; bouton « Menu » mobile.
- `workshop/templates/workshop/500.html`, `accounts/templates/comptes/base.html` : logo clair.

## Pages statiques

- `deploy/caddy/maintenance.html`, `deploy/caddy/indisponible.html`, `deploy/application/index.html` : palette sombre, Playfair / Manrope (avec replis système), monogramme or.

## Application mobile

- `mobile/src/theme.tsx` : palette identique au web, familles de polices par graisse, jetons de motion, `useReduceMotion`, composant `Appear`, bouton or / discret avec retour d'appui, icône bouclier.
- `mobile/src/App.tsx` : chargement des polices avant masquage de l'écran de lancement, entrées animées, cartes vitrées, accents MTN / Orange, mention « jamais de code secret », styles sombres.
- `mobile/app.config.js` : fonds d'écran de lancement et d'icône adaptative `#120A18`.
- `mobile/assets/brand.png` : logo clair (rendu depuis `nevarys-beauty-ivoire.svg`).
- `mobile/package.json` / `package-lock.json` : `expo-font` 57.0.4 (déjà présent via Expo, désormais déclaré), `@expo-google-fonts/manrope` 0.4.3, `@expo-google-fonts/playfair-display` 0.4.2 (versions figées).

## Tests et documentation

- `storefront/tests/test_imperial_nocturne.py` : 9 tests.
- `docs/stitch-integration/` : 12 rapports et 22 captures ; `README.md` et `mobile/STORES.md` mis à jour (charte, couleur de fond des icônes).
