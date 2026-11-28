# Refonte du menu WORKSHOP — étapes 1 et 2

Date : 2026-11-28. **Décisions du propriétaire** : les 8 groupes sont validés ; commande assistée WhatsApp **non prioritaire** ;
paiement à la livraison : **non** (ni proposé ni développé).

## Ce qui change

- Barre latérale : 77 liens pour la Direction → **Accueil + 23 entrées** dans **8 groupes repliables**
  (le groupe courant reste ouvert ; tous les groupes sont ouverts pour les rôles qui ont 12 entrées ou moins).
- Chaque entrée rassemble des pages existantes, présentées en **onglets** en tête de page. Aucune adresse, aucune
  permission et aucune vue ne change : une adresse directe interdite répond toujours 403.
- **Accueil** : bloc « À traiter » (commandes à préparer, paiements à vérifier, SAV ouverts, conversations ouvertes,
  avis à modérer, promotions à valider, parrainages à examiner, stock bas), chacun selon le droit correspondant,
  et compteurs sur les entrées du menu. « Vos espaces » remplace la grille des 77 modules.
- **Mon profil** passe dans l'en-tête (icône utilisateur). « Équipe et journal » (administration Django) devient
  « Administration avancée », dans le groupe Administration.
- Code : `workshop/menu.py`, `workshop/templatetags/workshop_menu.py`, `workshop/templates/workshop/base.html`.
- Preuves : `workshop/tests/test_menu_regroupe.py` (5 tests, dont « chaque section rangée une seule fois »),
  `scripts/interface-audit/menu_v7.js` (Chromium 13/13, 1440 et 390 px), captures `docs/v7/captures/menu-v7-*.png`.

## Correspondance (entrée → onglets)

### Ventes

- **Commandes** : Commandes (`/commandes/`) · Préparation (`/preparation/`)
- **Clients** : Clients (`/clients/`) · Segments (`/clients/segments/`)

### Service client

- **Messages et tickets** : Messages (`/messagerie/`) · Tickets (`/tickets/`) · Satisfaction (`/satisfaction/`)
- **SAV et retours** : Demandes (`/sav/`) · Tableau (`/sav/tableau/`)
- **Avis** : Modération (`/avis/`)

### Catalogue

- **Produits** : Produits (`/catalogue/`) · Catégories (`/categories/`) · Marques et familles (`/referentiels/`) · Import CSV (`/import-produits/`)
- **Coffrets et Box** : Coffrets et Box (`/box/`) · Abonnés (`/box/abonnes/`) · Statistiques (`/box/tableau/`)
- **Collections** : Collections (`/collections/`)
- **Médias** : Médias (`/medias/`)

### Stock

- **Stock** : Stock (`/stock/`)
- **Inventaire et réappro** : Inventaire physique (`/inventaire/`) · Réapprovisionnement (`/reapprovisionnement/`)

### Marketing

- **Promotions** : Automatiques (`/promotions/`) · Codes (`/promotions/codes/`) · Ventes flash (`/promotions/flash/`) · Offres VIP (`/fidelite/offres-vip/`) · Performance (`/analytics/campagnes/`)
- **Mise en avant** : Campagnes d’accueil (`/campagnes/`) · Bannières (`/promotions/bannieres/`)
- **Contenus** : Articles et tutoriels (`/contenus/`) · Vidéos (`/contenus/videos/`) · FAQ (`/faq-interne/`) · Planifiés (`/contenus/planification/`) · Publiés (`/contenus/publies/`) · Statistiques (`/contenus/statistiques/`)
- **Notifications clients** : Notifications (`/notifications/marketing/`)

### Fidélité

- **PRIVILÈGE** : Tableau (`/fidelite/`) · Membres et points (`/fidelite/points/`) · Mouvements (`/fidelite/historique/`) · Niveaux (`/fidelite/niveaux/`) · Récompenses (`/fidelite/recompenses/`) · Parrainage (`/fidelite/parrainage/`) · À examiner (`/fidelite/parrainage/conversions/`) · Règles (`/fidelite/regles/`)
- **Cartes cadeaux** : Cartes (`/cartes-cadeaux/`) · Utilisations (`/cartes-cadeaux/utilisations/`) · Offrir une carte (`/cartes-cadeaux/nouvelle/`)

### Pilotage

- **Analytics** : Synthèse (`/analytics/`) · Ventes (`/analytics/ventes/`) · Commandes (`/analytics/commandes/`) · Produits (`/analytics/produits/`) · Clients (`/analytics/clients/`) · Géographie (`/analytics/geographie/`) · Stocks (`/analytics/stocks/`) · Paiements (`/analytics/paiements/`) · Fidélité (`/analytics/fidelite/`) · Conversions (`/analytics/conversions/`)
- **Finance** : Tableau (`/finance/`) · Transactions (`/finance/transactions/`) · Remboursements (`/finance/remboursements/`) · Versements (`/finance/versements/`) · Rapprochement (`/rapprochement/`) · Historique (`/finance/historique/`)
- **Rapports** : Centre (`/rapports/`) · Générer (`/rapports/generer/`) · Planifiés (`/rapports/planifies/`) · Historique (`/rapports/historique/`)

### Administration

- **Équipe et sécurité** : Équipe et sécurité (`/securite/`)
- **Réglages** : Général (`/reglages/`) · Logistique (`/logistique/parametres/`) · Notifications (`/notifications/parametres/`)
- **Supervision** : État des services (`/supervision/`) · Tâches (`/supervision/taches/`) · Messages sortants (`/supervision/messages/`) · Sauvegardes (`/supervision/sauvegardes/`) · Incidents (`/supervision/incidents/`)

## En attente de votre accord explicite (non fait)

- Retirer le **registre manuel des incidents** (supervision).
- Retirer ou garder l'**analyse des conversions** après vérification de la donnée panier.
- Masquer les **rapports planifiés** tant que l'envoi d'e-mails n'est pas activé.
- Transformer « Planifiés / Publiés / Statistiques » des contenus en **filtres et colonne** (aujourd'hui : onglets).

## Étape 3 (compléments, à planifier)

Livraisons (affectation du livreur, regroupement par quartier, preuve de remise, échec et nouvelle tentative — sans
paiement à la livraison), fiche client 360, assignation et modèles de réponse, calendrier commercial unique,
fournisseurs. Commande assistée WhatsApp : reportée.
