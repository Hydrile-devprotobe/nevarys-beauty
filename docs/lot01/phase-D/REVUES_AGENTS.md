# LOT 01 — Phase D — Revues indépendantes par agents (revues d'agents, PAS des audits humains)

Rapports sources (hors dépôt) : scratchpad/lot01/phaseD/D1_revue_securite_finance.txt, D2_revue_accessibilite_interactions.txt. Aucun lecteur d'écran, aucun appareil réel.

## D1 — sécurité et finance (moteur simulé)
| Constat | Statut | Résolution / report |
|---|---|---|
| B1 jetons prévisibles | corrigé | jetons CSPRNG du navigateur (32 car.) ; côté Django : CSPRNG + stockage haché (LOT 02) |
| B2 double validation inopérante | corrigé | deux approbateurs distincts requis, traitement refusé après la 1re |
| B3 solde non recontrôlé | corrigé | re-contrôle à l'approbation et au traitement ; blocage si remboursement après blocage |
| B4 remboursement non validé | corrigé | montant entier > 0 uniquement |
| B5 annulation d'une vente encaissée/livrée | corrigé | annulation en ligne limitée aux ventes non encaissées et non préparées ; vérification identique |
| I1 expiration/révocation | corrigé (expiration) ; révocation : le renouvellement invalide l'ancien lien |
| I2 séparation des tâches | corrigé en partie | validation non remplaçable, le confirmeur ne valide pas sa commission ; approuver puis traiter par la même personne : contrôle compensatoire à décider (LOT 05) |
| I3 idempotence globale | corrigé (retrait lié à l'affilié) ; clé de réservation : report serveur |
| I4 taux non figé / paramètres non bornés | corrigé | taux figé à la création de la commission ; bornes sur les paramètres |
| I5 affilié inconnu/suspendu | corrigé (inconnu, casse) ; règle pour affilié suspendu : à arbitrer (LOT 04) |
| I6 rapprochement par défaut | corrigé | résolution inconnue refusée, retrait reste « à vérifier » |
| I7 deux onglets | atténué | relecture avant écriture sensible ; verrous réels : LOT 02/03 |
| I8 plafond contournable | atténué | compte aussi les ventes confirmées non livrées ; seuils réels : LOT 02 |
| I10 frais négatifs, double encaissement | corrigé |
| Mineurs (samedi 19 h, drapeau ajuste, auto-approbation sans champ, uid fourni par l'appelant, longueurs) | reportés : exigences serveur (identité issue de la session) |
Tests : tests/securite.js (19 vérifications), parcours.js inchangé (131).

## D2 — accessibilité et interactions
| Constat | Statut |
|---|---|
| B1 feuille orpheline après Retour | corrigé (fermeture sur hashchange) |
| B2 barre B illisible | corrigé (CSS) — la comparaison de la forme B n'est plus biaisée par ce défaut |
| I1 lien d'évitement / focus h1 initial | corrigé |
| I2 re-rendu qui perd focus/saisies | corrigé (focus restitué ; saisies gardées pour le simulateur) |
| I3 sélecteur de rôle | annonce ajoutée, double rendu supprimé ; changement à la saisie conservé car banc d'essai hors produit (reporté) |
| I4 radios | corrigé |
| I5 erreur derrière la feuille | corrigé |
| I6 saisies perdues (retrait, produit), paramètres « abc » | corrigé pour retrait, produit, paramètres ; autres formulaires admin : reporté |
| I7 erreurs périmées | corrigé |
| I8 étiquette dans le nom | corrigé |
| M9 route inconnue | corrigé |
| M2–M8, M10 | reportés (toast, titre C1, focus du tiroir Rubriques, confirmation de fermeture, contraste forcé, journal sous la barre) : à traiter si les tests humains les confirment |
Tests : tests/interactions.js (16 vérifications).
