# Journal des modifications (V6)

| Fichier | Modification | Constat |
|---|---|---|
| `catalog/admin.py` | Préremplissage du slug désactivé quand il est en lecture seule | C1 |
| `workshop/commandes.py` | Pagination (50) des commandes et du SAV avec filtres conservés ; rapprochement : totaux et export sur toute la période, affichage des 300 plus récents avec avis | C2, C6 |
| `workshop/templates/workshop/_pagination.html` (nouveau) | Pagination partagée | C6 |
| `workshop/templates/workshop/commandes/liste.html`, `sav_liste.html`, `rapprochement.html` | Pagination, avis de troncature | C2, C6 |
| `workshop/apercu.py` (nouveau) | `liens_vers_beauty` : liens internes des gabarits publics → BEAUTY (nouvel onglet) | C3 |
| `workshop/campagnes.py`, `workshop/catalogue.py` | Application aux aperçus et à l'ouverture intégrée ; création de collection ; publication du visuel modifié d'une collection publiée ; lien public | C3, C5 |
| `workshop/reglages.py`, `workshop/templates/workshop/reglages.html` (nouveaux) | Page Réglages (Direction) | C4 |
| `workshop/urls.py`, `workshop/sections.py` | Routes `reglages/`, `collections/nouvelle/` ; module Réglages disponible | C4, C5 |
| `workshop/formulaires.py` | `visuels_site`, champ visuel de collection, `NouvelleCollectionForm` ; aide « Playfair Display » | C5, C8 |
| `workshop/templates/workshop/catalogue/collections.html`, `collection.html`, `nouvelle_collection.html` (nouveau) | Bouton de création, vignette, lien public, deux colonnes | C5, C9 |
| `operations/models.py`, `operations/migrations/0005_action_collection_creee.py` (nouveau) | Action d'audit `collection_creee` | C5 |
| `static/js/menu.js` | Envoi unique des formulaires POST | C7 |
| `static/css/nevarys.css` | `.liste-definitions`, `.visuel-collection`, état `aria-busy` | C4, C5, C7 |
| `workshop/tests/test_completude_v6.py` (nouveau) | 14 tests | — |
| `scripts/interface-audit/explorer.py` (nouveau) | Exploration par rôle | — |
| `scripts/responsive/audit.js` | Page `ws-collection-nouvelle` ajoutée à l'audit | — |
| `docs/interface-audit/` (nouveau) | Rapports, inventaire, captures | — |
