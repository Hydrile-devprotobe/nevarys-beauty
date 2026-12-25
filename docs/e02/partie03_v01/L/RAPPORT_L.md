# E02-L — Intelligence financière et antifraude

Environnement : conteneur local, PostgreSQL 17.12 réel, prestataire **simulé**. Aucun paiement, remboursement ni retrait
réel. Aucune migration, aucune dépendance, aucune valeur commerciale nouvelle.

## 1. Défauts trouvés et corrigés

Chaque défaut a d'abord été reproduit par un test en échec (`payments/tests/test_e02_l_integrite.py`,
`test_e02_l_signalement.py`, `storefront/tests/test_e02_l_invariants.py`).

| N° | Défaut | Effet possible | Correctif |
|----|--------|----------------|-----------|
| L-D1 | « Réaffecter le stock » ne vérifiait pas qu'un paiement existe (le bouton était masqué, pas la requête) | un compte habilité pouvait marquer **payée** une commande jamais payée ou au montant incohérent | paiement vérifié (`paye_le` et tentative réussie) exigé côté service |
| L-D2 | La réponse d'initiation écrasait l'état sans condition | tentative réussie remise « en attente », adresse de paiement effacée | mise à jour limitée aux tentatives non terminées |
| L-D3 | Un refus tardif du prestataire libérait le stock d'une commande déjà confirmée | commande payée repassée « échouée » | état relu sous verrou |
| L-D4 | Clôture manuelle : état non relu sous verrou | confirmation reçue entre-temps écrasée par « expirée » | refus si payée |
| L-D5 | Deux vérifications simultanées relançaient deux fois l'initiation | second appel au prestataire, adresse de paiement perdue | relance prise par mise à jour conditionnelle |
| L-D6 | Notification enregistrée puis traitement en panne : le renvoi répondait « doublon » | succès tardif sur tentative close jamais signalé | « doublon » seulement si la notification a été traitée |
| L-D7 | Corps signé mais non-objet | erreur 500 | 400 « illisible » |
| L-D8 | Double envoi d'un remboursement manuel | deux remboursements enregistrés pour un seul envoi de fonds | même montant et même preuve refusés |
| L-D9 | « Marquer vérifié » rejouable | premier vérificateur et date écrasés | vérification unique sous verrou |
| L-D10 | Relevé de versement à montant négatif | erreur 500 (contrainte de base) | refus explicite |
| L-D11 | `commissions_rapprocher` sur une base sans ligne de paramètres | **commande en échec** (écriture dans un instantané en lecture seule) | lecture sans création |
| L-D12 | Rapprochement des paiements en un seul passage non borné ; une erreur inattendue l'arrêtait | un paiement en erreur retenait tous les suivants | lot borné (`NEVARYS_RAPPROCHEMENT_LOT`, 500, réglage technique), moins récemment vérifiés d'abord, erreurs isolées et signalées |

Deux tests existants simulaient un « succès tardif » sans paiement vérifié (`orders/tests/test_composition_d05.py`,
`reservations/tests/test_revues.py`). Leur mise en place a été rendue conforme au parcours réel ; leurs assertions sont
inchangées.

## 2. Sources de vérité et invariants

| Invariant | Garanti par | Contrôlé par |
|-----------|-------------|--------------|
| Montants en XAF entiers | champs entiers ; aucun flottant monétaire | schéma |
| Prix, remise, frais, total calculés par le serveur ; montant client seulement comparé | `orders/services.creer_commande` | `storefront/tests/test_e02_k_falsification.py` |
| 0 ≤ stock réservé ≤ stock physique ; réservé = détentions actives | contraintes PostgreSQL + verrous | `nevarys_controle_invariants` (`stock_reserve`) |
| Payée ⇒ tentative réussie et date de paiement (hors réservation réglée hors ligne) | `payments/services.appliquer` | `paye_sans_verification` |
| Montant vérifié = total de la commande | `appliquer` (sinon « incohérente ») | `montant_encaisse` |
| Au plus un encaissement réussi par commande | une seule tentative créée par commande | `double_encaissement` |
| Σ remboursements non échoués ≤ encaissé | verrou de commande | `trop_rembourse` |
| Solde de carte = Σ mouvements ; 0 ≤ solde ≤ montant initial | verrou de carte, contraintes | `solde_carte` |
| Journal en partie double équilibré, append-only | déclencheurs PostgreSQL | rapprochement du sous-ledger (inclus) |
| Soldes affilié et réserve de retrait jamais négatifs | ledger + verrous | rapprochement du sous-ledger (inclus) |

Commande de contrôle (lecture seule, code de sortie 1 si un écart existe, aucune donnée personnelle affichée) :

```bash
python manage.py nevarys_controle_invariants
```

## 3. Machine d'états du paiement

```mermaid
stateDiagram-v2
    [*] --> creee : commande créée
    creee --> en_attente : initiation acceptée
    creee --> indeterminee : délai ou coupure
    creee --> echouee : refus définitif
    indeterminee --> en_attente : statut relu « en attente »
    indeterminee --> creee : introuvable (une seule relance)
    en_attente --> reussie : statut relu « réussi » conforme
    en_attente --> incoherente : montant, devise ou référence différents
    en_attente --> echouee
    en_attente --> expiree
    en_attente --> annulee
    expiree --> reussie : succès tardif (commande à vérifier, préparation bloquée)
    annulee --> reussie : succès après annulation (remboursement manuel)
```

`reussie` et `incoherente` ne changent plus. Côté commande : `en_attente → paye | expire | echoue | a_verifier` ;
`a_verifier → paye` uniquement par réaffectation supervisée **avec paiement vérifié**. Une redirection du navigateur ne
change aucun état : seul le statut relu auprès du prestataire le fait.

## 4. Matrice de scénarios

| Scénario | Résultat attendu et obtenu | Preuve |
|----------|---------------------------|--------|
| Double clic, envois simultanés (web, API, carte cadeau, abonnement, SAV) | une seule opération | `storefront/tests/test_e02_k_concurrence.py` |
| Notification dupliquée, simultanée | un seul effet | mesure : 447 notifications simultanées, 0 erreur |
| Notification après panne ou prestataire muet | reprise au renvoi | `NotificationRejoueeTests` |
| Signature absente, fausse ; corps trop gros ou illisible | 403, 413, 400 sans écriture | `test_e02_l_signalement.py`, `test_scenarios.py`, `test_lot06.py`, `test_e02_l_integrite.py` |
| Montant, devise, référence altérés | « incohérente », commande bloquée | `test_scenarios.py`, `test_lot07.py` |
| Délai, coupure avant ou après création | indéterminé puis rapprochement | `test_scenarios.py`, `RelanceConcurrenteTests` |
| Ordre inversé (échec après succès) | ignoré | `EtatConfirmeJamaisEcraseTests` |
| Annulation contre confirmation simultanées | pas d'interblocage, paiement conservé | `reservations/tests/test_concurrence.py` |
| Remboursements simultanés | un seul par commande quand le total serait dépassé | mesure : 49 acceptés sur 200 demandes, 49 commandes payées |
| Retraits simultanés sur le même solde | jamais de disponible négatif | mesure : 3 acceptés sur 48 pour un solde couvrant 3 |
| Commande → paiement → livraison → commission → retrait simulé | soldes exacts, 0 écart | `retraits/tests/test_e02_l_bout_en_bout.py` |
| Écarts injectés (stock, état payé, montant, remboursement, carte, versement) | chacun détecté | `test_e02_l_invariants.py` |
| Remboursement, annulation, retour | écritures compensatoires, historique intact | `commissions/tests/`, `retraits/tests/` |
| Accès croisé affiliés, bénéficiaires, retraits | refusé sans écriture | `retraits/tests/test_affilie.py`, `core/tests/test_e02_k_api.py` |
| PIN, CVV ou OTP de paiement | aucun champ collecté | recherche textuelle dans les gabarits et l'application mobile (0 résultat) |

## 5. Mesures (locales, non contractuelles)

`scripts/e02/mesure_financiere.py --commandes 300 --fils 12`, résultat dans `MESURES_RAPPROCHEMENT_CONCURRENCE.json` :
rapprochement de 151 paiements en 1,0 s ; contrôle des invariants en 0,05 s ; rapprochement du ledger de 300
commissions en 2,1 s ; 0 interblocage PostgreSQL ; 0 écart ; 0 constat critique. Ces durées dépendent de la machine et
ne disent rien d'un volume de production.

Le rapprochement des paiements est borné par lot (500 par passage, passage toutes les 30 s dans la composition de
production) ; celui du sous-ledger est borné ou par lots. La taille de lot n'est pas une règle commerciale ; elle reste à
ajuster avec un prestataire réel (débit autorisé par son contrat).

## 6. Antifraude : règles existantes, explicables

Signaux déterministes déjà en place, sans score opaque ni blocage discriminatoire, avec revue humaine : limites de débit
par adresse et par session ; incohérence de montant, devise ou référence ; succès tardif ; paiement non terminé ;
vélocité d'attribution affiliée (seuil paramétrable) ; double validation des retraits et des activations ; changement de
bénéficiaire avec délai d'utilisation. Les anomalies sont désormais journalisées (référence de commande seule) et les
actions d'équipe portent l'identifiant de requête dans l'audit. Aucun nouveau seuil n'a été introduit.

## 7. R-114 — plafond de commandes impayées : décision requise (B-21)

Protection codée et testée (`orders/tests/test_commandes_impayees.py`), **inactive** :
`NEVARYS_COMMANDES_IMPAYEES_MAX=0`.

- Portée : toutes les commandes créées par `creer_commande` (web, API, **renouvellements d'abonnement**) ; compte les
  commandes qui retiennent encore du stock pour le même téléphone ou la même adresse e-mail. Les cartes cadeaux, sans
  stock, ne sont pas comptées.
- Effet : la commande en trop est refusée sans réserver ; les commandes payées ou expirées ne comptent plus.
- Limites : ne protège pas contre un abus qui change de coordonnées ; un foyer partageant un numéro peut être gêné ; un
  abonné avec des impayés verrait son renouvellement refusé.
- **Proposition (hypothèse, à arbitrer)** : 3, avec suivi des refus pendant les premières semaines. La valeur est une
  décision commerciale du propriétaire ; elle n'est pas activée.

## 8. Autres décisions requises avant toute activation réelle

B-21 (taux, base, plafonds, délais), contrat fournisseur réel (signature, statuts, remboursement par API) : **BLOQUÉ**
tant qu'aucun contrat n'est signé. Hors production, l'adaptateur par défaut est le simulateur et les clés réelles Notch
Pay sont refusées en recette et démonstration. En production (non déployée), la configuration existante vise `notchpay`
par défaut et le démarrage **échoue** sans clés réelles ; le simulateur y est refusé. Aucune clé n'est dans le dépôt :
fournir des clés reste l'acte d'activation, à décider par le propriétaire.

## 9. Critères de sortie

Aucune incohérence financière connue restante sur les parcours testés ; aucun paiement réel ; aucune règle commerciale
non autorisée. Non vérifié : comportement d'un prestataire réel ; charge de production.
