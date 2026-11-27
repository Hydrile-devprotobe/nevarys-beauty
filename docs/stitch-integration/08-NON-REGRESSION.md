# Non-régression

| Contrôle | Commande | Résultat | Statut |
|---|---|---|---|
| Lint Python | `uv run ruff check .` | All checks passed | VALIDÉ |
| Format | `uv run ruff format --check .` | 203 fichiers conformes | VALIDÉ |
| Vérifications Django | `manage.py check --fail-level WARNING` | 0 problème | VALIDÉ |
| Migrations | `makemigrations --check --dry-run` | Aucune migration (aucun modèle modifié) | VALIDÉ |
| Tests Django (PostgreSQL 16 local, réglages `nevarys.settings.test`) | `coverage run manage.py test --noinput` | **211 tests OK** (202 avant + 9 nouveaux), 114 s | VALIDÉ |
| Couverture | `coverage report --fail-under=85` | **88 %** | VALIDÉ |
| Nouveaux tests | `storefront/tests/test_imperial_nocturne.py` | univers par catégorie vendue ; ajout rapide (variante unique en stock, CSRF, même vue `panier_ajouter`) ; plusieurs formats → fiche ; rupture sans bouton ; « Complétez votre rituel » limité à la catégorie ; vignette de l'ouverture (prix, stock réels) ; ouverture sobre sans vignette ; aucune saisie de code secret ; aperçu WORKSHOP sans formulaire d'achat | VALIDÉ |
| Parcours fonctionnels (Playwright) | `node scripts/responsive/parcours.js` | **43/43** : menus BEAUTY 320/768/1280, sans JavaScript (menu, ajout au panier), achat complet 360 px jusqu'au prestataire **simulé** et au suivi « Paiement confirmé », WORKSHOP 360/1280 (connexion, menu, navigation), espacement 1.4.12, texte 200 %, clavier | VALIDÉ |
| Audit responsive | `node scripts/responsive/audit.js` | **1 134 mesures** (54 pages × 21 formats, 320 × 568 → 3840 × 2160, paysages) : 0 échec de chargement, 0 débordement du document, 0 élément hors écran, 0 cible < 24 px, 0 élément interactif masqué ; seuls codes non 200 : les pages 404 attendues | VALIDÉ |
| CSP | En-tête inchangé (`default-src 'self'`…) ; pages rendues : 0 attribut `style=`, 0 script en ligne, 0 référence CDN | VALIDÉ |
| Application mobile | `npm run typecheck` ; `npm test` | types OK ; 9/9 tests unitaires | VALIDÉ |
| Application mobile (rendu) | `expo export --platform web` + Chromium 390 × 844 | 7 polices chargées, 0 erreur JavaScript, parcours accueil → boutique → fiche → panier → livraison | VALIDÉ |
| Application Android (APK) | workflow `android.yml` | Non lancé (nécessite un push) | NON TESTÉ |
| iOS | — | Pas d'environnement macOS | NON TESTÉ |
| Navigateurs Firefox, Safari | — | Chromium seul disponible | NON TESTÉ |
| CI GitHub (ci.yml, image Docker, recette HTTP) | — | Non déclenchée (aucun push) | NON TESTÉ |
| Image Docker / Caddy | — | Pas de démon Docker dans cet environnement ; pages Caddy vérifiées dans l'audit (`statique-*`) | NON TESTÉ (image) |

## Comportements métier vérifiés inchangés

Prix et totaux calculés côté serveur, réservation de stock au paiement, idempotence des tentatives, webhooks signés, MFA et rôles, CSRF (tous les formulaires ajoutés portent le jeton), sessions, journal d'audit, API mobile (`/api/catalog`, `/api/checkouts`) : aucun fichier Python de ces domaines n'a été modifié ; seule `storefront/views.py` ajoute deux données de présentation en lecture (`univers`, `associes`).

## Signalements de l'audit à connaître

- `statique-application` : « Failed to load resource » sur le monogramme, car l'audit ouvre la page Caddy en `file://` alors qu'elle référence `/static/…` (servi en production). Déjà présent avant V5.
- Administration Django : tableaux à défilement horizontal localisé sur téléphone (inchangé, point ouvert du lot responsive).
