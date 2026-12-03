# LOT 01 — Phase E — Architecture cible et migration progressive

Statut : SPÉCIFICATION. Aucun code applicatif, aucune migration exécutée. Base : inspection du dépôt au commit fefef03 (Django 5.2.19 installé, PostgreSQL 17 en CI). Les 131+19+16+32 assertions du prototype JS ne prouvent ni la sécurité ni la performance de Django.

## 1. Existant inspecté (à conserver, adapter, créer)
| Domaine | Fichiers et symboles réels | Décision |
|---|---|---|
| Commande | `orders/models.py` : `Commande` (statut_paiement `StatutPaiement`, statut_logistique `StatutLogistique`, `reference`, `jeton_sel`, `jeton_empreinte`, `cle_idempotence`, `reservation_expire_le`, `annulee_le`), `LigneCommande`, `EvenementCommande`, `DemandeSAV`, `Politique` | CONSERVER. La vente confirmée par le centre d'appels devient une `Commande` (aucune seconde table de ventes). |
| Réservation de stock | `orders/models.py::Reservation` (liée à `Commande`, `StatutReservation`), `orders/services.py::consommer_reservations`, `liberer_reservations`, `reaffecter_stock`, `catalog.Variante.stock_physique/stock_reserve` avec contraintes `stock_reserve_inferieur_au_physique` | COLLISION DE NOM : `orders.Reservation` désigne déjà la détention de stock d'une commande. Le nouveau concept (demande de réservation client sans paiement) ne doit PAS reprendre ce nom. |
| Paiement | `payments/models.py` : `TentativePaiement`, `EvenementPaiement` (`cle_dedup` unique), `Versement`, `LigneVersement`, `Remboursement` ; `payments/services.py` : `initier`, `verifier`, `appliquer`, `traiter_notification`, `reconcilier`, `rembourser`, `importer_versement` ; `payments/fournisseurs/{base,notchpay,simule}.py` | CONSERVER : encaissements clients. Les retraits d'affiliés (sorties d'argent) sont un domaine distinct : ne pas réutiliser `Versement` (c'est un relevé d'encaissement prestataire). |
| Stock | `inventory/models.py` : `LotFournisseur`, `MouvementStock` ; `inventory/services.py::ajuster`, `recevoir_lot`, `coherent` | CONSERVER ; toute détention passe par les mêmes verrous que `orders.services`. |
| Audit, outbox | `operations/models.py::AuditEvent`, `OutboxMessage` (e-mail seulement) ; `operations/outbox.py` | CONSERVER ; AuditEvent sert de journal de sécurité. L'outbox est e-mail : aucun canal SMS/WhatsApp automatique. |
| Tâches | `payments/management/commands/nevarys_taches.py` (boucle `reconcilier`, `expirer_points`, `expirer_cartes`, `cycle_rapports`, `boxes_cycle`, `traiter_file`) | ADAPTER : ajouter les passages « expiration des réservations » et « rapprochement des retraits », idempotents, sous verrous `FOR UPDATE SKIP LOCKED`. |
| Identité interne | `accounts/roles.py` (`DIRECTION`, `CATALOGUE`, `LOGISTIQUE`, `PERMISSIONS` portées par `Habilitation`), `accounts/mfa.py`, `accounts/middleware.py`, Axes (`AXES_*`) | ADAPTER : ajouter des permissions et des rôles (agent centre d'appels, finance, rapprochement) ; rôles actuels conservés. |
| Clients, limites | `customers/models.py::Client`, `LimiteClient` (clé + compteur + fenêtre), `customers/services.py::limite_atteinte/compter` ; `core/reseau.py::ip_client` | ADAPTER : limiteur persistant réutilisable, portées partagées (voir 03). |
| Parrainage historique | `loyalty/parrainage.py` (`code_de`, `rattacher`, `convertir`, `annuler_si_rembourse`), modèles `CodeParrainage`, `Parrainage` | CONSERVER sans suppression ; règle de non-cumul avec l'affiliation (DEC-233). |
| Sécurité HTTP | `core/middleware.py::SecurityHeadersMiddleware`, `POLITIQUE_CONTENU` (CSP stricte, sans inline), cookies `__Host-nevarys-session/-csrf`, `SESSION_COOKIE_HTTPONLY`, `SameSite=Lax`, `NEVARYS_MFA_OBLIGATOIRE` ; test de garde `core/tests/test_csp_gabarits.py` | CONSERVER. |
| Suivi de commande existant | `nevarys/urls_beauty.py` : `suivi/`, `suivi/<jeton>/` ; `orders/services.py::jeton_de`, `empreinte_jeton`, `commande_par_jeton` (jeton haché) | MODÈLE à réutiliser pour les jetons de réservation. |
| WORKSHOP | `workshop/menu.py` (`MENU`, `Groupe`, `Entree`), `workshop/sections.py`, `workshop/commandes.py`, `finance.py`, `equipe.py`, `stock.py`, `catalogue.py`, `reglages.py` | ADAPTER : sept rubriques = vues regroupées sur l'existant (voir §5). |
| Mobile | `mobile/` (React Native) et `core/api_*.py` | Hors périmètre ; aucune rupture d'API. |

## 2. Application additive proposée
Nom proposé : **`reservations`** (package), `label = "demandes_resa"` pour éviter tout conflit avec `orders.Reservation` ; modèles préfixés `Demande…`. À valider LOT 02 (nom définitif = décision propriétaire).
Modèles (tous nouveaux ; aucune modification de table existante hors permissions) :
- `DemandeReservation` : produit/variante (FK `catalog.Variante`, PROTECT), quantité (1..N configurable), prénom, nom, téléphone E.164 (`orders.services.telephone_e164`), ville/zone (FK `catalog.ZoneLivraison` ou texte validé), quartier, e-mail facultatif, `canal_entree` (direct, whatsapp, telephone), `attribution_affilie` (FK `AffilieProfil` nullable, jamais perdue), `mode_saisie` (client, assistee), `agent` (FK utilisateur nullable), `etat` (axe « réservation »), `detention_jusqu_a`, `plafond_absolu_a`, `tentatives_rappel`, `hors_horaires`, `cle_idempotence` (unique), `commande` (OneToOne nullable vers `orders.Commande`), `cree_le`, `maj_le`.
- `JetonSuivi` : `demande` FK, `empreinte` (SHA-256 du jeton, unique), `sel`, `expire_le`, `revoque_le`, `portee` (lecture seule), `dernier_usage` ; le jeton clair n'est jamais stocké.
- `JetonAction` / `DefiVerification` : défi d'autorisation pour actions sensibles (voir 03).
- `LimiteAbus` : réutilise `customers.LimiteClient` OU table dédiée `ResaLimite` (clé hachée, fenêtre, compteur) ; décision LOT 02.
- `ParametresReservation` (singleton) : détention, plafond absolu, tentatives, plafonds anti-abus, objectif de rappel, quantité maximale, horaires structurés (`PlageHoraire` : jour, ouverture, fermeture, fuseau `Africa/Douala`), jours fermés (`JourFerme`). Toutes valeurs = HYPOTHÈSES CONFIGURABLES, aucune valeur par défaut présentée comme règle.
- `AffilieProfil`, `LienAffilie`, `AttributionVente`, `Commission`, `EcritureLivre`, `DemandeRetrait`, `EvenementPrestataire`, `TentativeRetrait` : voir 04.
Contraintes et index : voir 02 §5 et 04 §3.

## 3. Cartographie des parcours (moteur commun)
| Parcours | Composants existants | Composants à créer |
|---|---|---|
| PP1 réserver | `catalog.Variante`, `orders.services.telephone_e164`, `valider_coordonnees` | service `reservations.services.reserver`, vue + gabarit BEAUTY, formulaire |
| PP2 suivre/annuler | `orders.services.empreinte_jeton` (modèle) | `JetonSuivi`, vues lecture/annulation, défi de vérification |
| PP3 centre d'appels | `workshop/commandes.py`, `accounts/roles.py` | file de rappel, verrou d'édition, actions rappeler/confirmer |
| PP4 commande assistée | `orders.services.creer_commande` (réutilisé) | adaptateur `confirmer → Commande`, saisie assistée |
| PP5 affilié | `loyalty/parrainage.py` (non cumul) | `AffilieProfil`, `LienAffilie`, attribution |
| PP6 retrait | `payments/*` (idempotence, webhooks, rapprochement : patrons) | `DemandeRetrait`, grand livre, exécution prestataire |
| PP7 produit/stock/prix | `workshop/catalogue.py`, `stock.py`, `inventory.services.ajuster` | aucun nouveau modèle ; écrans regroupés |
| PP8 expiration/hors horaires | `nevarys_taches.py` | passage `expirer_reservations`, calendrier |
| PP9 récupération | `customers.services.limite_atteinte` | `RecuperationDemande`, réponse neutre |
Expériences : BEAUTY (storefront), WORKSHOP/ÉQUIPE (même site workshop, rôles distincts, rubriques filtrées par permission), AFFILIÉS (portail à compte restreint séparé, sans accès aux données clients).

## 4. Les 65 écrans de conception ≠ 65 routes
Regroupement : environ 18 routes BEAUTY (accueil, produit, réservation [formulaire A intégré / B feuille / C écran, même vue et même formulaire], confirmation, suivi, vérification, récupération, aide, contact, mentions), 7 rubriques WORKSHOP (listes + panneaux/dialogues, états en composants), 4 écrans AFFILIÉS. États vides, erreurs et conflits = composants mutualisés (`includes/`). Les tableaux de la conception (états, erreurs) deviennent des tests, pas des routes.

## 5. Sept rubriques WORKSHOP
Accueil → `workshop/menu.py` entrée « tableau » enrichie d'un compteur « À rappeler » ; Produits et stocks → `catalogue`, `stock` ; Commandes et clients → `commandes`, `clients`, file des réservations ; Finance → `finance` + commissions + retraits ; Affiliés → nouveau groupe ; Équipe → `equipe`, journal de sécurité (`AuditEvent`) ; Paramètres → `reglages` + `ParametresReservation`. Les 61 fonctions avancées restent accessibles sous « Fonctions avancées » selon permissions (aucune suppression).

## 6. Migrations additives (non exécutées)
Ordre : 1) `reservations.0001` tables Demande/Jeton/Parametres/Limite ; 2) `accounts` permissions (migration de données idempotente via `nevarys_synchroniser_roles`) ; 3) `reservations.0002` affiliation ; 4) `0003` grand livre et retraits. Toutes additives (CreateModel, AddIndex, AddConstraint), sans AlterField sur tables existantes, sans suppression ; rollback : migration inverse = DeleteModel des tables vides (les données de production, si elles existent, sont conservées par désactivation de fonctionnalité, jamais par suppression). Reprise de données : aucune donnée historique à reprendre (nouveau concept) ; les commandes et parrainages existants restent inchangés. Compatibilité ascendante : fonction désactivée par `ParametresReservation.actif=False`. Stratégie de test : `makemigrations --check`, application sur copie PostgreSQL, rollback testé, rejeu idempotent, comparaison de schéma.
