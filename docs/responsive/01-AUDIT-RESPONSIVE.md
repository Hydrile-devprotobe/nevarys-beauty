# Audit responsive initial

## Méthode

- Base PostgreSQL 17 locale **jetable**, données de démonstration et catalogue initial, trois commandes fictives (payée, en attente, refusée), une demande SAV, prestataire de paiement **simulé**.
- Serveur Django avec les réglages locaux, **DEBUG désactivé** (vraies pages d'erreur, statiques servis par WhiteNoise), deux instances : second facteur désactivé (parcours WORKSHOP) et exigé (écrans MFA).
- Harnais Playwright (Chromium) : `scripts/responsive/audit.js`, 54 pages × 21 viewports = 1 134 mesures. Pour chaque mesure : débordement du document, éléments hors écran hors zone défilante, cibles < 24 px (avec l'exception d'espacement WCAG 2.5.8) et de 24 à 44 px, éléments interactifs recouverts, texte coupé, erreurs JavaScript, code HTTP.
- Revue visuelle de planches de captures (360, 768, 1440, 2560 px, paysage 844 × 390).

Deux artefacts d'environnement ont été écartés avant l'audit : des erreurs 500 dues au serveur de développement (une connexion PostgreSQL par fil d'exécution, limite de 100 atteinte) et un 404 de la page de paiement simulé dû au jeu de données d'audit (référence marchande au lieu de la référence prestataire). Aucun des deux n'est un défaut de la plateforme.

## Constats classés

**P0 — bloquant** : aucun. Aucune page ne débordait horizontalement, l'achat et WORKSHOP fonctionnaient.

**P1 — critique**

| # | Constat | Interface | Preuve |
|---|---|---|---|
| 1 | Total tronqué dans la barre d'achat (« 35 000 FCF ») | BEAUTY panier ≤ 390 px | capture `captures/beauty/beauty-panier_360x640_avant.jpg` |
| 2 | En-tête mobile de ~180 px (logo, environnement, navigation, utilisateur) : un tiers d'un écran de 640 px, la totalité en paysage | WORKSHOP < 900 px | `captures/workshop/ws-tableau_360x640_avant.jpg` |
| 3 | `viewport-fit=cover` sans marges `safe-area-inset` : contenu sous l'encoche en paysage | BEAUTY, WORKSHOP | lecture de `templates/includes/tete.html` et du CSS |
| 4 | Polices en `px` : la taille de caractères choisie dans le navigateur est ignorée | tout le web | 90 déclarations `font-size` en px |
| 5 | Application : orientation verrouillée en portrait, coquille de 540 px, grille fixe à 2 colonnes | mobile, tablettes, pliables | `mobile/app.config.js`, `mobile/src/App.tsx` |

**P2 — important**

| # | Constat | Interface |
|---|---|---|
| 6 | Sous 1024 px, l'icône « menu » menait seulement à /boutique : collection non accessible depuis l'en-tête | BEAUTY |
| 7 | Navigation défilante horizontale : 10 entrées sur 12 hors champ, sans indice | WORKSHOP < 900 px |
| 8 | Tableaux non empilés (articles de commande, variantes, campagnes, inspection SAV, collection) ; 338 mesures avec défilement horizontal localisé | WORKSHOP |
| 9 | 1 711 cibles de 24 à 44 px sur écran tactile (liens de tableau de 17 px, champs de 40 px) | WORKSHOP surtout |
| 10 | Paysage : en-tête collant + barre d'achat fixe ≈ 45 % de la hauteur ; photo produit pleine hauteur | BEAUTY |
| 11 | Clavier iOS non géré ; hauteurs fixes (ouverture 332 pt, photo 285 pt) | application |
| 12 | Filtres chevauchant les en-têtes de colonnes (768–1024 px) ; 45 cibles < 24 px | administration Django |

**P3 — amélioration**

| # | Constat |
|---|---|
| 13 | Icônes de l'en-tête BEAUTY réduites à 43 px par le flex |
| 14 | Largeur figée à 1 240 px : grand vide de 1920 à 3840 px |
| 15 | Filtres de la boutique : ~280 px avant le premier produit à 360 px |
| 16 | Puces et onglets défilants à 320 px |
| 17 | Application : puces 42 pt, bouton d'ouverture 43 pt, pastille du panier de hauteur fixe |
| 18 | Pas de prise en compte de `forced-colors`, `prefers-contrast`, ni de feuille d'impression |

Détail par mesure : `scripts/responsive/synth.py` sur la sortie `avant.json` (non versionnée, régénérable).
