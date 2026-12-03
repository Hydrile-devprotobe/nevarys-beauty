# Phase E — Spécification : réservation, six axes d'état, stock et concurrence

Faits = code inspecté ; hypothèses = valeurs configurables non décidées (4 h, 3 actives, rappel 30 min, quantité max) ; recommandations = ce document ; décisions = registre DECISIONS.txt.

## 1. Six axes d'état distincts (jamais fusionnés dans un champ unique)
| Axe | Porteur | Valeurs |
|---|---|---|
| Réservation | `DemandeReservation.etat` | reçue, rappelée, confirmée, annulée, expirée, à_vérifier (état inconnu) |
| Commande | `orders.Commande` (annulee_le, lignes) | pas de commande, confirmée, en préparation, annulée |
| Livraison | `Commande.statut_logistique` (`StatutLogistique`) | aucune, à préparer, en préparation, expédiée, livrée, bloquée |
| Encaissement | `Commande.statut_paiement` (`StatutPaiement`) + `TentativePaiement` | en attente, payé, échoué, expiré, à vérifier (+ remboursé via `Remboursement`) |
| Commission | `Commission.etat` | en_attente, disponible, bloquée_retrait, versée, ajustée, annulée |
| Retrait | `DemandeRetrait.etat` | demandé, approuvé, en_traitement, confirmé, échoué, refusé, à_vérifier |
Remarque (E1-M1) : l'axe « commande » est DÉRIVÉ, non stocké (`annulee_le`, `statut_logistique`, absence/présence de commande). Aucune valeur d'un axe n'est déduite d'un autre sans règle écrite ci-dessous ; l'interface affiche les axes séparément (acquis de la phase D).

## 2. Transitions réservation (acteur / préconditions / effets / échecs)
| De → Vers | Acteur | Préconditions | Effets | Échecs |
|---|---|---|---|---|
| ∅ → reçue | client (lien produit) ou agent (saisie assistée) | validation des 5 champs, variante publiée, quantité ≤ max, stock disponible, plafonds | détention de stock (voir §4), échéance calculée, jeton de suivi créé | stock, plafond, validation → aucune création |
| reçue → rappelée | agent | permission `rappeler`, verrou d'édition | tentative notée, journal | conflit de verrou |
| reçue/rappelée → confirmée | agent | permission `confirmer`, verrou, stock toujours détenu | création unique d'une `Commande` (OneToOne), `consommer`/conserver la détention, journal | double conversion impossible (contrainte unique + `select_for_update`) ; réservation expirée/annulée refusée |
| reçue/rappelée/confirmée → annulée | client vérifié, agent | non encaissée, non livrée | libération de stock idempotente, journal | encaissée → refus : passer par remboursement (flux `payments.services.rembourser`) |
| reçue/rappelée → expirée | système | `detention_jusqu_a ≤ maintenant` ou plafond absolu atteint | libération idempotente | tâche rejouable |
| tout → à_vérifier | système | incohérence détectée (stock, paiement) | gel, alerte | sortie par action humaine journalisée |
Invariants : (I1) une demande a au plus une commande ; (I2) stock détenu par demande = quantité si état ∈ {reçue, rappelée, confirmée sans commande consommée}, sinon 0 ; (I3) `stock_reserve ≤ stock_physique` (contrainte existante `reserve_inferieur_au_physique`) ; (I4) aucune transition depuis annulée/expirée ; (I5) un encaissement ne peut être appliqué qu'une fois : garde de statut dans `payments.services.appliquer`, verrou Tentative+Commande et contrainte `une_tentative_active_par_commande` (`cle_dedup` ne déduplique que les `EvenementPaiement`) ; (I6) aucun état inconnu n'est converti en succès.

## 3. Livraison, encaissement, annulation, remboursement
Livraison : réutiliser `StatutLogistique` et les services de `orders` / `logistics` (préparation, expédition). Paiement à la livraison : compatible (une valeur de mode de règlement `a_la_livraison` à prévoir côté `Commande`/`TentativePaiement`), DÉSACTIVÉ par `ParametresReservation.paiement_livraison=False` ; aucune ligne de code ne le rend actif tant que le propriétaire ne le décide pas. Encaissement : flux `payments.services` existant ; la commission ne dépend que de l'encaissement confirmé. Remboursement : `payments.services.rembourser` (existant) ; il déclenche l'ajustement de commission (04 §5). Annulation après encaissement : jamais automatique, voie remboursement.

## 4. Stock atomique, détention, concurrence
- Détention : dans une transaction `atomic()`, `Variante.objects.select_for_update().get(pk=…)` puis incrément de `stock_reserve` sous contrainte `stock_reserve ≤ stock_physique` ; ou `UPDATE … SET stock_reserve = stock_reserve + :q WHERE id = :id AND stock_physique - stock_reserve >= :q` et lecture du nombre de lignes modifiées (zéro ⇒ stock insuffisant). Recommandé : l'UPDATE conditionnel (une instruction, pas de fenêtre).
- Ordre de verrouillage fixe : Variante (ordre croissant d'id si plusieurs) → DemandeReservation → Commande → écritures de livre. Évite les interblocages.
- Expiration et libération idempotentes : tâche `SELECT … FOR UPDATE SKIP LOCKED` sur `etat IN (reçue, rappelée) AND detention_jusqu_a <= now()` ; libération conditionnée par le changement d'état (`UPDATE … WHERE etat IN (…)` ; rowcount 1 ⇒ libérer ; 0 ⇒ déjà fait).
- Réponse perdue : `cle_idempotence` unique fournie par le client (champ caché généré côté serveur, usage unique) ; rejeu ⇒ renvoie la même demande, sans la détailler à un tiers (le rejeu exige la même session ou la même clé secrète) ; jamais de seconde détention.
- Concurrence d'édition : verrou applicatif court (`verrou_par`, `verrou_jusqu_a`) + `version` entière (verrouillage optimiste) ; conflit ⇒ message « rechargez avant d'agir ».
- Deux onglets / deux appareils : l'état de vérité est la base ; aucun état de décision en stockage navigateur (leçon D1-I7).
- Double conversion : contrainte `UNIQUE(commande)` sur la demande + verrou ; double encaissement : contraintes existantes de `payments`.

## 5. Contraintes et index proposés
`CheckConstraint(quantite ≥ 1)`, Plafond : `plafond_absolu_a` est l'invariant DUR ; toute prolongation par un agent est bornée à ce plafond (la contrainte `detention_jusqu_a ≤ plafond_absolu_a` est conservée) ; l'option (b) du §6 doit donc fixer le plafond assez loin, ou être abandonnée. `UniqueConstraint(cle_idempotence)`, `OneToOne(commande, null=True)` (déjà unique, NULL multiples permis), index PARTIELS `(etat, detention_jusqu_a) WHERE etat IN ('recue','rappelee')` pour l'expiration et `(telephone_hash) WHERE etat IN (actives)` pour les plafonds, index `(etat, cree_le)` pour la file de rappel, index `(attribution_affilie, cree_le)`. Le téléphone est conservé en E.164 chiffré au repos si le LOT 07 le décide ; pour les plafonds, utiliser une empreinte HMAC (clé serveur) du numéro, jamais le numéro en clair dans les clés de limiteur ni dans les journaux.

## 6. Horaires, jours fermés, expiration
Calendrier structuré `Africa/Douala` (UTC+1, sans heure d'été) : `PlageHoraire` par jour + `JourFerme` (dates). Règle d'échéance (hypothèse configurable) : `echeance = min(max(t, prochaine_ouverture(t)) + detention, t + plafond_absolu)`. Cas à tester : samedi soir après fermeture, dimanche, jour férié, passage minuit. Constat D1 : une réservation créée le samedi à 19 h peut expirer le dimanche sans ouverture pour rappeler ⇒ ARBITRAGE LOT 02 : (a) plafond absolu plus long que la prochaine ouverture, ou (b) expiration repoussée au premier créneau ouvré, ou (c) message honnête au client. Aucun délai n'est promis au client tant que non décidé. Expiration et libération automatiques, y compris week-end, sous le plafond absolu.

## 7. Plafonds anti-abus partagés et persistants
Compteurs en base (`LimiteAbus`/`LimiteClient`) par portées : téléphone (HMAC), appareil (cookie opaque, non obligatoire), réseau (IP via `core.reseau.ip_client`, prudent : de nombreux clients camerounais partagent une IP d'opérateur — la limite IP est donc LARGE et jamais bloquante seule), global (disjoncteur). Réponses neutres et uniformes. Objectifs : pas d'accaparement du stock par un tiers qui connaîtrait un numéro (le plafond par numéro est un compromis : 3 actives configurables, déblocage par le centre d'appels), pas de blocage injustifié d'un foyer ou d'un réseau partagé. Les réservations confirmées non livrées comptent dans le plafond par numéro (constat D1-I8).

## 8. Commande assistée et canaux
Trois informations séparées et persistantes : `canal_entree` (comment le client est arrivé : direct, whatsapp, téléphone), `attribution_affilie` (qui a apporté la vente), `mode_saisie` (client ou assistée, avec `agent`). Un lien affilié partagé par WhatsApp garde `canal_entree=whatsapp` ET l'attribution (cookie/jeton d'attribution signé, durée configurable, non décidée). L'attribution manuelle exige la permission `attribuer`, un motif, une trace d'audit ; l'auto-attribution est refusée (affilié = client : même téléphone normalisé ou même utilisateur).


## 9. Corrections issues de la revue E1 (agent, pas audit humain)
- **Verrouillage** : l'ordre du §4 est REMPLACÉ par l'ordre unique de 01 §7 : `DemandeReservation → Commande → TentativePaiement → Variante (pk croissant) → Reservation/DetentionDemande → livre`. Test d'interblocage à deux processus. Aucun appel prestataire sous verrou.
- **Détention** : enregistrée dans `DetentionDemande` (une ligne par variante/composant) ; l'invariant I2 devient vérifiable : `Σ détentions + Σ orders.Reservation actives = stock_reserve`. Coffrets/Box via `besoins_de()`.
- **Confirmation** : la détention est TRANSFÉRÉE à la commande dans la même transaction (jamais libérée puis recréée : pas de fenêtre de perte de stock, pas de double détention). Le service `creer_commande_depuis_demande` est décrit en 01 §7.
- **Transitions** : `à_vérifier` est un gel : on y entre depuis reçue/rappelée/confirmée uniquement (pas depuis annulée/expirée, I4 maintenu) ; on en sort par action humaine journalisée vers l'état antérieur ou « annulée » (choix de l'agent, avec motif). L'état « confirmée sans commande » n'existe pas : la confirmation crée la commande atomiquement (I2 corrigé : détention sur la demande seulement pour reçue/rappelée ; après confirmation, elle appartient à `orders.Reservation`). Annulation d'une demande confirmée : la libération passe par `annuler_impaye`/`cloturer_non_paye` (existant) — ces fonctions appellent le prestataire AVANT la transaction : chemin à décrire et tester.
- **Idempotence de la clé** : `cle_idempotence` NULLABLE (saisies assistées sans clé) + `empreinte_requete` (comme `Commande`) pour détecter la même clé avec un contenu différent (refus explicite plutôt qu'un rejeu silencieux) ; le rejeu est autorisé à la même session ou avec le secret de la clé.
- **Expiration** : une transaction = changement d'état + libération de la détention (sinon un crash laisserait l'état changé sans libération) ; la contrainte `stock_reserve ≥ 0` protège d'un double décrément ; traitement par lots (`LIMIT 100`, boucle) ; passe isolée dans un `try` DISTINCT de `reconcilier()` dans `nevarys_taches.py` (une exception de rapprochement ne doit pas empêcher l'expiration) ; métrique de retard (âge de la plus vieille demande échue) et alerte de supervision. Le « `SKIP LOCKED` » cité en docstring n'est pas réellement utilisé dans `reconcilier` aujourd'hui : à implémenter pour la nouvelle passe.
- **Verrou d'édition** : horloge de la base (`now()`), prise atomique `UPDATE … WHERE verrou_par IS NULL OR verrou_jusqu_a < now()`, `version` testée dans le `WHERE` de chaque UPDATE ; aucun `FOR UPDATE` tenu pendant un appel externe.
- **Fuseau** : `TIME_ZONE="Africa/Douala"`, `USE_TZ=True` (settings/base.py:175) : calculs en heure locale (`zoneinfo`) puis stockage UTC ; horloge injectable (`maintenant=`, comme `reconcilier`) pour des tests déterministes.
- **Paiement à la livraison** (E1-M6) : prévoir un champ distinct « mode de règlement » plutôt qu'une valeur de statut (évite un `AlterField` sur `StatutPaiement`).
- **Tests de concurrence** : `TransactionTestCase`/processus sur PostgreSQL (jamais SQLite, jamais threads dans `TestCase`) : double détention du dernier exemplaire, double confirmation, expiration vs confirmation, interblocage paiement/annulation.

## 10. Exigence de concurrence du plafond par numéro (clôture LOT 01, DP-3)
Le verrou `LimiteAbus(cle_hmac)` est déjà décrit en 01 §7 (E1-B5) ; la présente section couvre le cas sans demande existante. La première demande d'un numéro doit être protégée comme les suivantes : une ligne de verrou `LimiteAbus` (clé HMAC) est créée par `INSERT … ON CONFLICT DO NOTHING`, puis verrouillée par `SELECT … FOR UPDATE` dans la même transaction que l'insertion de la demande et le comptage des demandes actives. L'ordre des verrous est vérifié sur tous les chemins historiques (paiement, annulation, expiration, confirmation) avant implémentation. Ces garanties sont SPÉCIFIÉES et ne sont PAS implémentées.
