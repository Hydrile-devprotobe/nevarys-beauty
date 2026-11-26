# Rapport de tests

Environnement : conteneur Linux, Chromium (Playwright pré-installé), PostgreSQL 17 local **jetable**, Django avec réglages locaux et DEBUG désactivé, prestataire de paiement **simulé**. Aucun paiement réel, aucune donnée réelle. Tous les tests sont des **émulations** (viewport, tactile, orientation) : aucun appareil physique.

## 1. Audit multi-écrans automatisé

`scripts/responsive/audit.js` — 54 pages × 21 viewports = **1 134 mesures**.

Viewports : 320×568, 360×640, 375×667, 390×844, 393×852, 412×915, 430×932, 600×960, 768×1024, 820×1180, 1024×768, 1280×720, 1366×768, 1440×900, 1920×1080, 2560×1440, 3440×1440, 3840×2160, et en paysage 568×320, 844×390, 915×412.

| Contrôle | Résultat final |
|---|---|
| Échecs de chargement | 0 |
| Codes HTTP inattendus | 0 (seules les deux pages 404 volontaires) |
| Débordement horizontal de page | 0 |
| Éléments hors écran hors zone défilante | 0 |
| Cibles < 24 px | 0 |
| Éléments interactifs recouverts | 0 |
| Texte coupé | 0 (hors textes volontairement masqués pour lecteurs d'écran) |
| Erreurs JavaScript | 0 (hors page APK ouverte en `file://`) |
| Tableaux à défilement horizontal (hors administration) | 0 |

## 2. Parcours fonctionnels

`scripts/responsive/parcours.js` — **43 / 43 réussis** :

| Statut | Parcours | Détail |
|---|---|---|
| OK | BEAUTY 320px : bouton menu visible |  |
| OK | BEAUTY 320px : menu replié au chargement |  |
| OK | BEAUTY 320px : aria-expanded=true après clic |  |
| OK | BEAUTY 320px : collection et catégories accessibles | Boutique, Parfums d'Orient, Parfums, Brumes et colognes, Déodorants, S |
| OK | BEAUTY 320px : liens du menu ≥ 44 px |  |
| OK | BEAUTY 320px : Échap referme et rend le focus |  |
| OK | BEAUTY 320px : aucun débordement menu ouvert |  |
| OK | BEAUTY 768px : bouton menu visible |  |
| OK | BEAUTY 768px : menu replié au chargement |  |
| OK | BEAUTY 768px : aria-expanded=true après clic |  |
| OK | BEAUTY 768px : collection et catégories accessibles | Boutique, Parfums d'Orient, Parfums, Brumes et colognes, Déodorants, S |
| OK | BEAUTY 768px : liens du menu ≥ 44 px |  |
| OK | BEAUTY 768px : Échap referme et rend le focus |  |
| OK | BEAUTY 768px : aucun débordement menu ouvert |  |
| OK | BEAUTY 1280px : navigation complète visible, bouton menu masqué |  |
| OK | Sans JS 360px : menu BEAUTY affiché |  |
| OK | Sans JS 360px : bouton de bascule masqué |  |
| OK | Sans JS 360px : ajout au panier fonctionnel |  |
| OK | Achat 360px : changement de variante (Glory Days) | variante=KALY-03 |
| OK | Achat 360px : total du panier lisible en entier | 15 000 FCFA |
| OK | Achat 360px : formulaire sans débordement |  |
| OK | Achat 360px : redirection vers la page du prestataire (simulé) | /paiement-simule/<référence>/ |
| OK | Achat 360px : retour et suivi « Paiement confirmé » | /suivi/<jeton> |
| OK | Achat 360px : aucune erreur JavaScript |  |
| OK | WORKSHOP 360px : connexion |  |
| OK | WORKSHOP 360px : barre supérieure compacte (≤ 72 px) | 60 px |
| OK | WORKSHOP 360px : toutes les sections visibles dans le menu | 11 entrées |
| OK | WORKSHOP 360px : navigation par le menu (Commandes) |  |
| OK | WORKSHOP 360px : menu replié sur la nouvelle page |  |
| OK | WORKSHOP 360px : catalogue sans débordement |  |
| OK | WORKSHOP 1280px : barre latérale complète, bouton Menu masqué |  |
| OK | Espacement WCAG 1.4.12 à 320px : / |  |
| OK | Espacement WCAG 1.4.12 à 320px : /boutique/ |  |
| OK | Espacement WCAG 1.4.12 à 320px : /produit/riggs-london-deodorant/ |  |
| OK | Espacement WCAG 1.4.12 à 320px : /aide/ |  |
| OK | Espacement WCAG 1.4.12 à 320px : /suivi/ |  |
| OK | Texte agrandi 200 % à 320px : / |  |
| OK | Texte agrandi 200 % à 320px : /boutique/ |  |
| OK | Texte agrandi 200 % à 320px : /produit/lattafa-hayaati/ |  |
| OK | Texte agrandi 200 % à 320px : /panier/ |  |
| OK | Texte agrandi 200 % à 320px : /suivi/ |  |
| OK | Texte agrandi 200 % à 320px : /aide/ |  |
| OK | Clavier : premier arrêt = « Aller au contenu » |  |

## 3. Tests existants (non-régression)

| Suite | Commande | Résultat |
|---|---|---|
| Django, PostgreSQL 17 | `manage.py test` (réglages de test) | **202 réussis** |
| Lint et format Python | `ruff check .` et `ruff format --check .` | OK |
| Vérifications Django | `manage.py check` | aucun problème |
| Migrations | `makemigrations --check --dry-run` | aucune migration (aucune nécessaire) |
| Statiques de production | `collectstatic` avec `CompressedManifestStaticFilesStorage` | OK, nouveaux fichiers dans le manifeste, `url()` du CSS résolues |
| Mobile : types | `npm run typecheck` | OK |
| Mobile : tests | `npm test` | **9 réussis** (5 existants + 4 de mise en page) |
| Mobile : rendu | export web Expo, 6 formats | aucun débordement, aucune erreur |

## 4. Non exécutés ici

- Appareils physiques Android, iPhone, iPad, pliables, Samsung Internet.
- Safari (WebKit) et Firefox (Gecko).
- Lecteurs d'écran réels.
- Workflows GitHub Actions (CI complète, image Docker et recette HTTP de production, compilation Android) : ils s'exécuteront au prochain envoi ; la recette HTTP vérifie des chaînes HTML qui ont toutes été conservées.
- Zoom à 400 % réel dans un navigateur de bureau (équivalent mesuré par le viewport 320 px).
