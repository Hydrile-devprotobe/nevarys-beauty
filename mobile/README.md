# NÉVARYS BEAUTY pour iOS et Android

Application React Native avec Expo SDK 57. Le lancement cible le Cameroun, avec prix entiers en XAF, parcours invité, livraison par zone et choix MTN MoMo ou Orange Money. Workshop est le portail d’équipe du socle Django. L’application mobile consomme son API et conserve localement le panier et le suivi de la dernière commande. Les deux clients utilisent les mêmes prix, stocks et commandes côté serveur.

## Essai local

L’[APK de démonstration](nevarys-beauty-demo-android.apk) est prévu pour un essai direct sur Android ARM64 ou un émulateur x86_64. Il contient le catalogue fictif et le parcours Mobile Money simulé, avec une signature de test. Pour reproduire ce binaire sur un autre poste, utiliser le profil Expo `preview`. La version Google Play est un AAB signé avec le compte de NÉVARYS.

Avec Node.js 22.13 ou supérieur, exécuter depuis ce dossier.

```sh
npm ci
npm run typecheck
npm run web
```

Pour le développement natif, `npm start` démarre Metro. Utiliser un appareil ou un émulateur avec une version compatible d’Expo Go, ou un build de développement de la même version d’Expo. Le profil `preview` permet aussi de produire un APK Android et un build iOS de distribution interne avec le compte Expo et la signature correspondante. [Compatibilité Expo Go](https://docs.expo.dev/troubleshooting/expo-go-version-mismatch/)

Avec les variables d’API vides, l’application montre un catalogue fictif, illustré par des photos générées. Pour tester l’achat, ajouter un article, choisir une ville, renseigner un nom fictif, `699000000`, un quartier et `demo@example.com`, choisir un opérateur, puis simuler le paiement et sa confirmation ou son refus. Ce mode n’envoie aucune commande et ne débite aucun compte.

## Connexion au commerce réel

Le serveur Django et Workshop font l’objet du [cadrage e-commerce](../CADRAGE-NEVARYS.md). L’application mobile possède la couche cliente. `GET /catalog` est servi par le socle Django sur l’hôte BEAUTY (`EXPO_PUBLIC_API_URL=https://<hôte BEAUTY>/api`) à partir des mêmes produits publiés que la boutique web. Les deux routes de paiement sont servies par le même hôte depuis le lot 3. Elles fonctionnent avec le prestataire simulé ; la recette avec le compte Mobile Money de NÉVARYS reste à jouer ([recette du paiement](../docs/RECETTE-PAIEMENT.md)). Le mode API utilise le catalogue réel. Il n’utilise pas le catalogue de démonstration en cas de panne.

| Route sous `EXPO_PUBLIC_API_URL` | Échange |
|---|---|
| `GET /catalog` | Objet `currency: "XAF"`, `products` (id, name, category, description, imageUrl HTTPS, variants) et `zones` (id, label, fee). Chaque variante expose `sku`, `label`, `amount` et `available`. Seules les données effectivement publiées au Cameroun sont retournées. |
| `POST /checkouts` | JSON `country`, `currency`, `zoneId`, `operator`, `customer`, `lines` et `expectedAmount`. Chaque ligne transporte `sku`, `quantity` et `expectedUnitAmount`. L’en-tête `Idempotency-Key` identifie une tentative. Au retour, fournir `id`, `reference`, `token`, `status`, `amount`, `currency` et, si disponible, `paymentUrl`. |
| `GET /checkouts/{id}` | `Authorization: Bearer <token>`. Même id, référence, montant et devise. Statut `pending`, `paid`, `failed`, `expired` ou `review`, avec `fulfillment` facultatif `preparing`, `shipped` ou `delivered`. Fournir `paymentUrl` en attente si le paiement peut reprendre. Le jeton donne accès à cette seule commande et sa durée couvre le suivi. |

Le serveur recalcule les montants et confirme le stock. `customer.area` doit appartenir à la liste `areas` de la zone, et `Idempotency-Key` compte de 8 à 100 caractères. Avec Notch Pay, `paymentUrl` est une page hébergée sur `pay.notchpay.co`, hôte à déclarer dans `EXPO_PUBLIC_PAYMENT_HOSTS`. Pour une requête rejetée sans initiation financière, renvoyer `409` si le panier a changé ou `422` si les coordonnées ne sont pas valides. Pour un appel fournisseur incertain, conserver la tentative, retourner son état lorsqu’il est connu et retrouver le résultat lors d’un rejeu avec la même clé et les mêmes données. Après ouverture de la page Mobile Money, le statut est vérifié via le serveur au retour dans l’application ou manuellement. Une reprise après coupure réutilise la tentative persistée. Les clés de l’agrégateur et la validation des webhooks restent côté serveur. L’app ouvre uniquement les hôtes HTTPS de paiement configurés et ne collecte ni PIN ni code d’autorisation.

Le navigateur local est prévu pour la démonstration. Le stockage des références de suivi réelles et les paiements utilisent les plateformes natives. Le panier est sauvegardé localement. Une tentative réelle en cours et son jeton de suivi sont stockés dans le magasin sécurisé de l’appareil. La fiche de confidentialité doit décrire les données réellement collectées, les destinataires, la durée de conservation et les droits applicables.

## Préparation des stores

1. Réserver l’identifiant de l’application sous les comptes officiels et créer les fiches App Store Connect et Google Play Console. Créer ou rattacher le projet Expo. Vérifier l’identifiant des deux plateformes avant le premier upload. L’identifiant `com.nevarys.beauty.preview` est provisoire.
2. Configurer dans l’environnement Expo `production` les six valeurs de [`.env.example`](.env.example). Pour `EXPO_PUBLIC_PAYMENT_HOSTS`, saisir les noms d’hôtes exacts approuvés, séparés par des virgules. Ces valeurs sont publiques dans l’application. Les clés marchandes restent sur le backend. Le profil `production` refuse les paramètres manquants et les URL d’exemple.
3. Une fois l’API active et le compte marchand configuré, tester paiement et refus sur MTN MoMo et Orange Money, reprise après coupure, résultat après redémarrage, retour au panier, réception du reçu et suivi de livraison. Fournir à la revue un environnement de recette accessible et les consignes permettant de parcourir l’achat. Vérifier VoiceOver/TalkBack et le parcours sur appareils iOS et Android réels.
4. Préparer icônes et bannière à partir du [pack de marque](../identite/declinaisons/README.md). Capturer les écrans sur les appareils requis avec le vrai catalogue validé. Renseigner politiques de confidentialité, fiches de sécurité des données et notes de revue. Choisir le Cameroun comme territoire initial et distribuer l’application en téléchargement gratuit. Pour des biens physiques, le circuit d’encaissement Mobile Money est externe aux achats intégrés des stores. [Apple, règle 3.1.3(e)](https://developer.apple.com/app-store/review/guidelines/) · [Google Play, rubrique Paiements](https://support.google.com/googleplay/android-developer/answer/9858738?hl=en)
5. Créer les binaires signés avec le compte d’entreprise. Le profil Android génère un AAB et cible API 36 avec Expo SDK 57. Le profil iOS utilise une image Xcode de la série 26. Lancer d’abord TestFlight et la piste interne Google Play avant de soumettre à une revue de production. Les comptes Google Play personnels soumis aux règles de test doivent passer par un test fermé avec 12 testeurs pendant 14 jours continus avant demande d’accès à la production. [Expo SDK et versions cibles](https://docs.expo.dev/versions/latest/) · [Apple et versions de SDK](https://developer.apple.com/news/upcoming-requirements/?id=04282026a) · [Google Play, API cible](https://support.google.com/googleplay/android-developer/answer/11926878?hl=en-GB_ALL) · [Google Play, tests des comptes personnels](https://support.google.com/googleplay/android-developer/answer/14151465)

```sh
npx eas-cli@latest build --platform android --profile production
npx eas-cli@latest build --platform ios --profile production
npx eas-cli@latest submit --platform ios --profile production
```

Pour Android, téléverser le premier AAB via Play Console si le compte n’a jamais importé de build pour cette fiche. Utiliser la piste interne. Configurer ensuite le compte de service Google pour `eas submit --platform android --profile production` si la soumission automatisée est choisie. Un upload iOS va d’abord dans App Store Connect et TestFlight. La publication nécessite la revue de chaque store. [Procédure Expo](https://docs.expo.dev/deploy/submit-to-app-stores/) · [Premier upload Android](https://docs.expo.dev/submit/android/)
