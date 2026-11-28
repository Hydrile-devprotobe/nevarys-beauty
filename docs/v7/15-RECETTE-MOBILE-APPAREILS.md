# Protocole de recette de l'application mobile sur appareils réels (Android et iOS)

**Statut : préparé, NON exécuté.** Aucun appareil Android ou iOS n'est disponible dans l'environnement de production du code.
Tant que ce protocole n'est pas déroulé avec preuves (captures, vidéos, journaux), aucun élément mobile n'est déclaré
« validé sur appareil réel » dans le registre : la colonne *tests sur appareil réel* reste « non exécuté ».

Aucun APK ni IPA n'est reconstruit ou publié ici. Les commandes de build ci-dessous sont à lancer par le propriétaire
(ou avec son autorisation écrite) sur son compte Expo/EAS.

## 1. Pré-requis

| Élément | Détail |
|---|---|
| Serveur | Serveur de **recette** BEAUTY en HTTPS (`NEVARYS_ENV=recette`), prestataire simulé ou clés **de test** Notch Pay. Aucun paiement réel. |
| Build | Profil EAS `recette` (`NEVARYS_PROFILE=recette`) : `EXPO_PUBLIC_API_URL=https://<hôte recette>/api`, `EXPO_PUBLIC_PAYMENT_HOSTS=<hôte recette>,pay.notchpay.co`. |
| Données | Jeu de recette : catalogue publié, zones Douala/Yaoundé avec quartiers, un coffret, une Box configurable à 2 options, une carte cadeau offerte, un compte client vérifié, une promotion à code (`DIX`). |
| Appareils minimum | Android 10 et Android 14+ (petit écran 5,5″ ≈ 360 dp et grand écran) ; iPhone SE (petit) et iPhone récent ; 1 tablette Android ou iPad. |
| Outils | `adb`, Android Studio Profiler / Perfetto, Xcode Instruments (Core Animation FPS), TalkBack, VoiceOver. |

Le build **ne doit pas** utiliser `EXPO_PUBLIC_RECETTE_WEB` (réservé aux navigateurs automatisés, refusé en production).

## 2. Matrice des parcours à exécuter (par plateforme)

Pour chaque ligne : résultat (OK / KO / non applicable), capture ou vidéo, version de l'OS, modèle d'appareil.

| # | Parcours | Points de contrôle propres à l'appareil réel |
|---|---|---|
| R01 | Lancement à froid, écran de lancement, présentation (4 pages) | Pas de flash blanc ; zones de sécurité (encoche, barre de gestes) ; durée de démarrage ≤ 3 s sur appareil d'entrée de gamme |
| R02 | Accueil, catalogue, recherche, filtres, tri, pagination | Défilement fluide, saisie clavier sans masquer le champ, feuille de filtres au geste |
| R03 | Fiche produit : galerie (balayage), variantes, favori, **partage natif** | Feuille de partage système ; haptique du favori (Android/iOS) |
| R04 | Panier : quantité, code promo, carte cadeau | Clavier, saisie masquée du code de carte, devis serveur |
| R05 | Commande invité : adresse, MTN MoMo, **page du prestataire en navigateur intégré**, retour dans l'app | Ouverture dans Custom Tabs / SFSafariViewController, retour au premier plan = statut relu |
| R06 | Paiement Orange Money (bac à sable) et refus / expiration | Panier restauré après échec ; message clair |
| R07 | Coupure réseau pendant l'envoi de la commande | Mode avion à l'envoi → « Vérifier la tentative » → **aucune seconde commande** (même clé d'idempotence) |
| R08 | Inscription → **code à 6 chiffres** (saisie automatique OTP) → connexion | Suggestion de code SMS/e-mail du clavier ; stockage du jeton dans Keychain / Keystore |
| R09 | Mot de passe oublié, changement de mot de passe, déconnexion des autres appareils | Un second appareil est bien déconnecté |
| R10 | Historique et détail de commande, suivi, **justificatif PDF → feuille de partage** | PDF lisible, enregistrement dans Fichiers / Drive |
| R11 | Annulation, retour/échange, demande de remboursement, avis | Un seul avis par article ; message d'explication si refus |
| R12 | Coffret → panier ; **Box** : configurateur (N exactement), abonnement manuel, suspension, reprise, résiliation | Aucun prélèvement automatique constaté |
| R13 | PRIVILÈGE : points, niveaux, récompense, historique ; parrainage (partage du lien) | Copie dans le presse-papiers (retour système) |
| R14 | Cartes cadeaux : ajout par code, solde, achat (paiement mixte au panier) | Carte à solde partiel + Mobile Money = total exact |
| R15 | Messagerie : nouveau message, réponse ; notifications internes | Compteurs de non-lus |
| R16 | Profil, adresses (CRUD, par défaut), confidentialité (consentement, export des données, **suppression du compte** avec code) | Partage de l'export ; compte réellement inaccessible après suppression |
| R17 | Préférences de notifications : **aucune permission demandée** tant que le push n'est pas activé | Vérifier dans les réglages système qu'aucune demande n'a eu lieu |
| R18 | **Liens profonds** : `nevarys://produit/<slug>`, `nevarys://commande/<ref>` (connecté / déconnecté), liens https de la boutique | Application fermée / en arrière-plan ; lien invalide ignoré |
| R19 | **Hors connexion** : bandeau, dernières données affichées, panier conservé | Lecture du catalogue sans réseau ; aucun succès fictif |
| R20 | **Version minimale** : forcer `NEVARYS_APP_VERSION_MIN` > version installée en recette | Écran « Mise à jour nécessaire » bloquant |
| R21 | Mise en arrière-plan / retour pendant un paiement en attente | Statut relu au retour (AppState) |

## 3. Accessibilité, mouvement et typographie

| # | Contrôle | Méthode |
|---|---|---|
| A01 | TalkBack / VoiceOver : tous les écrans se parcourent, boutons nommés, champs étiquetés, annonces (toast, erreurs, total) | Parcours R02, R04, R05, R08 au lecteur d'écran |
| A02 | Texte système à **200 %** : aucun texte coupé ni chevauchement, grille à 1 colonne, boutons atteignables | Réglage système, parcours R02–R05 |
| A03 | **Réduire les animations** : pas de fondu d'entrée, squelettes statiques, toasts sans glissement | Réglage système, vérifier R01, R02, R04 |
| A04 | Contraste et mode sombre : lisibilité des textes secondaires en plein soleil | Appareil à luminosité maximale |
| A05 | Cibles tactiles ≥ 44 pt | Inspection visuelle + outil d'accessibilité Android |
| A06 | Rotation paysage / tablette / multifenêtre | Android 14+, iPad |

## 4. Performance (mesures à consigner)

| # | Mesure | Seuil visé | Outil |
|---|---|---|---|
| P01 | Démarrage à froid → accueil interactif | ≤ 3 s (entrée de gamme), ≤ 1,5 s (récent) | `adb shell am start -W`, Instruments |
| P02 | Défilement du catalogue (60 produits) | ≥ 55 FPS moyen, 0 image figée > 100 ms | Perfetto (Android), Core Animation (iOS) |
| P03 | Ouverture de la fiche produit | ≤ 400 ms hors réseau (cache) | Chronomètre vidéo |
| P04 | Transitions de navigation | 60 FPS lorsque l'appareil le permet | Perfetto / Instruments |
| P05 | Mémoire après 10 min d'usage | Pas de croissance continue | Profiler |
| P06 | Taille de l'installation | Consigner (APK/AAB, IPA) | EAS |

Les mesures réalisées **dans l'environnement de production du code** (Chromium, export web) sont indicatives
(voir `docs/v7/16-RECETTE-MOBILE-CHROMIUM.md`) et ne remplacent pas P01–P06.

## 5. Sécurité à vérifier sur appareil

- Le jeton de connexion n'est lisible que dans Keychain / Keystore (pas dans les fichiers de l'application).
- Le code d'une carte cadeau n'est jamais écrit sur l'appareil (panier, journaux, cache).
- Aucune demande de PIN / code d'autorisation Mobile Money dans l'application.
- Une URL de paiement hors HTTPS, avec port ou hôte non approuvé n'est jamais ouverte (essai avec un serveur de recette modifié).
- Déconnexion : caches privés (commandes, favoris, messages) effacés ; reconnexion avec un autre compte sans fuite.
- Rétrogradation / suppression de l'application : aucun reliquat sensible.

## 6. Critères d'acceptation et preuves

- **Validé sur appareil réel** : parcours exécuté sur au moins 1 appareil Android **et** 1 iOS, sans défaut bloquant ni majeur,
  avec capture/vidéo archivée dans `docs/v7/recette-appareils/<date>-<appareil>/` et journal des écarts.
- Tout défaut est tracé (identifiant, parcours, appareil, gravité) et corrigé avec test de non-régression avant clôture.
- Les éléments dépendant d'une validation externe (prestataire Mobile Money réel, boutiques d'applications, push) restent
  « dépendance externe » dans la matrice tant que l'autorisation distincte du propriétaire n'est pas donnée.

## 7. Dépendances externes non activées

| Service | État | Condition d'activation |
|---|---|---|
| Notifications push (FCM/APNs) | Préparé (`src/push.ts`, `POST /api/devices`), **désactivé** (`EXPO_PUBLIC_PUSH_ENABLED` ≠ 1) | Autorisation distincte + prestataire choisi (voir `docs/v7/11-COMPARATIF-PRESTATAIRES.md`) |
| SMTP transactionnel | Préparé, non activé | Autorisation distincte ; sans lui le code OTP part par la file d'envoi locale uniquement |
| Paiement Mobile Money réel | Simulé / bac à sable | Contrat Notch Pay confirmé ; jamais de remboursement automatique sans confirmation contractuelle |
| Liens universels (https) | Schéma `nevarys://` actif ; association de domaine (`assetlinks.json`, `apple-app-site-association`) à publier par le propriétaire | Autorisation de déploiement du site |
