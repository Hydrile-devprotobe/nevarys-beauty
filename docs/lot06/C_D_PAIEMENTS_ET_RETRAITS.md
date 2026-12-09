# LOT 06 — Phases C et D : paiements clients et retraits d'affiliés (SIMULATION LOCALE)

Aucun argent réel, aucun prestataire contacté, aucune donnée réelle. Fonctions désactivées par défaut (activation à quatre yeux).

## 1. Paiements clients (phase C) — réutilisation de `payments/`

Déjà prouvé aux lots précédents et conservé tel quel : états explicites, une tentative active par commande, outbox/inbox,
signature, déduplication, statut relu chez le prestataire avant tout succès, notifications perdues/rejouées/désordonnées,
succès tardif, montant incohérent, timeouts avant/après création, remboursements manuels tracés
(`payments/tests/test_scenarios.py`, `test_audit_financier.py`). Ajouts LOT 06 : corps de notification borné (413), garde
`NEVARYS_PAIEMENT_RESEAU_INTERDIT`, contrat d'adaptateur versionné et sa conformité, test d'absence de sortie réseau
(`payments/tests/test_lot06.py`). Paiement facultatif, réservation sans compte, panier ni paiement obligatoires : inchangés.
Paiement, livraison, stock, retour, remboursement et commission restent des objets distincts ; la commission n'est calculée que livrée ET payée (LOT 05).

## 2. Retraits (phase D) — application `retraits/`

**Ledger** (additif, `commissions/0003`) : comptes par affilié `reserve` et `verse`, compte global `frais`, écritures
`ret_reserve` (D Disponible / C Réservé), `ret_libere` (D Réservé / C Disponible), `ret_regle` (D Réservé brut / C Versé net / C Frais) ;
clé d'événement `ret:<type>:<référence>` idempotente ; empreintes du LOT 05 inchangées. Solde retirable = `disponible` dérivé du
journal (jamais une commission en attente). Identité globale : charge + créances = attente + disponible + réservé + versé + frais.

**États** : réservé → en revue → approuvé → soumis → en attente → réussi / échec définitif / incertain ; rejet et annulation
avant soumission libèrent les fonds ; états finaux immuables (déclencheur) ; bénéficiaire, montants et version des hypothèses figés (déclencheur).

**Double validation** : revue (Finance) ≠ approbation (Direction) ≠ soumission (Finance, jamais l'approbateur) ; contraintes de base
et contrôles serveur ; aucun décideur distinct disponible ⇒ l'opération reste suspendue et visible (aucun contournement).

**Émission** : outbox `TentativeVirement` (une émission ouverte au plus, clé `RT-…-n`) écrite AVANT l'appel ; appel hors transaction ;
issue connue (accepté, refus avant opération) ou inconnue ⇒ « incertain », fonds conservés, incident ouvert ; une émission sans réponse
(crash) devient incertaine après le délai, jamais ré-émise ; le succès n'est enregistré qu'après lecture du statut, référence + montant net + XAF concordants ;
événement contradictoire ou tardif sur un retrait clos ⇒ incident sans mouvement ; résolution d'un incident = proposition + validation par deux personnes avec preuve.

**Ordre des verrous** : Affilié → comptes de l'affilié (identifiants croissants) → demande ; compatible avec LOT 05
(Commande → Commission → Comptes). Preuve : `retraits/tests/test_concurrence.py` (connexions distinctes : trois retraits simultanés sur un solde
→ une seule réservation ; même clé simultanée ; approbation/rejet/annulation simultanés ; soumissions simultanées → une émission ;
retrait contre remboursement total → aucun solde négatif ; callback et interrogation simultanés → un seul règlement).

**Bénéficiaire fictif** : numéro `6XXXXXXXX`, masqué partout (`+237 6** *** 000`), code simulé 8 chiffres (10 min, 5 essais), authentification
récente exigée, délai configurable avant usage d'un nouveau bénéficiaire, notification de l'ancien et du nouveau canal ; jamais de PIN ni d'OTP opérateur.

**Hypothèses** (`ParametresRetrait`, version incrémentée à chaque changement, audit avant/après, non rétroactives) : frais 1 % arrondi supérieur,
minimum 2 000, maximum 200 000, plafond journalier 300 000 FCFA, délai bénéficiaire 24 h : HYPOTHÈSES, aucune décision.

**Rapprochement** (lecture seule, dans l'instantané des commissions ; 6 contrôles ajoutés) : réservé du journal = demandes à fonds réservés ;
versé = retraits réussis ; frais ; écritures ↔ demandes ↔ états ; doublons de référence et émissions multiples ; relevé du prestataire simulé
(succès non confirmé, écart de montant, opération inconnue) ; avertissements : réserve ancienne, issue incertaine, émission orpheline, incident ouvert.
Procédure courte : suspendre (arrêt sûr) → investiguer (détail du retrait, journal, écritures) → compenser (résolution à quatre yeux) → reprendre.

## 3. Interfaces

WORKSHOP › Finance › « Retraits (simulation) » : liste, détail (décisions avec confirmation), incidents, paramètres et activation (sept rubriques conservées) ;
espace affilié › « Retraits » : disponible / réservé / en attente, bénéficiaire masqué, aperçu des frais et du montant reçu, confirmation, historique, annulation
avant approbation, état incertain sans incitation à rejouer. Pages sans données client ni d'un autre affilié (tests). Désactivées par défaut :
`NEVARYS_RETRAITS_SIMULATION` (affichage, refusé hors démonstration isolée) ET `ParametresRetrait.actif` (activation à quatre yeux).
