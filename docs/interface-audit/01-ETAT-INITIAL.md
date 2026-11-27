# État initial (avant modification V6)

## Méthode

1. Lecture du dépôt : `git log` (HEAD `62ff668`, branche `claude/nevarys-cameroun-b2c-fnskkl`, un commit V5 local non poussé), README, `nevarys/hosts.py`, `urls_beauty.py`, `urls_workshop.py`, `workshop/urls.py`, `accounts/urls.py`, `workshop/sections.py`, `accounts/roles.py`, vues, formulaires, gabarits, tests et `mobile/src`.
2. Démarrage local selon `docs/responsive/README.md` : PostgreSQL 16 local jetable, données d'audit fictives (`scripts/responsive/donnees_audit.py`), prestataire **simulé**, aucun accès recette ou production, aucune donnée personnelle.
3. Exploration automatique par rôle (`scripts/interface-audit/explorer.py`) : 869 pages visitées en GET ; comptes de test Direction, Catalogue et Communication, Logistique.
4. Captures des écrans à modifier (`captures/avant`) et reprise des captures V5 (`docs/stitch-integration/captures`) comme références visuelles de départ.
5. Distinction page / état / variante / composant : les routes techniques (webhooks, API, `healthz`, `readyz`, dérivés d'images) ne sont pas comptées comme interfaces.

## Architecture vérifiée

| Élément déclaré | Constat |
|---|---|
| Django 5.2, Python 3.13, PostgreSQL 17 | Conforme (PostgreSQL 16 en local, 17 en CI) |
| Routage strict par hôte | `HostRoutingMiddleware` : BEAUTY, WORKSHOP, sondes ; hôte inconnu → 400 |
| BEAUTY | `/`, `/boutique/`, `/collection/<slug>/`, `/produit/<slug>/`, `/panier/`, `/commande/`, `/commande/retour/`, `/suivi/`, `/suivi/<jeton>/` (+ statut, SAV), `/aide/`, page prestataire simulé, API `catalog` et `checkouts`, `robots.txt` ; `/application/` servi par Caddy |
| WORKSHOP | `/comptes/` (connexion, vérification, enrôlement, MFA, déconnexion), tableau de bord, catalogue, collections, médias, campagnes, stock, commandes, rapprochement, SAV, `/admin/` ; route générique `<slug>/` pour les « modules à venir » |
| Rôles | Direction (toutes permissions + référentiels dans l'administration), Catalogue et Communication, Logistique |
| Sécurité | MFA (django-otp), verrouillage (axes), CSRF, CSP `'self'`, journal d'audit, idempotence des paiements, webhooks signés : inchangés |

## Constats

| # | Constat | Gravité | Espace |
|---|---|---|---|
| C1 | **Erreur 500** à l'édition d'une catégorie déjà utilisée par des produits (`/admin/catalog/categorie/<id>/change/`) : champ `slug` à la fois prérempli et en lecture seule | P0 (référentiel inaccessible) | WORKSHOP / administration |
| C2 | **Rapprochement** : l'export CSV et les totaux affichés ne portent que sur les 300 dernières transactions, sans le signaler | P0 (donnée financière incomplète) | WORKSHOP |
| C3 | **Liens morts** dans les aperçus (accueil de campagne, ouverture sur la fiche campagne, fiche produit) : liens `/produit/…`, `/collection/…`, `/boutique/` résolus sur l'hôte WORKSHOP → 404 (6 liens distincts relevés pour le rôle Catalogue) | P1 | WORKSHOP |
| C4 | **Réglages** : page d'attente « Ce module arrive au lot 4 » ; marché, zones et textes légaux visibles seulement dans l'administration | P1 | WORKSHOP |
| C5 | **Collections** : aucune création possible (ni WORKSHOP, ni administration) ; visuel d'ouverture non modifiable | P1 | WORKSHOP |
| C6 | **Commandes** et **SAV** : listes plafonnées à 200 lignes sans pagination ni avis | P1 | WORKSHOP |
| C7 | Aucune prévention de double soumission côté navigateur (le serveur reste idempotent pour le paiement) | P1 | Transverse |
| C8 | Texte d'aide de campagne mentionnant « Instrument Serif » (police retirée en V5) | P2 | WORKSHOP |
| C9 | Fiche collection : colonne « Produits et ordre » trop étroite (noms tronqués) | P2 | WORKSHOP |
| C10 | Lien « Application Android » → 404 en local | Aucune (servi par Caddy en production) | BEAUTY |
| C11 | Contrôles inactifs sur l'édition produit (prix pour le rôle Catalogue, publication tant que la fiche est incomplète) | Aucune (comportement voulu, permission serveur) | WORKSHOP |

Aucune erreur 500 sur BEAUTY ; aucune page `lorem ipsum`, aucun lien `#` ; permissions conformes (403 attendus : Catalogue et Logistique sur `/reglages/` et `/admin/`).

Bilan initial par espace : voir [00-BILAN.md](00-BILAN.md).
