# LOT 02 — Phase C : services transactionnels, ordre global des verrous, concurrence

Date : 2026-12-04. Tests exécutés sur PostgreSQL 17 réel (`TransactionTestCase`, une connexion par fil,
départ synchronisé par `threading.Barrier`). Aucun SQLite, aucun verrou simulé.

## Ordre global des verrous (R-34)

`LimiteAbus` → `DemandeReservation` → `TentativePaiement` (pk croissant) → `Commande` →
`orders.Reservation` (variante_id croissant) → `DetentionDemande` (variante_id croissant) →
`Variante` (pk croissant) → `Promotion` → `CarteCadeau`.

Correction appliquée aux chemins historiques : `payments.services.annuler_impaye` verrouillait
`Commande` puis `TentativePaiement` (seule inversion relevée en phase A). Il verrouille désormais les
tentatives (pk croissant) puis la commande ; si une tentative apparaît entre les deux verrous (relance),
la transaction est rejouée (3 essais) au lieu de verrouiller une tentative après la commande.

Défaut supplémentaire trouvé et corrigé au passage : `annuler_impaye` ne revérifiait pas l'état de
paiement sous verrou. Une confirmation arrivée entre la consultation du prestataire et le verrou était
écrasée (commande payée marquée « expirée »). Désormais : refus explicite si l'état n'est plus
« en attente ». Le test de course libre reproduit ce défaut sur l'ancien code
(`'expire' != A_VERIFIER`).

Défaut corrigé dans le code neuf : `confirmer` et `noter_rappel` levaient leur refus « expirée » à
l'intérieur de la transaction qui venait d'expirer la demande : le refus annulait l'expiration et
le message « stock libéré » était faux. L'expiration est désormais validée avant le refus
(test de régression `test_confirmation_d_une_demande_echue_libere_vraiment_le_stock`).

## Preuves de concurrence (reservations/tests/test_concurrence.py)

| Scénario | Résultat attendu et vérifié |
|---|---|
| 6 premières demandes simultanées du même numéro (aucune ligne préalable), plafond 3, ×3 numéros | exactement 3 acceptées, 3 refus « plafond » par numéro ; INSERT … ON CONFLICT DO NOTHING puis FOR UPDATE |
| Dernière unité, 5 numéros | 1 acceptée, 4 refus « stock » ; stock_reserve = 1 |
| Double soumission, même clé, 4 fils | 1 demande, 3 rejeux, stock retenu une fois |
| Limiteur réseau partagé (2/h), 5 fils | 2 acceptées, 3 refus « limite » (compteur persistant en base) |
| Expiration contre annulation client, ×5 | un seul passage à l'état terminal, chaque unité rendue une fois |
| Expiration contre confirmation, ×5 | demande échue jamais confirmée, stock rendu |
| Commande contre demande sur la dernière unité | une seule réussit, invariant respecté |
| Coffret (2 B) contre composant B seul (demande) contre commande de B, stock B = 2, ×4 | jamais de survente, invariant respecté, tout rendu exactement une fois (R-43) |
| Témoin : ancien ordre Commande → Tentative contre Tentative → Commande | interblocage détecté par PostgreSQL (le risque est réel) |
| Déterministe : paiement tenant la tentative, annulation en attente | l'annulation attend sans tenir la commande (NOWAIT réussit), puis refuse : paiement conservé |
| Course libre annulation contre confirmation, ×8 | aucun interblocage ; payée → annulation refusée ; annulée d'abord → succès tardif signalé (A_VERIFIER + anomalie) |

Contre-épreuve : avec `payments/services.py` de HEAD (avant correction), les deux tests
`OrdreDesVerrousPaiement` correspondants échouent (1 erreur NOWAIT, 1 échec d'état). Avec la
correction : 3 répétitions consécutives des 11 tests de concurrence, toutes vertes.

## Expiration (R-37, R-44)

- `reservations.services.cycle()` appelé en PREMIER par `nevarys_taches`, dans son propre bloc :
  une panne du prestataire de paiement ne retarde plus la restitution du stock (testé).
- Passe par lots, une transaction par demande, SKIP LOCKED, idempotente, reprise depuis l'état en base
  (testé : arriéré traité en deux lots après « arrêt », un dimanche — l'échéance est une durée,
  sans calendrier d'ouverture).
- Expiration paresseuse en filet à la lecture du suivi (testé).
- Métrique : âge de la plus ancienne demande active échue (`retard_expiration`), journal ERROR au-delà
  de `NEVARYS_RESA_ALERTE_RETARD_SECONDES` (600 s par défaut, hypothèse configurable), et contrôle
  « Expiration des réservations » dans la supervision WORKSHOP (alerte si retard ou clé HMAC absente).
- L'alerte n'est pas reliée à un canal externe (aucun SMS/e-mail réel dans ce mandat) : elle est visible
  dans la supervision et les journaux.

## Ce qui reste bloqué

- `convertir_en_commande` lève `ConversionNonAutorisee("dec274")` : AlterField `orders.Commande` et
  règle de stock après conversion non approuvés (docs/lot02/A_DOSSIER_ALTERFIELD_DEC274.md).
- `coffrets_reservables` reste à False par défaut : la preuve technique existe (tests ci-dessus) mais
  l'activation est une décision d'exploitation.
