# Routes et parcours

Source : exploration par rôle (`var/interface-audit/exploration-finale.json`, 864 pages, après corrections). « 200 » = page servie ; « 403 » = refus serveur attendu ; « — » = non exposé au rôle (absent de la navigation, 403 si appelé).

## BEAUTY (anonyme)

| Route | Interface | Statut |
|---|---|---|
| `/` | Accueil | 200 |
| `/boutique/` (`?cat=`, `?q=`, `?dispo=`, `?tri=`) | Boutique | 200 |
| `/collection/<slug>/` | Collection publique | 200 |
| `/produit/<slug>/` (`?variante=`) | Fiche produit | 200 |
| `/panier/` | Panier | 200 |
| `/commande/` | Livraison et paiement | 302 vers le panier si vide |
| `/commande/retour/` | Retour de paiement | 200 (session) |
| `/paiement-simule/<ref>/` | Prestataire simulé (recette) | 200 |
| `/suivi/`, `/suivi/<jeton>/`, `/suivi/<jeton>/sav/` | Suivi et SAV | 200 |
| `/aide/` | Livraison, retours, conditions | 200 |
| `/application/` | Téléchargement de l'APK | servi par Caddy (404 en local) |
| inconnue | 404 | 404 |

## WORKSHOP

| Route | Direction | Catalogue | Logistique |
|---|---|---|---|
| `/comptes/connexion/` (anonyme) | — | — | — |
| `/` tableau de bord | 200 | 200 | 200 |
| `/catalogue/`, `/catalogue/nouveau/`, `/catalogue/<id>/`, `/catalogue/<id>/apercu/` | 200 | 200 | — |
| `/collections/`, **`/collections/nouvelle/`**, `/collections/<id>/` | 200 | 200 | 403 (testé) |
| `/medias/`, `/medias/<uuid>/` | 200 | 200 | — |
| `/campagnes/`, `/campagnes/nouvelle/`, `/campagnes/<id>/`, `/campagnes/<id>/apercu/` | 200 | 200 | — |
| `/stock/`, `/stock/<sku>/` | 200 | — | 200 |
| `/commandes/` (pagination), `/commandes/<ref>/` | 200 | — | 200 |
| `/sav/` (pagination), `/sav/<numero>/` | 200 | — | 200 |
| `/rapprochement/` | 200 | — | — |
| **`/reglages/`** | 200 | 403 | 403 |
| `/admin/` (comptes, rôles, journal, marché, zones, catégories, fiscalité, politiques) | 200 | 403 | 403 |
| `/comptes/mfa/` | 200 | 200 | 200 |

En gras : interfaces créées en V6.

## Parcours métier vérifiés

| Parcours | Preuve | Statut |
|---|---|---|
| Achat invité : boutique → fiche → panier → livraison → prestataire **simulé** → retour → suivi « Paiement confirmé » | `parcours.js` (Achat 360 px), `storefront/tests/test_achat.py` | VALIDÉ |
| Ajout rapide depuis une carte (variante unique en stock) | `test_imperial_nocturne` | VALIDÉ |
| Suivi par lien privé, SAV | tests Django, exploration | VALIDÉ |
| Connexion WORKSHOP, menu mobile, navigation | `parcours.js` (WORKSHOP 360/1280) | VALIDÉ |
| MFA (vérification, enrôlement, codes de secours, verrouillage) | `accounts/tests` | VALIDÉ (tests) ; MFA désactivé sur le serveur d'exploration |
| Catalogue : création, édition, publication, aperçu | `test_catalogue_workshop`, exploration | VALIDÉ |
| Collection : création, visuel, produits, publication | `test_completude_v6`, capture après | VALIDÉ |
| Campagne : création, programmation, aperçu | `campaigns/tests` | VALIDÉ |
| Stock : ajustement motivé | `inventory/tests` | VALIDÉ |
| Commandes : préparation, expédition, anomalie, remboursement manuel | `test_commandes_workshop` | VALIDÉ |
| Rapprochement : import de relevé, export complet | `test_completude_v6` | VALIDÉ |
| Réglages : lecture, modification via l'administration | `test_completude_v6`, `AdministrationCategorieTests` | VALIDÉ |
| Application mobile : catalogue → panier → paiement → suivi | tests unitaires, export web 390 px (mode démonstration) | PARTIEL (appareil réel NON TESTÉ) |
