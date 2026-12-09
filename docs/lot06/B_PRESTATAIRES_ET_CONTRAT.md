# LOT 06 — Phase B : prestataires, contrat d'adaptateur et compléments d'arbitrage

Date : 2026-12-09. Sources et lacunes : `docs/lot06/recherches/R11_PRESTATAIRES_PAYOUT_CAMEROUN.md` (aucune page de MTN ni
d'Orange n'a pu être lue à la source : hôtes bloqués, non contournés ; Notch Pay lu sur sa documentation officielle).
**Aucun prestataire n'est choisi, aucun appel d'API, aucune inscription, aucune clé.** Les recherches des LOTS 04-05
(fiscalité R7, pratiques d'affiliation R6 : 0 document, non comblée sauf ce qui précède) ne sont pas refaites.

## 1. Ce qui est VÉRIFIÉ, INCONNU ou sur DEVIS (résumé ; détail dans R11)

| Point | Notch Pay | MTN MoMo | Orange Money |
|---|---|---|---|
| Collecte API | VÉRIFIÉ (déjà intégrée en V7) | INCONNU (non lu) | INCONNU (non lu) |
| Décaissement vers mobile money, XAF, Cameroun | VÉRIFIÉ (`POST /transfers`, `cm.mtn`, `cm.orange`) | INCONNU | INCONNU |
| Signature des webhooks | VÉRIFIÉ : HMAC-SHA256 hexadécimal du CORPS BRUT, en-tête `X-Notch-Signature` | INCONNU | INCONNU |
| Anti-rejeu, nombre de reprises du prestataire | INCONNU (non documenté) | INCONNU | INCONNU |
| Idempotence : doublon d'une même `reference` | INCONNU (non documenté pour les transferts) | INCONNU | INCONNU |
| Interrogation du statut par référence | VÉRIFIÉ (`GET /transfers/{reference}`) | INCONNU | INCONNU |
| Remboursement | DEVIS (guide présent, absent de l'OpenAPI) | INCONNU | INCONNU |
| Frais, limites, délais de règlement | page commerciale seulement (1 % annoncé pour un transfert, plafond 500 000 XAF/jour annoncé) : HYPOTHÈSE jusqu'au devis | INCONNU | INCONNU |
| Relevé de règlement exportable | INCONNU (format) | INCONNU | INCONNU |
| Statut réglementaire | à confirmer par écrit auprès du prestataire | agrément BEAC 2023 (rapport lu) | agrément BEAC 2022 (rapport lu) |

Les pages de transferts de Notch Pay se contredisent sur les statuts et les événements : le contrat ci-dessous traite tout
statut non final comme « en cours » (jamais comme un échec). Qualification juridique de NÉVARYS (PSP, distributeur,
simple marchand) pour la collecte et pour le versement de commissions à des affiliés : **à confier à un avocat**
(Règlement 04/18/CEMAC/UMAC/COBAC lu en partie ; LBC/FT non lu à la source). Fiscalité des commissions : R7 (LOT 05), non tranchée.

## 2. Contrat d'adaptateur v1.0 (code : `retraits/adaptateur.py`, `payments/fournisseurs/base.py`)

Collecte (existant, `Fournisseur`) : `initier`, `consulter`, `annuler`, `verifier_signature`, `lire_notification`, `rembourser`
(optionnel, non supporté par défaut). Décaissement (`AdaptateurDecaissement`) : `decaisser(cle, montant, devise, operateur, numero)`,
`consulter(cle)`, `verifier_signature`, `lire_notification`, `rapprocher(relevé)`, `rembourser` (optionnel).

Règles du contrat (imposées par NÉVARYS, pas supposées du prestataire) :
1. la référence marchande est la clé d'idempotence côté NÉVARYS ; elle est écrite en base (outbox) AVANT l'appel ;
2. aucun appel réseau dans une transaction SQL ; issue inconnue ⇒ fonds conservés, jamais de ré-émission à l'aveugle ;
3. statuts normalisés : en_attente, réussi, échoué, annulé, inversé ; « introuvable » ne prouve pas la non-exécution ;
4. un succès n'est enregistré qu'après LECTURE du statut par le serveur, avec référence, montant net et devise XAF concordants ;
5. notification : corps borné, signature, déduplication persistante, horodatage dans la fenêtre si le schéma le porte ;
6. chaque adaptateur déclare son schéma de signature ; en l'absence de schéma vérifié (MTN, Orange), repli « notification non
   fiable puis lecture du statut » ;
7. montants XAF entiers ; aucun flottant.

Au LOT 06, SEUL le simulateur local existe (aucun faux adaptateur de prestataire) : `NEVARYS_PAYOUT_ADAPTATEUR = "simule"` est la
seule valeur acceptée, la garde `NEVARYS_PAIEMENT_RESEAU_INTERDIT` interdit tout adaptateur de collecte réel en test et en
développement, et un test prouve l'absence de connexion sortante (`socket.connect` interdit) pendant un paiement et un retrait.

## 3. Simulateur déterministe (scénario = deux derniers chiffres du numéro fictif)

00 succès · 01 en attente puis succès · 02 échec définitif · 03 refus immédiat (aucune opération) · 04 coupure AVANT acceptation ·
05 coupure APRÈS acceptation · 06 succès avec montant rapporté erroné · 07 succès puis annulation du prestataire · 08 en attente
indéfinie. Callbacks fabriqués avec secret FICTIF (jamais dans le dépôt : variable d'environnement, valeur de test dans les réglages de test).

## 4. Compléments au dossier d'arbitrage (`docs/lot05/B_DOSSIER_ARBITRAGE_COMMISSIONS.md`) — HYPOTHÈSES, rien n'est décidé

| # | Question | Proposition de départ (simulation) | Remarque |
|---|---|---|---|
| Q16 | Qui supporte les frais de retrait | l'affilié (brut = net + frais), affichés avant confirmation | décision commerciale + information précontractuelle |
| Q17 | Barème des frais | 1 % arrondi à l'unité SUPÉRIEURE + frais fixes 0 | repère : 1 % annoncé par Notch Pay, non contractuel |
| Q18 | Montant minimum, maximum, plafond journalier | 2 000 / 200 000 / 300 000 FCFA | hypothèses ; plafond annoncé chez Notch Pay : 500 000 FCFA/jour |
| Q19 | Délai avant usage d'un nouveau bénéficiaire | 24 h, notification de l'ancien et du nouveau canal | à calibrer avec l'avis de sécurité |
| Q20 | Issue incertaine | fonds conservés, incident, résolution à quatre yeux avec preuve du relevé | délai maximal d'investigation à décider |
| Q21 | Créance ouverte et retrait | retrait refusé tant qu'une créance existe ; jamais de reprise automatique de fonds déjà envoyés | décision juridique (Q8, Q13) |
| Q22 | Retour/remboursement après un retrait | la réduction prend d'abord l'en-attente puis le disponible ; le reste devient CRÉANCE à arbitrer | pas de compensation automatique |

Exemples FICTIFS en XAF (frais 1 % supérieur, brut 10 000) : disponible 50 000 → réservé 10 000, disponible 40 000 ; succès :
réservé 0, versé 9 900, frais retenus 100 ; échec définitif : disponible 50 000. Brut 2 001 : frais 21, net 1 980.
Tous couverts par `retraits/tests/test_retraits.py` (montants identiques). Le sous-ledger reste distinct de la comptabilité
SYSCOHADA (aucune correspondance de comptes décidée ; à valider par un expert-comptable).
