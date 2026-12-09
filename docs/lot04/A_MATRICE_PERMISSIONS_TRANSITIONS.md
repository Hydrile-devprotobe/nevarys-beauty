# LOT 04 — Phase A : matrice des permissions et des transitions

Document interne, état du code au LOT 04. Aucune conformité légale ou de sécurité n'est revendiquée.

## 1. Rôles et permissions nouvelles (additives)

| Permission | Direction | Administration | Ventes et centre d'appels | Finance | Logistique | Lecture seule |
|---|---|---|---|---|---|---|
| `affiliation.voir_affiliation` (liste, liens, attributions, anomalies, journal, **sans coordonnées**) | oui | non | oui | non | non | non |
| `affiliation.gerer_affiliation` (valider, refuser, suspendre, réactiver, révoquer, réglages, coordonnées) | oui | non | **non** | non | non | non |
| `affiliation.attribuer_affiliation` (attribution manuelle avant conversion, motif obligatoire) | oui | non | oui | non | non | non |

L'identité d'affilié n'est **pas** un rôle : c'est le modèle `affiliation.Affilie`, sans lien avec `accounts.User` ni
`customers.Client`, sans permission, avec ses propres clés de session. Le groupe historique « Affilié » (LOT 03) reste
sans permission et sans usage.

## 2. Transitions du cycle de vie d'un affilié

| Action | États de départ | État d'arrivée | Motif | Effets |
|---|---|---|---|---|
| soumettre (par l'affilié) | candidature | en attente | non | horodatage ; aucun compte WORKSHOP créé |
| valider | en attente | actif | non | historique + audit ; refusé si l'acteur est l'affilié lui-même (conflit d'intérêts) |
| refuser | candidature, en attente | refusé | ≥ 10 car. | historique + audit |
| suspendre | actif | suspendu | ≥ 10 car. | version de session incrémentée (sessions révoquées) ; **nouvelles** attributions bloquées |
| réactiver | suspendu | actif | ≥ 10 car. | refusé si l'acteur est l'affilié |
| révoquer | actif, suspendu | révoqué | ≥ 10 car. | sessions révoquées, tous les liens révoqués (jamais supprimés) |

Toute autre transition est refusée (`DecisionRefusee("etat")`). Les décisions sont sérialisées par `select_for_update`
sur la ligne de l'affilié ; chaque décision écrit `HistoriqueAffilie` et un évènement d'audit sans donnée personnelle.

## 3. Attribution : qui peut quoi

| Acte | Acteur | Contrainte |
|---|---|---|
| capter un lien (session) | visiteur | seulement si `capture_publique` (faux par défaut) ; lien valide, affilié actif |
| attribuer automatiquement | système, à la création de la demande ou de la commande directe | verrou Demande puis Affilié ; ré-contrôle « actif » ; une attribution maximum par vente ; jamais écrasée |
| attribuer manuellement | `attribuer_affiliation` | avant conversion, justification ≥ 10 car., audit ; refusée si une attribution existe ou si la commande est déjà figée |
| figer | système, à la conversion | `fige_le` ; plus aucune modification |
| révoquer un lien | l'affilié (le sien, 404 sinon) ou `gerer_affiliation` | idempotent |

## 4. R-48 — résolution motivée d'un écart d'encaissement simulé

États : `ecart` → (demande de résolution) → décision → `ecart_clos` (l'écart et l'historique restent visibles).

| Étape | Permission | Séparation |
|---|---|---|
| demander la résolution (nature : manquant accepté, à recouvrer hors plateforme, excédent à restituer) | `accounts.gerer_encaissements` | ≠ déclarant |
| décider (approuver/refuser) | `accounts.gerer_encaissements` | ≠ demandeur, ≠ déclarant, ≠ vérificateur |

Garde-fous : motif ≥ 20 car. ; une seule résolution en attente par encaissement (contrainte) ; refus si une correction
est en attente ; contrôle de concurrence (l'écart a changé → refaire la demande) ; verrou Commande → Livraison →
Encaissement. **Aucune** nature ne marque la commande payée, ne crée de dette ni de remboursement automatiques.

## 5. R-49 — état logistique après retour

`recevoir_retour` : commande `expédiée` → `retournée` (logistique) ; la commande n'est pas « payée », n'est pas
remboursée et ne peut pas être ré-expédiée (une nouvelle commande est nécessaire). Suivi client : « Retournée au dépôt »
(web et mobile). Retour, remboursement et paiement restent trois notions distinctes.

## 6. R-50 — séparation des tâches impossible

`diagnostic_separation` indique, pour un encaissement, si la vérification ou le rapprochement est **suspendu faute de
personnes distinctes**. Aucun contrôle compensatoire n'est codé : l'action reste suspendue et visible dans l'écran
Finance.
