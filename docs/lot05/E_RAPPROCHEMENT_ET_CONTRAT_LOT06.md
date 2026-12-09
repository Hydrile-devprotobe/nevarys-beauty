# LOT 05 — Phase E : rapprochement et préparation du LOT 06 (aucune intégration réelle)

## 1. Rapprochement (`commissions/rapprochement.py`, `manage.py commissions_rapprocher`)

Lecture seule par défaut, sur un instantané cohérent (transaction REPEATABLE READ, READ ONLY) ; code de sortie 1 en cas de constat critique ; `--consigner` écrit une trace ;
`--arret-sur` suspend en plus les validations (levée seulement par une personne habilitée, motif ≥ 20 caractères, et
seulement si plus aucun constat critique ne subsiste). Aucun correctif financier automatique.

| Contrôle | Gravité |
|---|---|
| Σ débits = Σ crédits par devise | critique |
| chaque écriture : ≥ 2 lignes, équilibrée | critique |
| par commission : charge = attente + disponible − créance ; projection = ledger ; 0 ≤ net ≤ initial ; annulée ⇒ 0 ; validée ⇒ attente 0 | critique |
| une seule commission active et un seul bénéficiaire net par vente | critique |
| aucun dû négatif ; identité globale charge = dû − créances | critique |
| écriture sans commission | critique |
| ajoutés après les revues : compte d'un autre affilié touché par une écriture de la commission ; part négative par commission ; commission en attente avec une part validée ; montant initial ≠ règle appliquée à la base initiale | critique |
| vente éligible sans commission, programme actif (exhaustivité) | avertissement |
| vente devenue inéligible ou montant attendu ≠ comptabilisé (en attente de traitement) | avertissement |
| créance à arbitrer | avertissement |

Écran : WORKSHOP › Finance › Commissions › Contrôle (lancement réservé au droit de rapprochement ; explications en
clair pour chaque code ; levée de l'arrêt sûr avec motif et case « Je confirme »).

Remarque de la revue comptable (C3) : l'identité « charge = attente + disponible − créance » découle de l'équilibre des
écritures ; elle est conservée comme garde-fou mais n'apporte pas d'assurance supplémentaire ; les contrôles ajoutés
ci-dessus la complètent. Points à intégrer au LOT 06 (C13) : les futures écritures de retrait ne doivent pas apparaître
comme « orphelines », et un compte « Réservé au retrait » ne doit pas faire naître de créance à tort.

## 2. Contrat futur de retrait (LOT 06) — À CONCEVOIR, rien n'est implémenté

| Élément | Exigence proposée |
|---|---|
| Identifiant | `DemandeRetrait` à identifiant stable et clé d'idempotence fournie par la plateforme |
| Réservation de fonds | écriture « Disponible → Réservé au retrait » avant tout appel fournisseur ; libération par écriture compensatoire |
| États | demandé → approuvé (personne ≠ demandeur) → envoyé au fournisseur → **incertain** (délai, coupure) → confirmé / échoué ; jamais « payé » sans preuve du fournisseur |
| États incertains | aucune nouvelle tentative automatique sans requête de statut ; réconciliation fournisseur obligatoire |
| Réconciliation | relevé du fournisseur rapproché ligne à ligne ; divergences en arrêt sûr |
| Séparation | approbation ≠ exécution ≠ rapprochement ; plafonds ; step-up (ré-authentification déjà préparée au LOT 04) |
| Numéro de retrait | preuve de possession par OTP réel, refroidissement après changement (durée à décider ; aucune source ne la chiffre — R8), notification de l'ancien et du nouveau canal |
| Créances | compensation éventuelle avec de futures commissions : **décision juridique** préalable |

## 3. Prérequis avant LOT 06 (à arbitrer par le propriétaire)

1. Décisions Q1–Q15 du dossier d'arbitrage (taux, base, délai, arrondi, plafonds, créances).
2. Avis d'un avocat (statut de l'affilié P-03 : agent commercial, courtier ou apporteur selon l'AUDCG OHADA ; charte ;
   mentions de partenariat ; données P-01 / loi 2024/017) et d'un expert-comptable (retenues à la source, AIR, NIU,
   TVA, déclarations, conservation des pièces) — R7 ne permet aucune conclusion ferme.
3. Choix d'un prestataire Mobile Money / SMS / e-mail, revue de sécurité, contrat, KYC/LBC-FT (BEAC/COBAC, non lus en
   détail — R7).
4. Canal réel de vérification (R-53 n'est que simulé), refroidissement du numéro de retrait.
5. Tests humains (0 au LOT 05) et revue de sécurité humaine.
6. Hébergement isolé (B-17, LOT 08) avant toute donnée réelle.

## 4. Limites de la simulation

Horloge, paiements, remboursements et encaissements des tests sont fictifs ; aucun volume réel ; aucune mesure de
terrain ; les montants affichés aux affiliés en démonstration ne sont pas dus.
