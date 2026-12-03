# NÉVARYS BEAUTY — LOT 01 — PHASE B — Parcours PP1 à PP9 (fichier de travail interne)

Statut : conception basse fidélité, **aucun code applicatif**. Écrans : `wireframes/*.html` (identifiants B…, C…, W…, F…, E…, A…).
Données, montants, horaires et numéros : **fictifs** (le numéro WhatsApp est un exemple non opérationnel). Paramètres pilotes (4 h, 3 réservations actives par numéro, rappel visé 30 min) : **configurables et à tester**.
Décisions de référence : DEC-201 à DEC-239 (`docs/production/DECISIONS.txt`). Sources et limites : `docs/lot01/phase-A/`.

## 0. Principes transversaux

1. **Un seul moteur** (Django/PostgreSQL) ; quatre expériences : BEAUTY, WORKSHOP, ÉQUIPE (dans WORKSHOP selon permissions), AFFILIÉS.
2. **Six axes d'état indépendants** (option A7 + livraison séparée ; noms à valider) :
   - Réservation : `reçue → rappelée → confirmée` ou `annulée` / `expirée` (+ `convertie en commande`).
   - Commande : `confirmée → en préparation` ou `annulée`.
   - Livraison : `préparée → remise au livreur → livrée` ou `échec de livraison` (retour du stock ; effet sur la commission : cas C-10).
   - Encaissement : `non encaissé → en attente → encaissé` ou `échoué` / `remboursé`.
   - Commission : `en attente → disponible → bloquée pour retrait → versée` ou `annulée` / `ajustée`.
   - Retrait : `demandé → approuvé → en traitement → confirmé` ou `échoué` / `à vérifier` / `refusé`.
3. **Origine d'entrée ≠ attribution** (corrige l'incohérence relevée par la revue) :
   - Origine d'entrée (immuable) : **Direct** (le client réserve seul, sans lien d'affilié), **Téléphone** (le client appelle, l'agent saisit), **WhatsApp** (le client écrit, l'agent saisit), **Affilié** (le client réserve via le lien personnel d'un affilié).
   - Attribution : aucune, ou un affilié (automatique pour l'origine « Affilié » ; **manuelle, motivée, journalisée** pour Téléphone/WhatsApp). L'affilié ne saisit aucune donnée client.
   - La saisie assistée par un agent est un attribut séparé : elle ne remplace ni l'origine d'entrée ni l'attribution.
4. **Langage public sans terme interne** : Reçue, Confirmée, En préparation, En livraison, Livrée, Annulée, Expirée.
5. **Jamais de succès présumé** : un statut inconnu d'un prestataire devient « À vérifier ».
6. **Aucun PIN Mobile Money** demandé ni stocké. Aucun envoi automatique via `wa.me` (l'utilisateur appuie sur Envoyer).
7. **Prix en FCFA** (code ISO XAF) ; livraison et total transparents : *les frais de livraison ne sont pas inventés* (confirmés lors de l'appel tant qu'aucun tarif n'est validé).
8. Mobile-first : 320, 360, 390, 430 px ; tablette 768 px ; bureau 1024 px et plus. Cibles 44 à 48 px.

## 1. PP1 — Réservation directe depuis un lien produit (client, BEAUTY)

Écrans : B01 (mobile), B02 (bureau), B03 (erreurs), B04 (ville hors liste), B05 (hors horaires), B06 (stock), B07 (3 réservations actives), B08 (envoi / perte de connexion / double soumission). Accueils : C1, C2, C3.
- **Déclencheur** : lien direct (WhatsApp, affilié, recherche) vers la fiche produit.
- **Étapes** : (1) voir la fiche ; (2) choisir le format ; (3) la quantité ; (4) prénom, nom, téléphone ; (5) ville ; (6) quartier (saisie assistée) ; (7) « Confirmer ma réservation » ; (8) confirmation immédiate (B09).
- **Champs** : 5 saisies + format et quantité (1 à 2 touches) ; **sans** compte, e-mail, opérateur, panier ni paiement.
- **Règles** : validation à la soumission avec résumé d'erreurs et message près du champ ; téléphone validé après saisie complète ; saisies conservées ; bouton désactivé seulement pendant l'envoi ; idempotence serveur contre la double soumission.
- **Cas limites** : stock limité ou indisponible (B06) ; ville hors liste sans promesse de livraison (B04) ; quartier absent accepté et vérifié par téléphone ; limite de 3 réservations actives par numéro (B07) ; hors horaires (B05) ; perte de connexion (B08) ; format de téléphone invalide (B03).
- **Mesure du banc d'essai** (wireframe B01, fenêtre 844 px, photo 16/9) : premier champ à ~835 px du haut de l'écran, bouton « Réserver » à ~1 490 px : le formulaire complet ne tient pas sur un écran. Alternatives à comparer en phase C/D : bouton collant « Réserver » ouvrant une feuille du bas ; formulaire avant la description ; photo réduite. *Hypothèse HB-01.*
- **Mesure à faire (jamais présumée)** : temps de la fiche à la confirmation (< 60 s visé), clics, écrans, réussite, erreurs, abandons, compréhension. *Hypothèse non vérifiée.*

## 2. PP2 — Confirmation et suivi sécurisé (client)

Écrans : B09 (confirmation), B10 (suivi), B11 (lien perdu), B12 (annulation), B13 (expirée).
- **Confirmation autosuffisante** : référence copiable, ce qui se passe ensuite et quand, récapitulatif, contact direct, lien privé, avertissement de confidentialité.
- **Lien privé** : non prédictible, révocable, expirant, sans donnée personnelle dans l'URL, copiable et partageable volontairement ; page non indexée, sans fuite par référent ni journal d'accès.
- **Récupération** : référence + téléphone → réponse identique que la référence existe ou non ; le centre d'appels communique un nouveau lien (ancien révoqué) ; pas de SMS promis.
- **Annulation** : confirmation en deux temps, motif facultatif côté client.
- **Expiration** : message expliquant ce qui s'est passé, ce que deviennent les données, comment réserver à nouveau.

## 3. PP3 — Rappel et confirmation par le centre d'appels (ÉQUIPE)

Écrans : E01 (file de rappels), E02 (fiche), E03 (annulation motivée), E06 (conflits).
- File **triée par échéance** ; pour chaque réservation : appeler (`tel:`), WhatsApp (lien direct, jamais « envoyé »), ouvrir.
- Fiche : note d'appel ; événements enregistrés (joint, injoignable, rappel demandé, WhatsApp ouvert) ; confirmer ; annuler avec motif obligatoire (liste courte) ; créer la commande assistée.
- **Permissions** : agent commercial / centre d'appels ; administrateurs. Données personnelles visibles seulement pour ces rôles.
- **Cas limites** : accès concurrent (verrou souple expirant, reprise journalisée) ; stock insuffisant à la confirmation (une seule confirmation gagne) ; client injoignable après N tentatives (N à définir).

## 4. PP4 — Commande assistée (ÉQUIPE)

Écrans : E04, E05, E07.
- Pré-remplie depuis la réservation ; origine = téléphone (ou WhatsApp) ; **attribution affilié conservée** ; vérification de la livraison ; transmission à la préparation ; suivi de livraison (remise, tentative, livrée, échec).
- Paiement : Mobile Money en ligne ; paiement à la livraison visible mais **désactivé** (architecture prévue).
- Frais de livraison saisis par l'agent selon la zone ; **non inventés**.

## 5. PP5 — Partage affilié (AFFILIÉS)

Écrans : A01, A02, A03.
- Lien personnel copiable ; partage d'un produit avec un message générique **sans donnée personnelle** ; ouverture de WhatsApp avec texte prérempli (l'affilié appuie sur Envoyer).
- L'attribution est conservée côté serveur ; l'affilié voit ses ventes par **référence** (jamais nom ni téléphone du client).

## 6. PP6 — Commissions et retraits (AFFILIÉS, FINANCE)

Écrans : A03, A04, A05, A06, F01, F02.
- **Disponibilité d'une commission** : vente encaissée **et** livraison confirmée **et** validation commerciale **et** conditions de disponibilité satisfaites (délai non fixé). Base nette hors livraison après remises et remboursements. Taux, seuils et délais **non fixés** (exemples).
- Aucune commission disponible sur une réservation non payée.
- Retrait : demande (montant, opérateur MTN ou Orange Money, numéro) → **approbation par une autre personne** (demandeur ≠ approbateur) → traitement → confirmé / échoué / à vérifier ; option de double validation selon le risque, sans seuil imposé.
- Montant demandé « bloqué pour retrait » immédiatement (anti double demande) ; un retrait « à vérifier » bloque une nouvelle tentative pour la même demande (anti double versement) ; rapprochement avec le relevé du prestataire.
- Parrainage historique en points et affiliation par commissions : **un seul mécanisme par vente attribuée** (priorité à l'affiliation, DEC-233) ; cas de conflit et attribution manuelle auditée : règles à valider au LOT 04.

## 6bis. Écrans d'administration ajoutés après la revue

- W08 *Affiliés (administration)* : vendeurs, inscriptions à valider, **validation des commissions**, attribution manuelle. - W09 *Équipe* : membres, rôles, journal de sécurité. - F03 *Rapprochement* des retraits « À vérifier ». - W07 *Ajouter un produit*. - A00 *Connexion et inscription d'un affilié*.
- **Séparation des fonctions** (option, sans seuil) : approbateur du retrait ≠ demandeur ≠ agent ayant saisi la vente ≠ validateur de la commission ; rapprochement par un rôle distinct de l'approbation.

## 7. PP7 — Gestion rapide produit, stock et prix (WORKSHOP)

Écrans : W01, W02, W03, W04, W07.
- Six actions rapides sur l'Accueil : ajouter un produit ; modifier prix/stock ; consulter les réservations ; confirmer une commande ; consulter les encaissements ; traiter les retraits.
- L'action « prix » est liée à la permission de prix ; une action non autorisée n'est pas affichée ; l'adresse tapée à la main répond « Accès refusé » (W06).

## 8. PP8 — Réservations hors heures d'ouverture et expiration

Écrans : B05, B13, W05, E01.
- Horaires **structurés**, fuseau Africa/Douala, jours fermés.
- **Option retenue pour la maquette (à valider)** : le décompte de détention commence à l'ouverture suivante. Alternative : détention prolongée jusqu'au rappel, plafonnée. Risque : stock immobilisé la nuit, atténué par le plafond par numéro et la libération à l'expiration.
- À l'ouverture, les réservations de la nuit sont en tête de file avec échéance recalculée.

## 9. PP9 — États d'erreur et récupération

Écrans : B03 à B08, B13, B15, W06, A08.
- Perte de connexion, double soumission, stock épuisé, 3 réservations actives, produit indisponible, page introuvable, accès refusé, état vide, échec de chargement.
- Règle : langage simple, sans blâme ni jargon ni code technique, issue utile (réessayer, appeler, réserver à nouveau).

## 10. Navigation et comportement par largeur (contrôlé sur les wireframes, pas sur le produit final)

| Largeur | BEAUTY | WORKSHOP / ÉQUIPE | AFFILIÉS |
|---|---|---|---|
| 320 à 430 px | une colonne ; formulaire d'un seul bloc ; en-tête minimal | barre inférieure personnalisée par rôle (3 tâches + « Plus » = les 7 rubriques) | barre inférieure 4 entrées |
| 768 px | deux colonnes sur la fiche (photo / formulaire) | navigation latérale repliable | une colonne élargie |
| 1024 px et plus | deux colonnes ; grille 4 produits | navigation latérale permanente | idem |

## 11. Matrice écrans × rôles (DEC-206 ; contrôle serveur)

| Écran | Client | Agent centre d'appels | Catalogue/stock | Logistique | Financier | Admin | Admin général | Affilié | Consultation seule |
|---|---|---|---|---|---|---|---|---|---|
| B01–B13 (public, via lien privé) | oui | — | — | — | — | — | — | — | — |
| W01 Accueil | — | oui (ses indicateurs) | oui | oui | oui | oui | oui | non | lecture |
| W04 prix/stock | — | non | stock ; prix si permission | non | non | oui | oui | non | lecture |
| W05 paramètres réservation | — | non | non | non | non | oui | oui | non | lecture |
| E01–E04 | — | oui | non | non | non | oui | oui | non | lecture |
| E05 livraison | — | oui | non | oui | non | oui | oui | non | lecture |
| F01 approbation retrait | — | non | non | non | oui (≠ demandeur) | oui (≠ demandeur) | oui (≠ demandeur) | non | lecture |
| F02 encaissements | — | non | non | non | oui | oui | oui | non | lecture |
| W07 ajouter un produit | — | non | oui | non | non | oui | oui | non | lecture |
| W08 affiliés / valider commissions | — | non | non | non | oui | oui | oui | non | lecture |
| W09 équipe (membres, rôles, journal) | — | non | non | non | non | non | oui | non | lecture (journal : rôles autorisés) |
| F03 rapprochement des retraits | — | non | non | non | oui (rôle distinct de l'approbateur) | oui | oui | non | lecture |
| A00–A08 | — | non | non | non | non | non | non | oui (SES données) | non |

« lecture » = consultation seule (permission séparée). Cumul de rôles possible si autorisé ; contrôle systématiquement côté serveur.

## 11bis. Correspondance des états internes vers les états publics (suivi client, B10)

| Réservation | Commande | Livraison | État public |
|---|---|---|---|
| reçue ou rappelée | — | — | Reçue |
| confirmée | — ou confirmée | — | Confirmée |
| convertie | en préparation | préparée | En préparation |
| convertie | en préparation | remise au livreur | En livraison |
| convertie | — | livrée | Livrée |
| annulée (client ou agent) | — | — | Annulée |
| expirée | — | — | Expirée |
| (échec de livraison) | — | échec | En livraison (message : « nous vous contactons ») |

Aucun détail interne (états de paiement, montants incohérents, identifiants) n'est montré au client. **Glossaire des identifiants** : référence client `RSV-xxxx-xx` (non secrète, lisible) ; lien privé = jeton long non prédictible (secret) ; identifiants internes (commande, vente, retrait, affilié) : **opaques** dans les adresses et les écrans publics ou d'affilié (les exemples `NV-0042`, `R-0412`, `A-017` ne sont que des exemples de maquette ; la forme réelle est à spécifier en phase E).

## 11ter. Sécurité et fraude : exigences issues de la revue indépendante (à spécifier en phase E ; aucune n'est implémentée)

- Accaparement de stock : plafond par numéro **et** par appareil/IP, plafond global de stock réservable par produit, quantité maximale, limitation du débit ; le stock exact n'est pas affiché (« stock limité »).
- Lien privé : permet de **voir et d'annuler** ; avertissement de partage en conséquence ; annulation avec confirmation en deux temps et, en option, contrôle des 4 derniers chiffres du téléphone ; en-têtes anti-fuite (non indexé, référent restreint), jeton masqué dans les journaux, changement d'adresse après le premier accès (option).
- Récupération : rappel uniquement au numéro enregistré, script d'identification, journal, limitation du débit.
- Affiliation : règles anti auto-attribution (même numéro, appareil ou adresse), délai de disponibilité, rapport des attributions manuelles, double validation en option.
- Retraits : changement de numéro protégé (réauthentification, notification, délai de carence) ; « échoué » seulement sur échec final confirmé ; clé d'idempotence ; commission déjà versée puis annulée : report sur les retraits futurs (à définir).
- Concurrence des agents : verrou souple expirant, reprise après délai avec notification et journal.
- Authentification affilié : connexion, inscription avec validation, second facteur en option ; contrôle d'objet côté serveur.

## 11quater. Cas limites : traitement dans la maquette ou renvoi

| Cas | Traitement |
|---|---|
| C-01 doublon (même produit, autre numéro) | motif « Doublon » (E03) ; détection à spécifier |
| C-02 numéro déjà utilisé par un affilié | alerte à spécifier (phase E) |
| C-03 client annule pendant la confirmation | une seule transition gagne ; message (E03) |
| C-04 expiration au moment de la confirmation | règle déterministe à spécifier (refus ou prolongation) |
| C-05 stock modifié sous le réservé | refusé (W04) |
| C-06 prix modifié | prix verrouillé à la réservation (E02, E04) |
| C-07 liste d'attente | **retirée de la V1** |
| C-08 produit désactivé / variante indisponible | B06 (partiel) ; à spécifier |
| C-09 horaires modifiés / jours fériés | recalcul à spécifier (phase E) |
| C-10 échec de livraison | retour du stock, effet sur la commission : à spécifier |
| C-11 paiement partiel ou hors délai | à spécifier (LOT 06) |
| C-12 plusieurs affiliés successifs | règle au LOT 04 |
| C-13 affilié suspendu | W08 : suspension, jamais de suppression ; sort des commissions à définir |
| C-14 deux demandes de retrait simultanées | montant bloqué immédiatement (A05) |
| C-15 numéro client erroné | correction par le centre d'appels, journalisée |
| C-16 fuseau | heure de Douala affichée systématiquement |
| C-17 perte de connexion de l'agent | verrou expirant, actions idempotentes |
| C-18 consultation seule | écrans d'action sans boutons : à maquetter en phase C |
| C-19 compte à rebours accessible | à spécifier (annonce, pas de minuterie visuelle seule) |

## 12. Hypothèses ouvertes de la phase B (à tester, jamais présentées comme acquises)

- HB-01 La fiche avec formulaire se remplit en moins de 60 s sur Android d'entrée de gamme ; la hauteur de la photo repousse le formulaire sous la ligne de flottaison sur mobile : à tester (profondeur de défilement).
- HB-02 « Autre ville » et quartier libre ne dégradent pas le taux de réussite des rappels.
- HB-03 Un compte à rebours de détention commençant à l'ouverture suffit à éviter l'expiration injuste sans immobiliser trop de stock.
- HB-04 L'absence d'e-mail est compensée par la confirmation autosuffisante et le contact direct.
- HB-05 Les agents comprennent la distinction origine / attribution.
- HB-06 Les noms d'états financiers (en attente, disponible, bloquée pour retrait, versée, à vérifier) sont compris par les affiliés.
- HB-07 Les 16 sections « quotidiennes » de la matrice WORKSHOP sont les bonnes (aucune donnée d'usage).

## 13. Décisions restantes (à soumettre)

- DR-1 Choix de l'accueil parmi C1, C2, C3 (phase C ou après tests).
- DR-2 Option hors horaires : décompte à l'ouverture (retenue ici) ou détention prolongée.
- DR-3 Nombre de tentatives avant « injoignable » et durée de conservation des données d'une réservation expirée (avis juridique).
- DR-4 Récupération du lien : centre d'appels (retenue) ou, plus tard, code SMS.
- DR-5 Double validation des retraits : critères de déclenchement (aucun seuil proposé).
- DR-6 Règles d'attribution entre deux affiliés et d'attribution manuelle (LOT 04).
- DR-7 Libellé monétaire : « FCFA » (usage local) ou « XAF » (code ISO).
- DR-8 Libellés : « Réserver » (client) et « Confirmer avec le client » (agent) ; « Retrait d'argent » (et non « retrait ») ; rubrique « Équipe » précisée par « membres, rôles, journal ».
- DR-9 Contrôle des 4 derniers chiffres du téléphone pour annuler via le lien (option) ; modalités du contrôle d'identité à la récupération.
- DR-10 Forme du formulaire sur mobile : bloc sur la fiche (maquetté) ou bouton collant + feuille du bas (à comparer).
