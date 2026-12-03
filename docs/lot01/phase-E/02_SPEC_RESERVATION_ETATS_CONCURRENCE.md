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
Aucune valeur d'un axe n'est déduite d'un autre sans règle écrite ci-dessous ; l'interface affiche les axes séparément (acquis de la phase D).

## 2. Transitions réservation (acteur / préconditions / effets / échecs)
| De → Vers | Acteur | Préconditions | Effets | Échecs |
|---|---|---|---|---|
| ∅ → reçue | client (lien produit) ou agent (saisie assistée) | validation des 5 champs, variante publiée, quantité ≤ max, stock disponible, plafonds | détention de stock (voir §4), échéance calculée, jeton de suivi créé | stock, plafond, validation → aucune création |
| reçue → rappelée | agent | permission `rappeler`, verrou d'édition | tentative notée, journal | conflit de verrou |
| reçue/rappelée → confirmée | agent | permission `confirmer`, verrou, stock toujours détenu | création unique d'une `Commande` (OneToOne), `consommer`/conserver la détention, journal | double conversion impossible (contrainte unique + `select_for_update`) ; réservation expirée/annulée refusée |
| reçue/rappelée/confirmée → annulée | client vérifié, agent | non encaissée, non livrée | libération de stock idempotente, journal | encaissée → refus : passer par remboursement (flux `payments.services.rembourser`) |
| reçue/rappelée → expirée | système | `detention_jusqu_a ≤ maintenant` ou plafond absolu atteint | libération idempotente | tâche rejouable |
| tout → à_vérifier | système | incohérence détectée (stock, paiement) | gel, alerte | sortie par action humaine journalisée |
Invariants : (I1) une demande a au plus une commande ; (I2) stock détenu par demande = quantité si état ∈ {reçue, rappelée, confirmée sans commande consommée}, sinon 0 ; (I3) `stock_reserve ≤ stock_physique` (contrainte existante `reserve_inferieur_au_physique`) ; (I4) aucune transition depuis annulée/expirée ; (I5) un encaissement ne peut être appliqué qu'une fois par `TentativePaiement` (existant : `cle_dedup`, contraintes) ; (I6) aucun état inconnu n'est converti en succès.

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
`CheckConstraint(quantite ≥ 1)`, `CheckConstraint(plafond_absolu_a ≥ detention_jusqu_a)`, `UniqueConstraint(cle_idempotence)`, `UniqueConstraint(commande)` partielle (non nulle), index `(etat, detention_jusqu_a)` pour la tâche d'expiration, index `(telephone_hash, etat)` pour les plafonds, index `(attribution_affilie, cree_le)`. Le téléphone est conservé en E.164 chiffré au repos si le LOT 07 le décide ; pour les plafonds, utiliser une empreinte HMAC (clé serveur) du numéro, jamais le numéro en clair dans les clés de limiteur ni dans les journaux.

## 6. Horaires, jours fermés, expiration
Calendrier structuré `Africa/Douala` (UTC+1, sans heure d'été) : `PlageHoraire` par jour + `JourFerme` (dates). Règle d'échéance (hypothèse configurable) : `echeance = min(max(t, prochaine_ouverture(t)) + detention, t + plafond_absolu)`. Cas à tester : samedi soir après fermeture, dimanche, jour férié, passage minuit. Constat D1 : une réservation créée le samedi à 19 h peut expirer le dimanche sans ouverture pour rappeler ⇒ ARBITRAGE LOT 02 : (a) plafond absolu plus long que la prochaine ouverture, ou (b) expiration repoussée au premier créneau ouvré, ou (c) message honnête au client. Aucun délai n'est promis au client tant que non décidé. Expiration et libération automatiques, y compris week-end, sous le plafond absolu.

## 7. Plafonds anti-abus partagés et persistants
Compteurs en base (`LimiteAbus`/`LimiteClient`) par portées : téléphone (HMAC), appareil (cookie opaque, non obligatoire), réseau (IP via `core.reseau.ip_client`, prudent : de nombreux clients camerounais partagent une IP d'opérateur — la limite IP est donc LARGE et jamais bloquante seule), global (disjoncteur). Réponses neutres et uniformes. Objectifs : pas d'accaparement du stock par un tiers qui connaîtrait un numéro (le plafond par numéro est un compromis : 3 actives configurables, déblocage par le centre d'appels), pas de blocage injustifié d'un foyer ou d'un réseau partagé. Les réservations confirmées non livrées comptent dans le plafond par numéro (constat D1-I8).

## 8. Commande assistée et canaux
Trois informations séparées et persistantes : `canal_entree` (comment le client est arrivé : direct, whatsapp, téléphone), `attribution_affilie` (qui a apporté la vente), `mode_saisie` (client ou assistée, avec `agent`). Un lien affilié partagé par WhatsApp garde `canal_entree=whatsapp` ET l'attribution (cookie/jeton d'attribution signé, durée configurable, non décidée). L'attribution manuelle exige la permission `attribuer`, un motif, une trace d'audit ; l'auto-attribution est refusée (affilié = client : même téléphone normalisé ou même utilisateur).
