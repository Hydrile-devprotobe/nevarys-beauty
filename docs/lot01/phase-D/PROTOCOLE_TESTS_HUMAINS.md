# NÉVARYS BEAUTY — LOT 01 — Phase D — Protocole de tests humains (prêt à exécuter ; fichier de travail interne)

Statut : **aucun test humain n'a été réalisé**. Aucun participant n'a été inventé ni simulé. Ce protocole prépare l'exécution ; la validation humaine est **en attente**. Les mesures automatisées (`tests/*.js`) ne sont jamais présentées comme des mesures de participants.

## 1. Objectifs
1. Comparer, à tâches et données identiques, les accueils C1–C4 et les formulaires A (intégré), B (barre persistante + feuille), C (écran dédié). Aucun vainqueur n'est désigné d'avance.
2. Vérifier la compréhension de la réservation sans paiement, la confiance, la récupération du suivi.
3. Vérifier les tâches des agents, gestionnaires et affiliés (création produit, rappel, confirmation, attribution, lecture des soldes, retrait d'argent).

## 2. Participants (recrutement avec consentement éclairé)
| Profil | Effectif d'exploration | Critères de variété |
|---|---|---|
| Clients camerounais | 5 à 8 par tour ; **au moins 20 au total pour interpréter un temps** | Douala/Yaoundé, femmes/hommes, 18–24/25–34/35–49/50+, première expérience d'achat en ligne ou habitués, WhatsApp, Android d'entrée de gamme |
| Agents commerciaux / centre d'appels | 5 à 8 | débutants et expérimentés |
| Gestionnaires (catalogue, finance) | 5 à 8 | petite et grande équipe |
| Affiliés | 5 à 8 | débutants et vendeurs actifs |
Un petit échantillon donne des résultats **qualitatifs** : ne pas extrapoler en pourcentages. Rapporter les effectifs et les résultats bruts anonymisés (P01…). Si aucun participant n'est disponible : exécuter les tests techniques, conserver ce protocole, déclarer la validation humaine en attente.

## 3. Matériel et environnement
- Prototype servi localement (`docs/lot01/phase-D/prototype/`), données fictives. Un téléphone Android d'entrée de gamme (Chrome) et, si possible, forfait réel lent (3G/4G) ; relever modèle, version, opérateur, débit. Au moins un essai avec TalkBack et un avec clavier externe.
- Outil de mesure intégré : le bas de la page BEAUTY affiche « Mesure du parcours » (durée, clics, touches, défilements, erreurs) depuis l'ouverture de la page jusqu'à la confirmation. Le chronométrage de l'observateur prime ; l'outil sert de recoupement. Les données de la page sont locales (aucun envoi).
- Remise à zéro entre participants : simulateur → « Réinitialiser les données ». Chaque participant démarre d'un **lien produit** (BEAUTY) ou de l'accueil (tâche 7).

## 4. Plan de rotation (limiter l'apprentissage)
- **Formulaires** : plan intra-sujet à 3 conditions, ordre par carré latin (ABC, BCA, CAB, puis ACB, CBA, BAC), produit et données identiques ; une pause de 2 minutes entre conditions. Alternative si la fatigue est trop forte : un formulaire par participant (inter-sujet) ; à décider avec le propriétaire avant les tests.
- **Accueils** : chaque participant voit deux accueils au plus ; couples tournants (C1-C2, C3-C4, C2-C4, C1-C3…).
- Données de saisie fournies sur une fiche (prénom, nom, numéro, quartier fictifs) pour que la dactylographie ne biaise pas la comparaison.

## 5. Scénarios neutres (consigne lue telle quelle ; aucun indice sur l'interface)
**Client (BEAUTY)**
1. « Vous avez reçu ce lien d'une amie pour un parfum. Faites en sorte de l'avoir. » (lien produit ; formulaire A, B ou C selon le tour)
2. « Que s'est-il passé ? Que doit-il se passer ensuite ? » (compréhension de la confirmation)
3. « Retrouvez l'état de votre demande demain. » (suivi / lien privé)
4. « Vous avez changé d'avis : annulez. » (appareil d'origine) puis : « Vous utilisez le téléphone d'un proche : annulez. » (autre appareil → vérification ; simulateur « autre appareil »)
5. « Vous avez perdu le lien. Retrouvez votre demande. »
6. « Depuis l'accueil, trouvez un parfum et réservez-le. » (C1–C4)
**Agent** : rappeler une réservation, noter « sans réponse » puis « client joint », confirmer avec le client, passer une commande assistée reçue par téléphone, gérer un conflit (collègue sur la même fiche).
**Gestionnaire catalogue** : créer un produit en brouillon, le publier, modifier un stock en dessous du réservé (comprendre le refus).
**Gestionnaire finance** : valider une commission, approuver/refuser un retrait, rapprocher un retrait « À vérifier » (simulateur : statut inconnu).
**Affilié** : copier son lien, le partager sur WhatsApp (simulation), lire ses soldes, demander un retrait d'argent.

## 6. Mesures par tâche
Durée (chrono observateur, de l'ouverture du lien à la confirmation), réussite sans aide (oui/non), erreurs (champ, bouton, message ; **erreur critique** = action sensible réussie sans vérification, ou compréhension erronée d'un montant/état), clics et touches, défilements, abandon (étape), hésitations > 5 s (où), compréhension verbalisée (« réservé sans payer », « annulation depuis un autre appareil demande une vérification », « disponible / bloqué / versé »), confiance (échelle 1–5), commentaires bruts. Pour l'accessibilité : zoom 200 %, TalkBack, clavier.

## 7. Seuils pilotes proposés (à confirmer par le propriétaire AVANT les tests ; ce sont des seuils d'essai, pas des promesses)
- Médiane de réservation **< 60 s** (de l'ouverture du lien à la confirmation) ;
- **≥ 90 %** de réussite sans aide ;
- **zéro** erreur critique de sécurité ou de finance.
Rapporter médiane, 80e centile, effectifs et valeurs brutes ; ne rien conclure d'un effectif inférieur à 20 pour les temps.

## 8. Éthique et données
Consentement écrit ou enregistré ; participation volontaire, retrait possible ; aucune donnée réelle (nom, numéro Mobile Money) ; enregistrement écran/audio seulement avec consentement ; conservation limitée ; aucune transaction réelle ; code secret Mobile Money jamais demandé. Conformité à la loi 2024/017 à valider avec un juriste.

## 9. Gabarit de résultats (anonymisé)
`participant ; profil ; appareil ; réseau ; condition (accueil/formulaire) ; ordre ; tâche ; durée_s ; réussite ; aide ; erreurs ; erreur_critique ; clics ; défilements ; abandon ; confiance_1_5 ; compréhension_ok ; notes`

## 10. Restitution
Un rapport TXT unique : effectifs, résultats bruts par participant, synthèse des problèmes (gravité × fréquence), comparaison des variantes avec limites, décisions proposées. Le propriétaire décide.
