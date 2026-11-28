# Réconciliation du registre (bilan n° 3, § 2)

Généré par `scripts/v7/matrice.py` à partir de `inventaire-344.csv`. **315 / 344 éléments « complet testé »** ; 29 restent à finaliser (aucun n'est compté comme terminé).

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
- B002 Onboarding découverte — **non testé** : appareil réel non testé
- B003 Onboarding achat en confiance — **non testé** : appareil réel non testé
- B004 Onboarding fidélité — **non testé** : appareil réel non testé
- M001 Autorisation push — **bloqué** : service de push et consentement non définis
- M002 Paramètres push — **partiel** : préférences et enregistrement préparés ; AUCUN envoi ni permission tant que le push n'est 
- M003 Mise à jour disponible — **non testé** : UI réalisée et testée unitairement ; appareil réel non testé ; aucune fiche de store (publ
- M004 Mise à jour obligatoire — **non testé** : écran bloquant non exercé sur appareil
- M010 Deep link — **non testé** : liens universels : fichiers assetlinks/AASA à publier (déploiement non autorisé)

### indépendant (10)
- B001 Splash screen — **non testé** : écran de lancement animé (statique si animations réduites) ; appareil réel non testé (docs
- M005 Chargement application — **non testé** : appareil réel non testé
- M006 Synchronisation — **non testé** : appareil réel non testé
- M007 Hors connexion — **non testé** : mode avion sur appareil non testé
- M008 Reconnexion — **non testé** : appareil réel non testé
- M009 Retour navigateur paiement — **non testé** : Custom Tabs / SFSafariViewController non testés
- M011 Partage produit — **non testé** : feuille de partage native non testée
- M012 Paramètres application — **non testé** : appareil réel non testé
- T003 Navigation inférieure — **non testé** : web émulé
- T025 Formulaire multi-étapes — **partiel** : une seule page à blocs numérotés

Contrôle d'unicité : 344 identifiants, 344 distincts.
