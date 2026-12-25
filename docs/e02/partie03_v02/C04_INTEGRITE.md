# C04 — Intégrité financière et API

Simulateur seulement (D2) : aucun prestataire réel, aucun paiement réel, aucun PIN ni CVV. Taux, base, plafonds et
délais inchangés. R-153 (comportement d'un prestataire réel) reste non vérifié.

## Corrigé
| Sujet | Avant | Après | Preuve |
|---|---|---|---|
| R-150 / F3 : `GET /api/subscriptions` | requêtes et verrous proportionnels au nombre d'abonnements | 3 requêtes, écriture seulement si un paiement a changé un état | `test_p03v2_liste_api.py`, `test_e02_k_requetes.py` |
| Contrôle des invariants (défaut découvert en C04, présent depuis E02-L) | toute commande réglée entièrement par carte cadeau signalée « payée sans vérification » | acceptée seulement si le débit de carte égale le montant réglé | `test_e02_l_invariants.py` (2 cas) |
| D1 : plafond de commandes impayées | inactif partout | 3 en recette (`initialiser-recette.sh`), 0 par défaut | `test_commandes_impayees.py` (seuil et concurrence) |

## Mesure de R-150 (même conteneur, PostgreSQL 17 local, 20 lectures, données fictives)
| Abonnements | Requêtes avant → après | Médiane avant → après | Pic mémoire Python avant → après |
|---|---|---|---|
| 0 | 2 → 2 | 3,9 → 3,6 ms | 53 → 55 Kio |
| 1 | 11 → 3 | 12,7 → 5,7 ms | 70 → 64 Kio |
| 10 | 92 → 3 | 74,6 → 7,5 ms | 205 → 150 Kio |
| 100 | 902 → 3 | 758,3 → 24,9 ms | 1 503 → 1 283 Kio |

Contrat : sortie identique à l'ancienne sur quatre états (en attente, actif, suspendu, résilié), mêmes champs, même
ordre, sans pagination imposée. Reproduction : `scripts/e02/mesure_abonnements.py`.

## Vérifié sans changement
Notifications signées simulées (rejeu, désordre, montant, devise et référence discordants, succès tardif, timeout),
idempotence, concurrence, remboursement unique, ledger et compensation : couverts par les suites existantes, rejouées
dans la recette finale (C09). R-148 : contrat sans `Idempotency-Key` conservé.
