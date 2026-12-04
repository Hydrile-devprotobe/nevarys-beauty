# LOT 02 — Phase A : inventaire des chemins de verrouillage historiques (R-34)

Méthode : relevé exhaustif de `select_for_update`, `pg_advisory_*` et des `UPDATE … F()` sur le stock
(`grep` sur tout le dépôt hors migrations et tests, 2026-12-04), puis lecture de chaque chemin.
Vérifié par lecture du code ; les preuves d'exécution sont les tests de concurrence de la phase C.

## Graphe réel (paires de ressources verrouillées dans une même transaction)

| Chemin (fichier:ligne) | Ordre d'acquisition observé |
|---|---|
| `payments.services._marquer_a_verifier` (127-128) | TentativePaiement → Commande |
| `payments.services.appliquer` (139-140) → `consommer_reservations` / `liberer_reservations` | TentativePaiement → Commande → orders.Reservation → Variante → (carte : MouvementCarte → CarteCadeau) |
| `payments.services._clore_impaye` (224-225) | TentativePaiement → Commande → Reservation → Variante |
| `payments.services.cloturer_non_paye` (353-354) | TentativePaiement → Commande → Reservation → Variante |
| **`payments.services.annuler_impaye` (333-334)** | **Commande → TentativePaiement** → Reservation → Variante — **INVERSION** |
| `payments.services` relance (381) | Commande → insertion TentativePaiement |
| `orders.services.creer_commande` (321) | Variante (pk croissant, lignes + composants) → Promotion → CarteCadeau ; insertions Commande/Reservation/Tentative (lignes neuves, aucune attente possible) |
| `orders.services.reaffecter_stock` (523-529) | Commande → Reservation → Variante (pk) |
| `orders.apres_vente` (81-89) | Commande → Reservation → Variante |
| `inventory.services` (29, 54) | Variante seule |
| `logistics.services` inventaire (108-111) | Inventaire → lignes → Variante |
| `giftcards.services` (190-199, 306, 322) | Commande → MouvementCarte → CarteCadeau |
| `loyalty.*`, `workshop.commandes` (132) | Commande seule (puis objets fidélité) |
| `customers.services.compter` (66) | LimiteClient seule |
| `operations.outbox.traiter_file` | OutboxMessage (SKIP LOCKED) seule |

Conclusion : une seule inversion réelle, entre `annuler_impaye` (Commande puis Tentative) et les quatre
chemins de paiement (Tentative puis Commande). Interblocage possible si une annulation client et une
confirmation de paiement visent la même commande au même instant. La spec 02 §4 (Variante d'abord) et
le plan E (Demande/Commande/Tentative d'abord) se contredisent ; aucun des deux ne décrit le code réel.

## Ordre global retenu (démontré, appliqué en phase C)

1. `LimiteAbus` (ligne de verrou par numéro, clé HMAC)
2. `DemandeReservation`
3. `TentativePaiement` (pk croissant)
4. `Commande`
5. `orders.Reservation` (variante_id croissant)
6. `DetentionDemande` (variante_id croissant)
7. `Variante` (pk croissant, articles et composants)
8. `Promotion` (pk croissant), puis `MouvementCarte` → `CarteCadeau`
9. écritures de livre (LOT 05)

Justification : Tentative avant Commande est l'ordre de 4 chemins sur 5 et le point d'entrée naturel des
notifications prestataire ; la seule correction nécessaire est `annuler_impaye`. Variante après les objets
de commande respecte tous les chemins historiques (`creer_commande` verrouille les variantes avant
d'insérer une commande neuve : une insertion ne peut pas attendre une autre transaction sur cette ligne).
Les détentions de demande ne coexistent jamais avec TentativePaiement dans une même transaction au LOT 02
(aucun paiement créé à la réservation).

> Mise à jour phase C (2026-12-04) : `annuler_impaye` corrigé (TentativePaiement pk croissant puis Commande,
> revérification de l'état sous verrou). Preuves : docs/lot02/C_SERVICES_CONCURRENCE.md.
