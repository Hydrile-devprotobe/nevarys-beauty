# Réconciliation du registre (bilan n° 3, § 2)

Généré par `scripts/v7/matrice.py` à partir de `inventaire-344.csv`. **280 / 344 éléments « complet testé »** ; 64 restent à finaliser (aucun n'est compté comme terminé).

## Éléments à revérifier parmi les « complet testé »

Aucun : toutes les références de test citées existent dans le dépôt.

## Éléments non terminés, par domaine (aucun double comptage : chaque identifiant n'apparaît qu'une fois)

### D01 (6)
- B008 Inscription — **partiel** : web complet et testé ; remise réelle du code par e-mail non prouvée : SMTP transactionnel 
- B009 Mot de passe oublié — **partiel** : web complet et testé ; remise réelle du code par e-mail non prouvée : SMTP transactionnel 
- B010 Vérification OTP — **partiel** : web complet et testé ; remise réelle du code par e-mail non prouvée : SMTP transactionnel 
- B011 Réinitialisation mot de passe — **partiel** : web complet et testé ; remise réelle du code par e-mail non prouvée : SMTP transactionnel 
- B012 Inscription réussie — **partiel** : web complet et testé ; remise réelle du code par e-mail non prouvée : SMTP transactionnel 
- B086 Suppression compte — **partiel** : web complet et testé ; remise réelle du code par e-mail non prouvée : SMTP transactionnel 

### D04 (1)
- B030 Assistant IA — **bloqué** : architecture (assistant/fournisseurs.py, contexte catalogue sans donnée personnelle) et pa

### D05 (1)
- W099 Renouvellements — **partiel** : liste des échéances et relance fonctionnelles ; le rappel par e-mail dépend du SMTP (non a

### D13 (1)
- W167 Configuration e-mails — **partiel** : page /reglages/emails/ (lecture seule, aucun secret) + diagnostic hors ligne + commande ne

### D15 (1)
- B053 Mode livraison — **partiel** : D15 : retrait en point configurable mais désactivé tant qu'aucun point réel n'est validé ;

### D17 (1)
- B071 Facture ou justificatif — **partiel** : justificatif de commande PDF PROVISOIRE disponible (client et WORKSHOP) ; facture fiscale 

### D18 (8)
- B002 Onboarding découverte — **absent**
- B003 Onboarding achat en confiance — **absent**
- B004 Onboarding fidélité — **absent**
- M001 Autorisation push — **bloqué** : service de push et consentement non définis
- M002 Paramètres push — **bloqué**
- M003 Mise à jour disponible — **absent** : mécanisme de version à définir
- M004 Mise à jour obligatoire — **absent**
- M010 Deep link — **absent**

### indépendant (45)
- B001 Splash screen — **non testé** : expo-splash-screen ; non vérifié sur appareil
- B016 Collections — **partiel** : pas d'index public des collections
- B063 Paiement annulé — **partiel** : état modélisé ; libellé client dédié à vérifier
- B065 Reçu paiement — **partiel** : pas de page ni PDF de reçu
- B120 Erreur serveur — **non testé** : gabarit relu, jamais provoqué en audit
- W005 Récupération accès — **partiel** : mot de passe oublié : procédure hors écran
- W006 Session expirée — **non testé** : comportement Django ; message dédié à vérifier
- W012 Alertes — **partiel** : paiements à vérifier, SAV ouverts, stock bas absents
- W013 Activités récentes — **absent** : AuditEvent existe ; lecture filtrée par rôle
- W019 Catégories — **partiel** : écran Catalogue dédié absent (décision de structure)
- W050 En préparation — **partiel** : fusionnée avec « à préparer »
- W053 Suivi livraisons — **partiel** : pas de suivi de livraison détaillé
- W054 Livrées — **partiel** : regroupée avec les expédiées
- W056 Préparations bloquées — **partiel** : statut géré ; file dédiée absente
- W104 Dashboard financier — **partiel** : pas de tableau de bord financier dédié
- W106 Transactions — **partiel** : pas de liste de toutes les tentatives
- W107 Détail transaction — **partiel** : pas de page de transaction dédiée
- W113 Détail versement — **absent** : modèle Versement existe
- W114 Remboursements — **partiel** : visibles par commande seulement
- W116 Historique financier — **partiel**
- W117 Dashboard SAV support — **absent**
- W155 Permissions — **partiel** : rôles figés dans accounts/roles.py ; lecture
- W160 Paramètres MFA — **partiel** : pas de paramétrage
- W170 Sécurité — **partiel**
- W171 Profil professionnel — **partiel** : pas de profil modifiable
- W179 Erreur serveur — **non testé**
- M005 Chargement application — **non testé** : web émulé ; appareil réel non testé
- M006 Synchronisation — **partiel** : pas de synchronisation automatique
- M007 Hors connexion — **partiel** : pas de détection réseau native
- M008 Reconnexion — **partiel**
- M009 Retour navigateur paiement — **non testé** : relecture serveur testée en unitaire ; appareil non testé
- M011 Partage produit — **absent** : partage natif d'un lien public
- M012 Paramètres application — **absent**
- T003 Navigation inférieure — **non testé** : web émulé
- T006 Recherche globale — **partiel** : BEAUTY seulement ; WORKSHOP absent
- T008 Panneau latéral — **absent**
- T009 Bottom sheet — **absent**
- T010 Toast — **partiel** : messages en haut de page, pas de toast
- T013 Skeleton — **absent** : style présent, aucun usage ; erratum V6
- T014 Chargement — **partiel** : aria-busy sur envoi (V6) ; spinner présent ; squelette : voir T013
- T019 Infobulle — **absent**
- T020 Sélecteur dates — **partiel**
- T025 Formulaire multi-étapes — **partiel** : une seule page à blocs numérotés
- T029 Sélecteur période — **partiel** : dates seules, pas de préréglages
- T030 Transition pages — **partiel** : entrées animées ; pas de transition de page

Contrôle d'unicité : 344 identifiants, 344 distincts.
