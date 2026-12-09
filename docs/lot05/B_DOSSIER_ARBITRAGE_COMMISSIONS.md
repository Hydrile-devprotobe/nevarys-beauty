# LOT 05 — Phase B : dossier d'arbitrage des commissions (aucune décision prise)

**Statut : HYPOTHÈSES de simulation.** Aucun taux, seuil, délai, arrondi, plafond ni traitement fiscal n'est décidé.
Les exemples sont **fictifs**. Les décisions appartiennent au propriétaire, après avis d'un avocat et d'un
expert-comptable camerounais (R7 : aucune conclusion fiscale ferme n'a pu être établie). Ce document n'est pas un avis
juridique, fiscal ou comptable.

## 1. Principes non négociables déjà codés

| Principe | Mise en œuvre (vérifiée par tests) |
|---|---|
| Commission seulement sur une vente **attribuée, figée, livrée ET payée** | `eligibilite()` : livraison `livree` + paiement en ligne vérifié (`paye`) ou encaissement à la livraison **rapproché** |
| Jamais sur clic, réservation, commande non livrée, encaissement non vérifié, recrutement | aucun chemin de calcul ; tests `Calcul.test_aucune_commission…`, `test_encaissement_a_la_livraison_rapproche_seulement` |
| Écart d'encaissement clos ≠ paiement | `ecart_clos` exclu (test) |
| Montants entiers XAF, jamais de float | `PositiveIntegerField` / `PositiveBigIntegerField`, arithmétique entière |
| Règle versionnée, datée, approuvée à quatre yeux, non rétroactive, immuable | `RegleCommission` + trigger PostgreSQL + contraintes |
| Sans règle approuvée ET interrupteur activé : rien n'est calculé | `ParametresCommission.programme_actif` (faux par défaut) |
| Un seul bénéficiaire net par vente ; pas de cumul avec le parrainage historique | contrainte « une commission active par vente », rapprochement, DEC-233/DEC-320 |
| Paiement client ≠ dette envers l'affilié ≠ commission ≠ futur retrait | comptes distincts du sous-ledger ; aucun retrait |

## 2. Questions à arbitrer et alternatives

| # | Question | Alternatives (hypothèses configurables) | Proposition de départ pour la simulation | Source / limite |
|---|---|---|---|---|
| Q1 | Base éligible | A. marchandises − remise ; B. A − taxes incluses ; C. B + livraison ; D. total encaissé | **B** (hors taxes, hors livraison, hors carte cadeau) | Pratique d'affiliation non lue (R6 : 0 source) ; hypothèse prudente |
| Q2 | Carte cadeau | exclure la part réglée par carte ou l'inclure | **exclure** (hypothèse) | Correction après revue comptable (C6) : la vente d'une carte cadeau (commande numérique) est elle-même inéligible ; exclure la part payée par carte fait donc que ce montant n'est commissionné **nulle part**. Le motif « éviter un double commissionnement » était inexact : c'est un choix prudent, en défaveur de l'affilié, **à arbitrer** |
| Q3 | Taux | taux unique ; par catégorie ; par palier | **taux unique** hypothétique (5 % = 500/10 000 dans les tests) | aucun taux sourcé ; décision commerciale |
| Q4 | Arrondi | à l'unité inférieure ; au plus proche | **inférieur** (jamais au-delà du calcul exact) | XAF sans décimale (R10, MDN) |
| Q5 | Plafond par vente | aucun ; plafond fixe ; plafond au prorata de la base restante | **aucun** (paramètre prêt) | décision commerciale. Revue comptable C5 : avec un plafond, un remboursement partiel peut ne produire **aucune** réduction (10 %, plafond 5 000, base 100 000 → 5 000 ; après 40 000 remboursés : 6 000 plafonnés à 5 000). Comportement actuel signalé à l'écran ; **à arbitrer** avant tout usage d'un plafond |
| Q6 | Délai de validation | 7, 14, 30 jours après éligibilité | **14 j** dans les tests ; à caler sur la politique de retours | pratiques non sourcées (R6) |
| Q7 | Retour partiel / remboursement | réduction de la base du montant remboursé ; réduction au prorata hors taxes et hors livraison | **réduction de la base du montant remboursé TTC** (prudente) | Revue comptable C7 : la carte cadeau, les taxes et les remboursements (TTC, livraison comprise) sont retirés en entier d'une base hors taxes et hors livraison, ce qui réduit la base plus qu'un calcul au prorata (exemple : 3 400 au lieu de 4 200). En défaveur de l'affilié : **à arbitrer par écrit** |
| Q8 | Remboursement après validation | réduction du « disponible » ; créance sur l'affilié | **réduction du disponible**, puis **créance à arbitrer** si un futur retrait l'a déjà vidé ; aucune récupération automatique | décision et base légale à valider |
| Q9 | Annulation / vente devenue inéligible | annulation compensatoire totale | **annulation compensatoire** référencée | — |
| Q10 | Fraude avérée | suspension de validation ; annulation après décision humaine | **validation suspendue** (affilié non actif) ; annulation seulement par décision (correction ou retrait d'attribution) | aucune sanction automatique (mandat) |
| Q11 | Correction d'attribution | réécriture (interdite) ; compensation | **compensation** : annulation de la commission de l'ancien affilié, nouvelle génération pour le nouveau | R-55 |
| Q12 | Suspension / révocation | droits acquis gelés ; perdus | **gelés** (non validés tant que l'affilié n'est pas actif), décision humaine | droit acquis à confirmer juridiquement |
| Q13 | Solde négatif | interdit ; créance | **créance à arbitrer**, jamais compensée automatiquement avec de futures commissions | — |
| Q14 | Fiscalité (retenue, AIR, TVA, NIU) | — | **non décidée** ; aucun prélèvement simulé | R7 : arrêté MINFI/DGI 2026 (AIR 2,2 % / 10 % hors fichier actif, art. 92 bis 5 %…) : **à valider par un expert-comptable**, non transposé |
| Q15 | Seuil et rythme de retrait | — | **hors LOT 05** (LOT 06) | — |

## 3. Exemples chiffrés FICTIFS (règle de test : 5 %, délai 14 j, arrondi inférieur, base B, sans plafond)

| Cas | Données fictives | Base | Commission | Écritures (D = débit, C = crédit) |
|---|---|---|---|---|
| E1 vente simple | marchandises 20 000, livraison 1 500 | 20 000 | **1 000** | D Charge 1 000 / C En attente 1 000 |
| E2 remise, taxes, carte cadeau | 20 000 − remise 2 000 − carte 3 000 − taxes 1 000 | 14 000 | **700** | idem |
| E3 arrondi | base 10 001 à 3,33 % | 10 001 | **333** (333,0333) | — |
| E4 remboursement partiel avant validation | E1 puis remboursement 4 000 | 16 000 | **800** | D En attente 200 / C Charge 200 |
| E5 remboursement après validation | E4 validée puis +6 000 remboursés | 10 000 | **500** | D Disponible 300 / C Charge 300 |
| E6 remboursement total | E1 puis 20 000 remboursés | 0 | **0 (annulée)** | D En attente 1 000 / C Charge 1 000 (référence à l'écriture de calcul) |
| E7 remboursement échoué | E6 (commission annulée) puis remboursement marqué échoué | 20 000 | **1 000** : nouvelle génération (la commission annulée reste annulée, jamais rouverte) | D Charge 1 000 / C En attente 1 000 (génération 2) ; si la commission n'était que réduite : reprise D Charge / C En attente |
| E8 correction d'attribution | E1 validée pour A1, corrigée vers A2 | 20 000 | A1 : 0 ; A2 : **1 000** en attente | D Disponible(A1) 1 000 / C Charge ; puis D Charge / C En attente(A2) |
| E9 encaissement à la livraison | déclaré puis vérifié : rien ; rapproché : E1 | 20 000 | **1 000** après rapprochement seulement | — |

Cas couverts par les tests de `commissions/tests/` avec les montants ci-dessus : E1, E3, E4, E5, E6, E8 (`test_ledger.py`),
E2 et E7 (`test_revues.py`, ajoutés après la revue comptable C12, qui avait relevé que E2 ne vérifiait pas les 700 et que
E7 n'était pas testé), E9 (`test_flux_reel.py`). Un remboursement répété (remboursement, échec, même remboursement à
nouveau) est testé depuis la correction C1.

Limites signalées par la revue comptable, non corrigées au LOT 05 (arbitrage ou LOT 06) : remboursement d'une commande
payée à la livraison sans pièce de remboursement (C8) ; pas de date de valeur distincte de la date d'écriture (C9) ;
libellés « Charge » et « Créance » à faire correspondre au plan SYSCOHADA par un expert-comptable (C10) ; correction
d'attribution décidée après le délai = validation immédiate pour le nouvel affilié (C11) ; écritures de retrait du
LOT 06 à intégrer au rapprochement et au calcul de créance (C13).

## 4. Paramétrage

Une version = `RegleCommission` : version, taux (pour dix mille, 1–3 000), options de base, plafond, délai (0–365 j),
arrondi, date d'effet **future**, justification, auteur ; approbation par **une autre personne** ayant le droit
d'approuver (Direction) ; ensuite immuable (trigger) et seulement retirable (motif). Une commission garde la version
avec laquelle elle a été calculée. Le changement de règle n'est jamais rétroactif (test).
