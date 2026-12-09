# LOT 05 — Phase C : sous-ledger de commissions (SIMULATION)

Application `commissions/`. Sous-ledger **opérationnel**, distinct de la comptabilité statutaire SYSCOHADA : il ne
produit ni pièce comptable, ni écriture du grand livre, ni déclaration fiscale (limite documentée ; aucune source
OHADA/SYSCOHADA n'a pu être lue en entier — R5).

## 1. Modèle

| Élément | Rôle | Protections |
|---|---|---|
| `Compte` | charge (unique), et par affilié : en attente, disponible, créance | nature ↔ affilié contraint ; un compte par nature et affilié |
| `Ecriture` | événement : type, clé d'événement **unique**, commission, commande, attribution, règle, écriture compensée, auteur, motif, empreinte du contenu | **append-only** (triggers UPDATE/DELETE/TRUNCATE) ; `simulation = vrai` (contrainte) ; identifiant de transaction posé par trigger |
| `LigneEcriture` | sens, montant > 0, devise XAF | append-only ; montant > 0 ; devise XAF ; **ajoutée seulement dans la transaction de son écriture** (trigger) ; **équilibre débit = crédit par devise et au moins deux lignes** (contrainte différée `commissions_equilibre`, forcée en fin d'écriture) |
| `Commission` | projection (statut, net) | une seule commission active par vente ; net ≤ initial ; annulée ⇒ net 0 ; net contrôlé contre le ledger |
| `HistoriqueCommission` | changements d'état | append-only |
| `RegleCommission` | versions | quatre yeux (contrainte), immuable après approbation et non supprimable (trigger) |
| `CorrectionAttribution` | R-55 | quatre yeux (contrainte), une demande en attente par attribution |
| `ControleRapprochement` | trace d'un rapprochement consigné | — |

Soldes : **toujours dérivés** des lignes (`solde_compte`, `parts_commission`), jamais stockés ni modifiables.

## 2. Transitions (toutes idempotentes, clés d'événement déterministes)

| Événement | Écriture | Clé |
|---|---|---|
| Vente devenue éligible (programme actif, règle en vigueur) | CALCUL : D Charge / C En attente | `calcul:<commande>:<affilié>:<génération>` |
| Délai écoulé, toujours éligible, affilié actif, pas d'arrêt sûr | VALIDATION : D En attente / C Disponible | `validation:<…>` |
| Remboursement partiel / retour | RÉDUCTION : D En attente puis D Disponible (puis D Créance) / C Charge | `reduction:<…>:<net>-><cible>` |
| Remboursement devenu échoué | REPRISE : D Charge / C En attente (ou Disponible) | `reprise:<…>:<net>-><cible>` |
| Annulation, inéligibilité, correction d'attribution | ANNULATION (référence l'écriture de calcul) | `annulation:<…>` |

Même clé et même contenu : rien n'est écrit. Même clé et contenu différent : `IncoherenceEvenement`, rien n'est
écrasé (arrêt sûr de la vente concernée, signalé par le traitement par lot).

## 3. Concurrence et reprise

- Ordre de verrouillage : **Commande → Commission(s) de la commande → Comptes de l'affilié (identifiants croissants)** ;
  décision de correction : Commande → Correction (puis traitement dans la même transaction).
- READ COMMITTED + verrous explicites + contrainte unique + contrainte différée (R9). Tests à fils réels : 6 traitements
  simultanés (une commission, une écriture), validation et remboursement simultanés, correction et traitement
  simultanés (un seul bénéficiaire net), panne simulée au milieu d'une écriture puis rejeu (aucune trace partielle).
- Traitement **par vente**, une transaction par vente ; une erreur isolée n'arrête pas le lot ; rejouable sans effet
  (`manage.py commissions_traiter`). Les événements peuvent arriver dans le désordre : l'état attendu est recalculé.

## 4. Limites (administrateur de base de données)

Le propriétaire des tables ou un superutilisateur PostgreSQL peut désactiver un trigger, se réattribuer des droits ou
modifier les données (R9, documentation PostgreSQL). Les protections empêchent les erreurs et les écritures
applicatives, pas un administrateur. Recommandation LOT 06/08 : rôle applicatif non propriétaire avec `REVOKE UPDATE,
DELETE, TRUNCATE`, journal externe ou chaîne d'empreintes ancrée hors hôte (inférence R9, non mise en œuvre).
En session de test seulement (`NEVARYS_ENV=test`), le vidage des tables entre deux tests est autorisé par un réglage de
session (`nevarys.vidage_test_autorise`) ; aucun autre environnement ne le pose.

## 5. Ce qui n'existe pas (volontairement)

Aucun retrait, aucun fournisseur Mobile Money, aucune API de paiement, aucune récupération de créance, aucun crédit
présenté comme de l'argent réel, aucune écriture du grand livre statutaire.
