# Recette du paiement Mobile Money (lot 3)

État au 22 novembre 2026.

- **Prestataire simulé** : tous les scénarios demandés sont joués et automatisés, sur PostgreSQL 17, en local et en CI.
- **Bac à sable Notch Pay** : aucun scénario n'a été joué. Le compte marchand de test et ses clés (`pk_test_…`, `sk_test_…`, `hsk_test_…`) n'existent pas encore.
- **Ce qui a été vérifié sur l'API réelle** : `api.notchpay.co` est joignable depuis l'environnement de développement. Sans clé, `POST /payments` renvoie 401 ; une référence inconnue renvoie 404.
- **Adaptateur Notch Pay** : il est testé sur des réponses enregistrées, au format de la documentation en vigueur (référence d'API et guides consultés le 22/11/2026).

## 1. Ce que garantit le flux

| Règle | Mise en œuvre |
|---|---|
| Prix, frais, taxes, adresse, pays et devise figés | `orders.services.creer_commande` : copie dans `Commande` et `LigneCommande`, contraintes `total_coherent` et `ligne_total_coherent` |
| Pas de survente | Variantes verrouillées par `SELECT … FOR UPDATE` dans l'ordre des clés, réservation dans la même transaction courte |
| Référence avant l'appel réseau | `TentativePaiement` `{référence}-P1` créée dans la transaction de la commande ; appel au prestataire ensuite |
| Une seule tentative active | Contrainte unique conditionnelle `une_tentative_active_par_commande` |
| Timeout | Lecture par référence marchande (`GET /payments/{reference}`). Si le paiement est introuvable, une seule relance est faite, sans risque puisque Notch Pay refuse une référence dupliquée (409). Sinon la commande passe « à vérifier » |
| Notification | Signature HMAC SHA-256 vérifiée sur le corps brut, déduplication par identifiant d'événement, puis relecture du statut par l'API. Le corps de la notification n'est jamais cru |
| Confirmation | Montant, devise et référence contrôlés. Le déstockage, le statut et le reçu (file de messages) sont écrits dans une seule transaction |
| Réservation | Conservée tant que le paiement n'est pas dans un état terminal impayé. Un paiement encore en cours à échéance est annulé par l'API puis vérifié. Au-delà de 60 min, la commande est signalée à l'équipe |
| Succès tardif | Réservation déjà libérée, la commande passe « à vérifier » et la préparation est bloquée. La Direction réaffecte le stock ou rembourse |
| Retour de la page | Le paramètre `?reference=` ne sert qu'à retrouver la commande. Le statut est toujours relu côté serveur |
| Remboursement | Par API seulement si `NOTCHPAY_REMBOURSEMENT_API=1`, valeur à n'activer qu'après validation contractuelle. Sinon, procédure manuelle tracée : motif, moyen, référence de preuve, auteur |
| Données personnelles | Le jeton de suivi est opaque (HMAC) et seule son empreinte est stockée. Les URL et la chronologie ne contiennent ni nom ni téléphone. Aucun PIN n'est collecté : le portefeuille est saisi sur la page hébergée |

## 2. Scénarios de recette

Légende du mode : **S** = prestataire simulé, automatisé. **R** = Notch Pay sur réponses enregistrées. **B** = bac à sable Notch Pay.

| Scénario demandé | Test automatisé | S | R | B |
|---|---|---|---|---|
| Deux acheteurs sur le dernier SKU | `payments.tests.test_scenarios.DernierArticleTests.test_deux_acheteurs_sur_le_dernier_sku` (deux threads, vraie base) | ✅ | — | non joué |
| Double soumission (web, API avec la même `Idempotency-Key`) | `storefront.tests.test_achat.ApiMobileTests.test_creation_et_double_soumission` | ✅ | — | non joué |
| Succès MTN MoMo puis Orange Money | `…ScenariosTests.test_succes_mtn_puis_orange_sans_double_destockage` | ✅ | ✅ statuts | non joué |
| Refus sur chaque opérateur | `…test_refus_sur_chaque_operateur_libere_la_reservation` | ✅ | ✅ | non joué |
| Autorisation lente | `…test_autorisation_lente_reservation_conservee_puis_annulation_verifiee`, `…test_paiement_toujours_en_cours_a_verifier_sans_liberation` | ✅ | ✅ annulation `DELETE` | non joué |
| Retour après coupure, reprise du suivi invité | `storefront.tests.test_achat.AchatWebTests.test_parcours_complet_et_reprise` (autre navigateur, sans session), `…test_retrouver_par_reference_et_telephone` | ✅ | — | non joué |
| Timeout à la création (avant et après création chez le prestataire) | `…test_timeout_avant_creation_relance_bornee_puis_rapprochement`, `…test_timeout_apres_creation_recupere_par_reference`, `ApiMobileTests.test_rejeu_apres_timeout_retrouve_le_resultat` | ✅ | ✅ 409, 5xx, 429, délai | non joué |
| Webhook absent | `…test_notification_absente_verification_par_le_serveur`, `ApiMobileTests.test_lecture_limitee_a_la_commande` | ✅ | — | non joué |
| Webhook rejoué ou désordonné | `…test_notification_rejouee_et_desordonnee` | ✅ | — | non joué |
| Signature invalide, corps falsifié | `…test_signature_invalide_refusee`, `…test_corps_de_notification_jamais_cru` | ✅ | ✅ HMAC | non joué |
| Succès tardif | `…test_succes_tardif_apres_liberation`, `workshop…test_succes_tardif_resolution_par_la_direction` | ✅ | — | non joué |
| Montant incohérent | `…test_montant_incoherent_bloque_la_preparation`, `test_notchpay…test_montant_non_entier_detecte` | ✅ | ✅ | non joué |
| Remboursement selon la capacité validée | `…test_remboursement_api_non_supporte_par_le_simule`, `…test_remboursement_manuel_trace_avec_preuve`, `workshop…test_remboursement_manuel_depuis_workshop`, `test_notchpay…test_remboursement_api_*` | ✅ manuel | ✅ API derrière l'interrupteur | non joué |
| Pas de double débit ni de double déstockage | `…test_une_seule_tentative_active_par_commande`, `…test_succes_mtn_puis_orange_sans_double_destockage`, `…test_notification_rejouee_et_desordonnee` | ✅ | — | non joué |
| Rapprochement des versements | `…test_import_versement_et_rapprochement`, `workshop…test_rapprochement_import_et_export` | ✅ | — | non joué : format du relevé réel inconnu |
| Prix modifié entre panier et paiement | `…test_prix_modifie_refuse_sans_operation_financiere`, `…test_prix_et_total_figes`, `AchatWebTests.test_total_modifie_demande_confirmation` | ✅ | — | — |
| Reçu, accusé SAV et file dédupliquée | `FileDeMessagesTests.*`, `AchatWebTests.test_demande_sav_horodatee_avec_accuse` | ✅ boîte locale | — | — |
| Retours hors stock vendable jusqu'à inspection | `workshop…test_retour_hors_stock_jusqu_a_inspection` | ✅ | — | — |
| Aucune donnée personnelle dans les URL | `workshop…test_commande_et_suivi_sans_donnee_personnelle_dans_les_url` | ✅ | — | — |

Commande :

```bash
uv run python manage.py test payments storefront.tests.test_achat workshop.tests.test_commandes_workshop --settings=nevarys.settings.test
```

## 3. Rejouer à la main avec le simulateur

En local, l'adaptateur par défaut est `simule`. Après `nevarys_seed_demo`, passer une commande sur BEAUTY : on est redirigé vers une page « Prestataire simulé », marquée comme telle. Cette page n'existe qu'avec l'adaptateur simulé et jamais en production.

| Numéro saisi (fin) | Comportement simulé |
|---|---|
| quelconque | paiement créé en attente ; la page propose : autoriser, refuser, annuler, autoriser sans notification, rejouer la notification, autoriser avec un autre montant |
| `…0003` | délai dépassé **après** création chez le prestataire (le serveur doit retrouver le paiement par référence) |
| `…0009` | délai dépassé **avant** création (une relance, puis rapprochement) |

Le même pilotage existe en ligne de commande, avec la référence marchande de la tentative (`NV-XXXXXX-P1`) ; il est refusé en production. Statuts : `pending`, `processing`, `complete`, `failed`, `canceled`, `expired`.

```bash
uv run python manage.py nevarys_simuler_paiement NV-XXXXXX-P1 complete
```

```bash
uv run python manage.py nevarys_simuler_paiement NV-XXXXXX-P1 complete --sans-notification
```

```bash
uv run python manage.py nevarys_simuler_paiement NV-XXXXXX-P1 complete --montant 1000
```

```bash
uv run python manage.py nevarys_simuler_paiement NV-XXXXXX-P1 complete --rejouer 3
```

Le processus `taches` (`manage.py nevarys_taches`) envoie la file de messages (Mailpit en local, http://localhost:8025), vérifie les paiements en attente et libère les réservations échues. Une passe unique : `--une-fois`.

## 4. Recette dans le bac à sable Notch Pay (à faire)

Préalables, qui relèvent chacun d'une instruction distincte :

1. Ouvrir le compte marchand de test et générer les clés de test.
2. Déclarer l'URL de notification `https://<hôte BEAUTY de recette>/paiements/notifications/notchpay/`.
3. Disposer d'un environnement de recette distinct (`NEVARYS_ENV=recette`).

Secrets GitHub (Settings › Secrets and variables › Actions › onglet Secrets), jamais dans le dépôt :

| Secret | Valeur |
|---|---|
| `NOTCHPAY_PUBLIC_KEY` | clé publique de test, `pk_test_…` |
| `NOTCHPAY_PRIVATE_KEY` | clé privée de test, `sk_test_…` |
| `NOTCHPAY_HASH_KEY` | clé de hachage de test, `hsk_test_…` (signature des notifications) |

Au prochain déploiement, `deploy/scripts/configurer-paiement.sh` écrit ces clés dans `/etc/nevarys/web.env` et passe l'adaptateur à `notchpay`. Sans secrets, la recette reste en paiement simulé. Le script refuse toute clé qui n'est pas de test, et le déploiement échoue alors pour éviter une erreur silencieuse.

URL de notification à déclarer dans le tableau de bord Notch Pay (environnement de test) :

```
https://boutique.34-163-44-179.sslip.io/paiements/notifications/notchpay/
```

La configuration de recette refuse une clé qui n'est pas de test. La production refuse une clé de test et l'adaptateur simulé.

Numéros de test de la documentation Notch Pay, à saisir sur la page hébergée :

| Fin du numéro | MTN `+23767…` | Orange `+23769…` | Scénario |
|---|---|---|---|
| `000000` | succès | succès | succès par opérateur |
| `000001` | fonds insuffisants | fonds insuffisants | refus |
| `000002` | échec | échec | refus |
| `000003` | délai dépassé | délai dépassé | autorisation lente, puis annulation à échéance |
| `000004` | annulation | annulation | annulation par l'acheteur |

À jouer et à consigner dans le tableau du § 2, colonne B, avec la date, la référence marchande et le résultat :

- succès et refus sur chaque opérateur ;
- notification reçue et signature vérifiée ;
- notification rejouée depuis le tableau de bord ;
- webhook désactivé (vérification par le processus `taches`) ;
- retour après fermeture de l'onglet ;
- annulation `DELETE` d'un paiement en attente ;
- export de transactions pour valider le format d'import du rapprochement. Le CSV attendu est `reference_versement,date,reference,montant,commission` ; adapter l'import si le relevé réel diffère.

Points à confirmer avec Notch Pay avant la production :

1. Disponibilité contractuelle de `POST /refunds`. Ce point est décrit dans un guide mais absent de la référence d'API ; activer `NOTCHPAY_REMBOURSEMENT_API=1` seulement après confirmation.
2. Prise en charge d'un en-tête d'idempotence. Il n'est pas documenté aujourd'hui ; la sécurité repose donc sur l'unicité de la référence marchande.
3. Délai de validité d'un paiement en attente et rythme des versements.
