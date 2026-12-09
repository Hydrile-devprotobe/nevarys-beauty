# LOT 04 — Phase E : contrat de données préparé pour le LOT 05 (commissions)

**Aucune décision n'est prise ici** : ni taux, ni seuil, ni délai, ni arrondi, ni solde, ni ledger, ni retrait. Ce
document décrit seulement ce que le LOT 04 expose de stable et d'auditable pour que le LOT 05 puisse s'y brancher
sans modifier le paiement, le stock ou la livraison.

## 1. Identifiants stables

| Donnée | Source | Stabilité |
|---|---|---|
| `Affilie.pk`, `Affilie.code_public` | `affiliation_affilie` | clés ; le code public est opaque et unique |
| `AttributionVente.pk` | `affiliation_attributionvente` | une ligne par vente, `demande` et/ou `commande` uniques |
| `AttributionVente.commande_id` | renseigné à la conversion | l'attribution suit la commande |
| `AttributionVente.fige_le` | conversion | non nul = attribution **figée**, ne change plus |
| `regle_version`, `fenetre_jours`, `mode`, `justification`, `attribue_par` | attribution | preuve de la règle appliquée |

## 2. Évènements auditables (journal `operations.AuditEvent`, action `affiliation`)

candidature soumise, validation, refus, suspension, réactivation, révocation, création/révocation de lien, attribution
(automatique ou manuelle), anomalie. Aucun évènement ne contient d'e-mail, de téléphone, de jeton ni d'IP.

## 3. États de commande pertinents pour une future commission (lecture seule)

`Commande.statut` (paiement), `StatutLogistique` (dont `retournee`, LOT 04), `Livraison`, `Encaissement.statut`
(dont `ecart_clos`), remboursements/retours (V7). Le LOT 05 devra définir **lui-même** à partir de quels états une
vente devient « nette » ; le LOT 04 ne l'a pas décidé. Rappel : retour ≠ remboursement ≠ paiement.

## 4. Questions que le LOT 05 devra trancher (non décidées)

1. Base et taux de commission, arrondi XAF, plafonds ; commission sur le montant HT/TTC, livraison incluse ou non.
2. Délai de rétractation / de validation avant qu'une commission soit due ; sort d'une commission si retour, annulation,
   écart d'encaissement non résolu ou fraude avérée ; sanctions : **jamais automatiques** sans décision humaine motivée.
3. Fiscalité des commissions versées à des particuliers (expert-comptable — voir R2 § 4.2) et statut juridique de
   l'affilié (avocat — P-03, R2 § 4.1).
4. Livre de comptes (ledger) : append-only, idempotence, réconciliation ; séparation des tâches ; contestations.
5. Retrait Mobile Money : fournisseur, KYC, seuils, PIN, step-up (la ré-authentification est prête, rien n'est branché).
6. Données personnelles de l'affilié et du client attribué (P-01) ; durée de conservation du journal.

## 5. Garde-fous à conserver au LOT 05

Pas de commission sur le recrutement ; un seul niveau ; une vente = une attribution ; pas de cumul avec le parrainage
historique ; commission calculée uniquement à partir de données **figées** ; aucune écriture financière dans le chemin
de vente (savepoint) ; aucune dette ni retenue automatique ; contestation avant toute retenue.

## 6. Conditions de passage au LOT 05 (proposition, à valider par le propriétaire)

- Validation écrite des paramètres pilotes (fenêtre, règle d'attribution) après observation de ventes pilotes réelles.
- Avis d'un avocat (P-03, P-01, mentions de partenariat) et d'un expert-comptable camerounais.
- Au moins 5 à 8 tests humains par profil (affilié, Direction, Ventes) : **zéro réalisé au LOT 04**.
- Décision sur l'hébergement et la démonstration (B-17, reporté au LOT 08).
- Autorisation explicite du propriétaire.
