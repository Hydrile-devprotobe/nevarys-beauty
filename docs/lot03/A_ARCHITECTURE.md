# LOT 03 — Phase A : cartographie, habilitations, transitions, verrous, état de référence

Rédigé le 2026-12-04. Statuts : VÉRIFIÉ (exécuté ou lu dans le code), HYPOTHÈSE, NON TESTÉ, NON FAIT.

## 1. État de référence avant modification (VÉRIFIÉ)

- Commit de départ : `eb9c9ec` (fin du LOT 02), branche `claude/nevarys-cameroun-b2c-fnskkl`.
- Suite complète rejouée sur une copie de travail propre (`git worktree`) à `eb9c9ec` : **1 172 tests, OK**
  (PostgreSQL 17 local, exécution série). Une première exécution dans l'arbre de travail avait été contaminée par
  des migrations ajoutées pendant le passage (52 erreurs de vidage de tables) ; elle n'est pas retenue.
- `ruff check`, `ruff format --check` et `makemigrations --check` : propres à `eb9c9ec`.
- Dernière CI verte connue avant le lot : exécution 47292588823.

## 2. Cartographie (VÉRIFIÉ, lecture du code)

| Domaine | Code | Rôle dans le LOT 03 |
|---|---|---|
| Comptes et équipe | `accounts/roles.py`, `accounts/equipe.py`, `accounts/models.py` (Invitation), `workshop/equipe.py` | rôles, invitations, suspension, révocation, MFA |
| Centre d'appels | `reservations/centre_appels.py`, `workshop/centre_appels.py`, modèle `AppelDemande` | file, prise exclusive, tentatives, horaires, fiche |
| Alertes équipe (B-15) | `reservations/canal_alertes.py` + outbox | e-mail professionnel configurable, dédupliqué, sans PII |
| Livraison et encaissement simulé (B-16) | application `livraisons/` (modèles, services), `workshop/livraisons.py` | préparation → remise / échec → retour ; COD simulé |
| WORKSHOP | `workshop/menu.py`, `workshop/sections.py`, `workshop/views.py`, `tableau.html` | 7 rubriques, accueil opérationnel |
| Historique conservé | `orders`, `payments`, `inventory`, `loyalty`, `reservations/services.py` | inchangés sauf points d'accroche documentés |

Séparation finance / logistique : la livraison (`Livraison`, `TentativeLivraison`) et l'argent (`Encaissement`,
`CorrectionEncaissement`) sont deux modèles distincts ; aucun service de livraison ne modifie
`Commande.statut_paiement` ; la Finance ne modifie pas l'état logistique. Les six axes de suivi historiques et
l'origine immuable de la commande (`canal`) ne sont pas modifiés. Aucune commission n'est calculée.

Points d'accroche dans le code historique (ajouts, aucune suppression) :
- `workshop/commandes._etape` : contrôle d'expédition (encaissement simulé) et de livraison historique, création du
  suivi de livraison à l'expédition, clôture du suivi quand « Marquer livrée » est utilisé ;
- `workshop/commandes.resa_expediable` : accepte aussi le drapeau de simulation ;
- `reservations.services.cycle` : signalement des alertes au canal e-mail (B-15) ;
- `core/journal_gunicorn.MOTIFS` : masquage du jeton d'invitation.

## 3. Ordre global des verrous (VÉRIFIÉ, tests de concurrence)

LimiteAbus → DemandeReservation → TentativePaiement → Commande → orders.Reservation → DetentionDemande → Variante
→ Promotion → CarteCadeau (LOT 02), complété au LOT 03 par :
**Commande → Livraison → Encaissement → CorrectionEncaissement** (→ Variante via `inventory.ajuster` au retour).

- Centre d'appels : ne verrouille que `DemandeReservation` ; l'expiration d'une demande échue est déléguée à
  `reservations.services.noter_rappel` dans sa propre transaction (correction de revue I-5).
- Équipe : verrou consultatif PostgreSQL `pg_advisory_xact_lock` puis ligne du compte visé (aucune table commerce).
- Réserve connue (revue M-5, HYPOTHÈSE sans interblocage observé) : à l'expédition historique d'une commande
  « resa », `consommer_reservations` verrouille Variante avant la création du suivi de livraison.

## 4. Matrice des permissions par rôle (VÉRIFIÉ, générée depuis `accounts/roles.py`)

Refus par défaut : une permission absente = refus côté serveur (décorateur `permission`, services qui
revérifient). Rôle « Affilié (futur) » : hors WORKSHOP, aucune permission, refusé par le middleware.
Combinaisons refusées : Finance + Logistique, Finance + Ventes. Rôles sensibles (Direction, Administration) :
attribués et touchés par la Direction seulement.

| Permission | Direction | Catalogue et Communication | Logistique | Administration | Ventes et centre d'appels | Catalogue et stock | Finance | Lecture seule |
|---|---|---|---|---|---|---|---|---|
| acces_workshop | X | X | X | X | X | X | X | X |
| add_categorie | X |  |  |  |  |  |  |  |
| add_classefiscale | X |  |  |  |  |  |  |  |
| add_marche | X |  |  |  |  |  |  |  |
| add_politique | X |  |  |  |  |  |  |  |
| add_user | X |  |  |  |  |  |  |  |
| add_zonelivraison | X |  |  |  |  |  |  |  |
| ajuster_stock | X |  | X |  |  | X |  |  |
| approuver_corrections | X |  |  |  |  |  | X |  |
| change_categorie | X |  |  |  |  |  |  |  |
| change_classefiscale | X |  |  |  |  |  |  |  |
| change_marche | X |  |  |  |  |  |  |  |
| change_politique | X |  |  |  |  |  |  |  |
| change_user | X |  |  |  |  |  |  |  |
| change_zonelivraison | X |  |  |  |  |  |  |  |
| convertir_demandes | X |  | X |  | X |  |  |  |
| declarer_encaissements | X |  | X |  |  |  |  |  |
| gerer_abonnes | X |  |  |  |  |  |  |  |
| gerer_campagnes | X | X |  |  |  |  |  |  |
| gerer_cartes_cadeaux | X |  |  |  |  |  |  |  |
| gerer_catalogue | X | X |  |  |  | X |  |  |
| gerer_contenus | X | X |  |  |  |  |  |  |
| gerer_encaissements | X |  |  |  |  |  | X |  |
| gerer_equipe | X |  |  | X |  |  |  |  |
| gerer_faq | X | X | X |  | X |  |  |  |
| gerer_fidelite | X |  |  |  |  |  |  |  |
| gerer_inventaire | X |  | X |  |  | X |  |  |
| gerer_medias | X | X |  |  |  | X |  |  |
| gerer_messagerie | X |  | X |  | X |  |  |  |
| gerer_notifications | X |  |  |  |  |  |  |  |
| gerer_promotions | X | X |  |  |  |  |  |  |
| gerer_reglages | X |  |  | X |  |  |  |  |
| livrer_commandes | X |  | X |  |  |  |  |  |
| modifier_prix | X |  |  |  |  |  |  |  |
| publier_catalogue | X | X |  |  |  | X |  |  |
| rapprocher_paiements | X |  |  |  |  |  | X |  |
| regler_reservations | X |  |  |  |  |  |  |  |
| rembourser | X |  |  |  |  |  |  |  |
| traiter_demandes | X |  | X |  | X |  |  |  |
| traiter_expeditions | X |  | X |  |  |  |  |  |
| valider_inventaire | X |  |  |  |  |  |  |  |
| valider_promotions | X |  |  |  |  |  |  |  |
| view_auditevent | X |  |  |  |  |  |  |  |
| view_categorie | X |  |  |  |  |  |  |  |
| view_classefiscale | X |  |  |  |  |  |  |  |
| view_group | X |  |  |  |  |  |  |  |
| view_marche | X |  |  |  |  |  |  |  |
| view_politique | X |  |  |  |  |  |  |  |
| view_user | X |  |  |  |  |  |  |  |
| view_zonelivraison | X |  |  |  |  |  |  |  |
| voir_abonnes | X |  | X |  |  |  |  |  |
| voir_agregats_crm | X | X |  |  |  |  |  |  |
| voir_analytics | X |  |  |  |  |  |  |  |
| voir_commandes | X |  | X | X | X |  | X | X |
| voir_coordonnees_clients | X |  | X |  | X |  |  |  |
| voir_crm | X |  |  |  | X |  |  |  |
| voir_finance | X |  |  | X |  |  | X | X |
| voir_stock | X |  | X | X | X | X |  | X |
| voir_supervision | X |  |  | X |  |  |  |  |

## 5. Transitions (VÉRIFIÉ, tests unitaires et de concurrence)

Livraison : `preparation` → (articles vérifiés, emballé, livreur) → expédition historique → `en_cours` →
tentative `livree` (preuve minimale obligatoire) | `echec` (absent, adresse, reportée, refus ; 3 tentatives max)
→ `retour` → `retournee` (contrôle conforme : remise en stock tracée ; non conforme : aucune remise).

Encaissement simulé (drapeau `NEVARYS_COD_SIMULATION`, désactivé par défaut, refusé en production) :
`du` → `declare` (livreur, clé d'idempotence) → `verifie` | `ecart` (Finance, ≠ déclarant) → `rapproche`
(troisième personne, ≠ déclarant, ≠ vérificateur, ≠ auteurs d'une correction approuvée) ; `refuse` (refus du client,
redevient `du` si une tentative ultérieure aboutit) ; `retourne` (retour organisé). Correction : demandée
(≠ déclarant) puis approuvée ou refusée par une autre personne (≠ demandeur, ≠ déclarant, ≠ vérificateur), avant /
après conservés. Jamais `PAYE`, jamais de dette client ni de remboursement automatique, jamais d'annulation pour
seul non-paiement.

Équipe : invitation (72 h, usage unique, empreinte SHA-256) → compte actif (MFA à enrôler) ⇄ suspendu → révoqué
(inactif, rôles retirés, MFA réinitialisé, rien n'est supprimé). Toute modification ferme les sessions de la cible.

Petite équipe : si la séparation est impossible, l'opération sensible reste suspendue (refus « separation ») ;
aucun contrôle compensatoire n'est codé (il exigerait une autorisation explicite).
