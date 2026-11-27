# NÉVARYS BEAUTY — voies de test et fiches des stores

Préparation des comptes, des builds et des fiches. Builds commerciaux signés, recette marchande et soumission sont des actions de mise en service : elles se font avec les comptes NÉVARYS, à la demande du propriétaire. L'installation de l'APK de démonstration et l'export du bundle iOS sont acquis.

## 1. Comptes et identifiants

| Élément | À créer | Remarque |
|---|---|---|
| Apple Developer Program | Compte **Organisation** au nom de NÉVARYS (numéro D-U-N-S), équipe et Team ID | 99 USD par an |
| Google Play Console | Compte **Organisation** au nom de NÉVARYS | Évite l'obligation de test fermé de 14 jours avec 12 testeurs imposée aux comptes personnels |
| Expo / EAS | Organisation NÉVARYS, projet `nevarys-beauty` : `EXPO_OWNER`, `EAS_PROJECT_ID` | Membres nominatifs, authentification à deux facteurs |
| Identifiant de production | Par exemple `cm.nevarys.beauty` : `EXPO_PUBLIC_APP_ID` | Fiche App Store Connect et application Play Console |
| Identifiant de recette | `<identifiant>.recette` (ajouté par le profil `recette`) | Seconde fiche, interne seulement (TestFlight interne, test interne Play), nommée « Névarys Beauty » |

## 2. Signature (EAS, à appliquer avec les comptes NÉVARYS)

Aucun certificat, keystore ni clé n'entre dans le dépôt. EAS les génère et les conserve, sous le compte de l'organisation.

```sh
npx eas-cli@latest login
npx eas-cli@latest credentials --platform ios
npx eas-cli@latest credentials --platform android
```

- **iOS** : certificat de distribution et profils de provisionnement générés par EAS pour l'équipe Apple de NÉVARYS, l'un pour l'identifiant de production, l'autre pour `.recette`. Une clé d'API App Store Connect, rôle « App Manager », est enregistrée dans EAS pour `eas submit`.
- **Android** : clé d'importation (*upload key*) générée et conservée par EAS ; **Play App Signing** activé, Google détenant la clé de signature d'application. Pour `eas submit`, un compte de service Google Cloud avec l'accès « Publier » est donné dans Play Console ; sa clé JSON est importée dans EAS, jamais dans le dépôt.
- **Sauvegarde** : `eas credentials` › *Download credentials* une fois, vers le coffre-fort de l'entreprise, avec le nom du responsable.

## 3. Voies de test

| Voie | Profil EAS | Build | Diffusion |
|---|---|---|---|
| Appareils enregistrés (ad hoc) | `recette` | APK Android, IPA ad hoc (`eas device:create` pour chaque iPhone) | lien EAS interne |
| TestFlight interne | `recette-store` | IPA « store » de l'app `.recette`, API de recette | jusqu'à 100 membres de l'équipe App Store Connect, sans revue |
| Test interne Google Play | `recette-store` | AAB de l'app `.recette`, API de recette | piste interne (jusqu'à 100 testeurs), sans revue |
| Pré-production | `production` | IPA et AAB de l'app officielle, API réelle | TestFlight interne puis piste de test fermé, avant la revue de production |

```sh
npx eas-cli@latest build --platform all --profile recette-store
npx eas-cli@latest submit --platform ios --profile recette-store --latest
npx eas-cli@latest submit --platform android --profile recette-store --latest
```

Pour l'application de recette Android, le premier AAB s'importe à la main dans Play Console (piste interne). Les suivants passent par `eas submit`.

## 4. Fiche de l'application

### Textes (français ; anglais préparé)

- **Nom** : NÉVARYS BEAUTY
- **Sous-titre (iOS, 30 caractères)** : Soins, parfums et vestiaire
- **Description courte (Play, 80 caractères)** : Cosmétiques, parfums et vestiaire livrés au Cameroun. Paiement Mobile Money.
- **Description longue** :

  > NÉVARYS BEAUTY réunit une sélection courte de soins, de parfums et de pièces de vestiaire. Choisissez votre article, votre ville et votre quartier : les frais et le délai de livraison s'affichent avant le paiement. Réglez par MTN MoMo ou Orange Money sur la page sécurisée du prestataire : l'application ne vous demande jamais votre code. Suivez ensuite votre commande sans créer de compte.
  >
  > Livraison dans les zones desservies au Cameroun. Prix en FCFA, taxes comprises.

- **Anglais (à faire relire)** : « NÉVARYS BEAUTY brings together a short selection of skincare, fragrance and wardrobe pieces. Choose your item, city and neighbourhood: delivery fees and timing are shown before payment. Pay with MTN MoMo or Orange Money on the provider's secure page; the app never asks for your PIN. Track your order without an account. »
- **Mots-clés (iOS, 100 caractères)** : cosmétiques,parfum,soins,beauté,Cameroun,Douala,Yaoundé,Mobile Money,MoMo,Orange Money
- **Catégorie** : Shopping (iOS) / Shopping (Play). **Âge** : 4+ / PEGI 3, sans contenu sensible.
- **URL** : assistance `https://<hôte BEAUTY>/aide/` ; confidentialité `EXPO_PUBLIC_PRIVACY_URL`.

### Confidentialité (Apple App Privacy, Google Data safety)

| Donnée | Collectée | Finalité | Liée à l'identité | Partagée |
|---|---|---|---|---|
| Nom, téléphone, e-mail, quartier et repère | oui, à la commande | exécution de la commande, livraison, reçu | oui | prestataire de paiement (téléphone, montant) et transporteur (livraison) |
| Historique d'achat | oui (dernière commande sur l'appareil, commandes sur le serveur) | suivi, SAV | oui | non |
| Identifiants publicitaires, localisation précise, contacts | **non** | — | — | — |

Chiffrement en transit (HTTPS) ; jeton de suivi dans le magasin sécurisé de l'appareil. Demande d'effacement : adresse SAV indiquée sur `/aide/`. Aucun suivi publicitaire. Le chiffrement non exempté est déclaré « non » : `usesNonExemptEncryption: false`.

### Notes pour la revue

- Les biens physiques sont payés hors achats intégrés, sur la page Mobile Money du prestataire (Apple 3.1.3(e), Google Play « Paiements »).
- Le paiement demande un portefeuille MTN MoMo ou Orange Money camerounais. Joindre une vidéo du parcours complet et, si la revue le demande, un accès à l'environnement de recette, où le prestataire simulé permet d'aller jusqu'à la confirmation sans débit.

## 5. Actifs graphiques

| Actif | Fichier | État |
|---|---|---|
| Icône iOS 1024 × 1024, opaque | [`assets/app-icon.png`](assets/app-icon.png) | prête |
| Icône adaptative Android (premier plan et monochrome, 1024 × 1024) | [`assets/android-foreground.png`](assets/android-foreground.png), [`assets/android-monochrome.png`](assets/android-monochrome.png) | prêtes, fond `#120A18` (charte Imperial Nocturne) |
| Icône Play 512 × 512 | à exporter depuis `app-icon.png` | à faire au moment de la fiche |
| Bannière Google Play 1024 × 500 | [`store/banniere-google-play-1024x500.png`](store/banniere-google-play-1024x500.png) | prête (logo d'origine, charte Prune & Or) |
| Captures | voir § 6 | **à faire avec le vrai catalogue** |

## 6. Captures à réaliser (vrai catalogue validé)

Conditions de prise de vue :

- build `production` ou `recette-store` pointé sur le catalogue réel ;
- aucune fiche ni visuel de démonstration (aucune étiquette « Démonstration » visible) ;
- coordonnées fictives mais plausibles ;
- heure de la barre d'état à 9:41 ;
- batterie pleine, réseau MTN ou Orange.

| # | Écran | Contenu |
|---|---|---|
| 1 | Accueil | ouverture de la collection en cours (campagne), sélection |
| 2 | Boutique | catégories Soins et Parfums, recherche |
| 3 | Fiche produit | visuel réel, prix en FCFA, variante, disponibilité |
| 4 | Panier | deux articles, sous-total |
| 5 | Livraison et paiement | ville, quartier desservi, frais et délai, choix MTN MoMo ou Orange Money |
| 6 | Suivi | « Paiement confirmé », « En préparation », information de livraison |

Formats :

- iPhone 6,9 pouces (1320 × 2868) et 6,5 pouces (1284 × 2778) ; iPad non requis (`supportsTablet: false`) ;
- Android téléphone 1080 × 1920 au moins, de 2 à 8 captures.

## 7. Soumission (mise en service)

1. Fiches complètes (§ 4 et § 5), questionnaires de confidentialité et de classification remplis.
2. Build `production` : `npx eas-cli@latest build --platform all --profile production`. Le profil refuse les URL d'exemple, l'absence d'identifiants et le mode web de recette.
3. TestFlight interne et piste interne Play avec l'équipe ; achat réel de petite somme sur chaque opérateur, au Cameroun.
4. `npx eas-cli@latest submit --platform ios --profile production` puis la revue Apple ; `npx eas-cli@latest submit --platform android --profile production` (piste interne en brouillon), puis promotion vers la production dans Play Console.
5. Territoire initial : Cameroun ; application gratuite.
