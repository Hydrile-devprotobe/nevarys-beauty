# NÉVARYS BEAUTY pour iOS et Android

Application React Native avec Expo SDK 57. Le lancement cible le Cameroun, avec prix entiers en XAF, parcours invité, livraison par zone et choix MTN MoMo ou Orange Money. Workshop est le portail d’équipe du socle Django. L’application mobile consomme son API et conserve localement le panier et le suivi de la dernière commande. Les deux clients utilisent les mêmes prix, stocks et commandes côté serveur.

## Essai local

L’[APK de démonstration](nevarys-beauty-demo-android.apk) est prévu pour un essai direct sur Android ARM64 ou un émulateur x86_64. Il contient le catalogue fictif et le parcours Mobile Money simulé, avec une signature de test. Pour reproduire ce binaire sur un autre poste, utiliser le profil Expo `preview`. La version Google Play est un AAB signé avec le compte de NÉVARYS.

Avec Node.js 22.13 ou supérieur, exécuter depuis ce dossier.

```sh
npm ci
npm run typecheck
npm test
npm run web
```

Pour le développement natif, `npm start` démarre Metro. Utiliser un appareil ou un émulateur avec une version compatible d’Expo Go, ou un build de développement de la même version d’Expo. Le profil `preview` permet aussi de produire un APK Android et un build iOS de distribution interne avec le compte Expo et la signature correspondante. [Compatibilité Expo Go](https://docs.expo.dev/troubleshooting/expo-go-version-mismatch/)

Avec les variables d’API vides, l’application montre un catalogue fictif, illustré par des photos générées. Pour tester l’achat, ajouter un article, choisir une ville, renseigner un nom fictif, `699000000`, un quartier et `demo@example.com`, choisir un opérateur, puis simuler le paiement et sa confirmation ou son refus. Ce mode n’envoie aucune commande et ne débite aucun compte.

## Connexion à l’API commune (lot 5)

L’application est branchée sur le socle Django, hôte BEAUTY : `EXPO_PUBLIC_API_URL=https://<hôte BEAUTY>/api`. Elle utilise les mêmes produits publiés, les mêmes réservations de stock et le même état de paiement que la boutique web ; ses commandes apparaissent dans Workshop avec le canal « Application mobile ». Le client HTTP pur est [`src/api.ts`](src/api.ts), sans dépendance React Native. L’écran est [`src/App.tsx`](src/App.tsx) ; le panier local et le suivi invité sont conservés.

| Route sous `EXPO_PUBLIC_API_URL` | Échange |
|---|---|
| `GET /catalog` | Réponse : `currency: "XAF"`, `products` et `zones`. <br>Chaque produit porte `id`, `name`, `category`, `description`, `imageUrl` HTTPS, `variants` (`sku`, `label`, `amount` entier, `available`), `zoneIds` facultatif (parfums limités à certaines zones) et `demo`. <br>Chaque zone porte `id`, `label`, `fee`, `delay` et `areas` (quartiers desservis). <br>`featured` (facultatif) reprend l’ouverture de l’accueil web : campagne en cours, sinon collection mise en avant. |
| `POST /checkouts` | JSON `country`, `currency`, `zoneId`, `operator`, `customer` (`name`, `phone`, `area`, `landmark`, `email`), `lines` (`sku`, `quantity`, `expectedUnitAmount`), `expectedAmount` et `acceptedTerms: true`. <br>En-tête `Idempotency-Key` de 8 à 100 caractères : l’application envoie un UUID créé par tentative et mémorisé avant l’envoi. <br>Réponses : `201` à la création ; `200` au rejeu de la même clé et des mêmes données (même commande, même jeton, aucun second paiement) ; `409` si le prix ou le stock a changé ; `422` si les coordonnées ou le quartier ne conviennent pas, si les conditions ne sont pas acceptées, ou si la clé est réutilisée avec d’autres données. <br>Le corps d’erreur porte `error`, `message` et `fields`. |
| `GET /checkouts/{id}` | `Authorization: Bearer <token>`. Le jeton ne donne accès qu’à cette commande ; un autre jeton répond `404`. <br>Statut `pending`, `paid`, `failed`, `expired` ou `review`, vérifié auprès du prestataire à chaque lecture en attente. `fulfillment` vaut `preparing`, `shipped` ou `delivered`. <br>`delivery` donne la zone, le quartier, les frais, le délai, le transporteur et le numéro de suivi, sans nom ni téléphone. `paymentUrl` n’est présent que tant que le paiement peut reprendre. |

### Navigation

Cinq onglets : Accueil, Boutique, Univers, Sac, Mon espace. Le concierge s’ouvre depuis chaque écran ; PRIVILÈGE est dans Mon espace. Couleurs, tailles et durées viennent de `src/jetons.ts`, généré par `scripts/jetons/generer.py` : ne pas modifier ce fichier à la main.

### Comportement de l’application

- **Prix et stock.** Le serveur recalcule montants et stock. Sur un `409`, l’application revient au panier, recharge le catalogue et affiche le message du serveur, par exemple « Le prix de Sérum Éclat a changé : 15 000 FCFA ». Une variante en rupture est affichée « Indisponible » et ne peut pas être ajoutée.
- **Livraison.** Seules les villes qui peuvent recevoir tout le panier sont proposées (`zoneIds`). Le quartier se choisit dans la liste `areas` de la zone ; à défaut de liste, il se saisit librement. Frais et délai s’affichent avant paiement. L’acceptation des conditions est demandée à chaque commande ; le lien « Lire les conditions » ouvre la page `/aide/` de la boutique.
- **Page du prestataire.** Elle ne s’ouvre que si son URL est en HTTPS, sans port ni identifiants, sur un hôte de `EXPO_PUBLIC_PAYMENT_HOSTS`. L’application ne collecte ni PIN ni code d’autorisation. Au retour (fermeture de la page ou retour au premier plan), le statut est relu sur le serveur, puis toutes les 10 s pendant deux minutes. La page web de retour d’une commande mobile invite à revenir dans l’application et n’affiche jamais le jeton.
- **Coupure et redémarrage.** La tentative (clé et données) est écrite dans le magasin sécurisé avant l’envoi. Si la réponse n’arrive pas, le suivi propose « Vérifier la tentative », qui rejoue la même clé ; au redémarrage, ce rejeu est automatique. Une commande en attente est relue sur le serveur dès le redémarrage. Le jeton de suivi reste dans le magasin sécurisé de l’appareil.

## Recette

### Profils EAS

| Profil | Usage | Identifiant | API |
|---|---|---|---|
| `preview` | Démonstration hors ligne (APK fourni) | `com.nevarys.beauty.preview` | aucune : catalogue et paiement simulés, valeurs forcées à vide dans `eas.json` |
| `recette` | Essais sur appareils avec le serveur de recette | `<EXPO_PUBLIC_APP_ID>.recette` (par défaut `com.nevarys.beauty.recette`), nom « Névarys Beauty », installable à côté de l’app de production | API HTTPS de recette, obligatoire |
| `production` | Stores | identifiant officiel | API réelle, obligatoire |

Valeurs du profil `recette`, à saisir dans l’environnement EAS `preview` :

- `EXPO_PUBLIC_API_URL=https://<hôte BEAUTY de recette>/api` ;
- `EXPO_PUBLIC_PAYMENT_HOSTS=<hôte BEAUTY de recette>,pay.notchpay.co`. Le premier hôte sert la page du prestataire simulé ; le second sert le bac à sable Notch Pay.

Côté serveur, la recette utilise `NEVARYS_ENV=recette`, avec l’adaptateur simulé ou des clés Notch Pay de test.

```sh
npx eas-cli@latest build --platform android --profile recette
npx eas-cli@latest build --platform ios --profile recette
```

Le build iOS de distribution interne demande d’enregistrer les iPhone de test (`eas device:create`) ou de passer par TestFlight.

### Tests automatisés

| Commande | Ce qui est vérifié |
|---|---|
| `npm run typecheck` | Types de l’application et des tests |
| `npm test` | Client API sans serveur : hôtes de paiement approuvés, lecture du catalogue, statuts, refus 409 et 422, coupure réseau, API HTTP refusée |
| `npm run test:recette` | Le même client contre un vrai serveur NÉVARYS, avec le prestataire simulé : catalogue commun ; achat MTN confirmé avec idempotence, jeton limité et statut serveur ; refus Orange Money avec réservation libérée ; rupture, prix modifié, quartier non livré, conditions non acceptées ; réponse perdue puis rejeu sans doublon ; redémarrage pendant le paiement ; délai dépassé chez le prestataire |
| [`tests/web-recette/`](tests/web-recette/) | Parcours de bout en bout dans l’interface de l’application (export web de recette servi en HTTPS sur l’hôte BEAUTY) |

Lancer `test:recette` en local :

```sh
NEVARYS_BEAUTY_URL=https://beauty.localhost uv run python manage.py runserver 127.0.0.1:8000
```

```sh
npm run test:recette
```

En CI, la même suite vise l’image de production démarrée en configuration de recette : `NEVARYS_RECETTE_API=https://<hôte>/api` et `NEVARYS_RECETTE_MANAGE="docker exec web python manage.py"`.

Pour le parcours dans l’interface :

1. Exporter l’application : `EXPO_PUBLIC_API_URL=https://boutique.ci.nevarys.cm/api EXPO_PUBLIC_PAYMENT_HOSTS=boutique.ci.nevarys.cm EXPO_PUBLIC_RECETTE_WEB=1 npx expo export --clear --platform web --output-dir dist-recette`.
2. Créer un certificat auto-signé (`tls.key`, `tls.crt`).
3. Lancer `node tests/web-recette/proxy.js` : il sert l’application et relaie le reste vers le conteneur `web`.
4. Lancer `node tests/web-recette/parcours.js <dossier de captures>`.

`EXPO_PUBLIC_RECETTE_WEB` remplace le magasin sécurisé par le stockage du navigateur ; les profils EAS `recette` et `production` le refusent.

### État des essais (22 novembre 2026)

**Démonstration (profil `preview`).** Le catalogue fictif et le paiement simulé restent disponibles hors ligne, comme dans l’APK déjà testé sur Android.

**Essais réels contre le serveur, avec le prestataire simulé** (menés dans le conteneur de développement, sans appareil) :

- **Client API** (`npm run test:recette`), contre le serveur Django local : 6 scénarios sur 6 réussis.
- **Interface de l’application** (export web de recette, Chromium au format 390 × 844, page simulée du prestataire), contre l’image de production en configuration de recette. 6 parcours sur 6 réussis, sans erreur JavaScript :
  - achat MTN confirmé et visible côté serveur « payée, à préparer, Application mobile » ;
  - refus Orange Money ;
  - coupure réseau puis reprise, avec une seule commande créée ;
  - redémarrage pendant le paiement, avec suivi restauré puis paiement confirmé ;
  - prix modifié, avec retour au panier au nouveau prix ;
  - rupture.
- **Workshop** : une commande mobile payée apparaît avec les mêmes statuts et les mêmes mouvements de vente qu’une commande web (`workshop.tests.test_commandes_workshop.CommandeMobileTests`).

**Dépend encore des accès :**

- builds Android et iOS natifs (compte Expo de NÉVARYS, signature), puis essais sur téléphones réels : navigateur intégré (Custom Tabs, SFSafariViewController), retour au premier plan, magasin sécurisé, VoiceOver et TalkBack ;
- bac à sable Notch Pay sur MTN et Orange (clés de test et hôte de recette publié), y compris le retour depuis `pay.notchpay.co` ;
- mesures sur réseau mobile camerounais.

## Préparation des stores

Voies de test (TestFlight, test interne Play), signature EAS, textes de fiche, confidentialité, actifs et captures : [`STORES.md`](STORES.md). Profil `recette-store` : build « store » de l'application `.recette` pour TestFlight et la piste interne Google Play.

### Paramètres à renseigner

| Paramètre | Où le renseigner | Valeur |
|---|---|---|
| `EXPO_OWNER`, `EAS_PROJECT_ID` | environnements EAS `preview` et `production` | compte et projet Expo de NÉVARYS (organisation d’entreprise) |
| `EXPO_PUBLIC_APP_ID` | `production` (et `preview` pour la recette) | identifiant officiel réservé, par exemple `cm.nevarys.beauty` ; la recette y ajoute `.recette` |
| `EXPO_PUBLIC_API_URL` | `production` | `https://<domaine BEAUTY de production>/api` ; le profil refuse le HTTP, les domaines d’exemple et les domaines de test |
| `EXPO_PUBLIC_PAYMENT_HOSTS` | `production` | `pay.notchpay.co`, ou les hôtes du prestataire retenu. Jamais l’hôte de recette : la page simulée n’existe pas en production |
| `EXPO_PUBLIC_PRIVACY_URL` | `production` | page de confidentialité publiée sur le domaine BEAUTY |
| Certificats iOS, keystore Android | gérés par EAS (`eas credentials`) | au nom de NÉVARYS (Apple Developer Program d’entreprise, compte Play Console d’entreprise) |
| `ascAppId`, compte de service Google | `eas submit` (interactif) ou `submit.production` dans `eas.json` | identifiant App Store Connect et clé JSON du compte de service Play, stockée hors dépôt |

1. Réserver l’identifiant de l’application sous les comptes officiels et créer les fiches App Store Connect et Google Play Console. Créer ou rattacher le projet Expo. Vérifier l’identifiant des deux plateformes avant le premier upload. L’identifiant `com.nevarys.beauty.preview` est provisoire.
2. Configurer dans l’environnement Expo `production` les valeurs du tableau ci-dessus. Pour `EXPO_PUBLIC_PAYMENT_HOSTS`, saisir les noms d’hôtes exacts approuvés, séparés par des virgules. Ces valeurs sont publiques dans l’application. Les clés marchandes restent sur le backend. Le profil `production` refuse les paramètres manquants, les URL d’exemple et le mode web de recette.
3. Avec le profil `recette`, puis une fois l’API de production active et le compte marchand configuré, tester sur iPhone et Android réels :
   - paiement et refus sur MTN MoMo et Orange Money ;
   - reprise après coupure et résultat après redémarrage ;
   - retour au panier sur prix modifié ou rupture ;
   - réception du reçu et suivi de livraison ;
   - VoiceOver et TalkBack.

   Fournir à la revue des stores un environnement de recette accessible et les consignes permettant de parcourir l’achat.
4. Préparer icônes et bannière à partir du [planche des déclinaisons](../identite/planche-declinaisons.png) et des actifs de [`store/`](store/). Capturer les écrans sur les appareils requis avec le vrai catalogue validé. Renseigner politiques de confidentialité, fiches de sécurité des données et notes de revue. Choisir le Cameroun comme territoire initial et distribuer l’application en téléchargement gratuit. Pour des biens physiques, le circuit d’encaissement Mobile Money est externe aux achats intégrés des stores. [Apple, règle 3.1.3(e)](https://developer.apple.com/app-store/review/guidelines/) · [Google Play, rubrique Paiements](https://support.google.com/googleplay/android-developer/answer/9858738?hl=en)
5. Créer les binaires signés avec le compte d’entreprise. Le profil Android génère un AAB et cible API 36 avec Expo SDK 57. Le profil iOS utilise une image Xcode de la série 26. Lancer d’abord TestFlight et la piste interne Google Play avant de soumettre à une revue de production. Les comptes Google Play personnels soumis aux règles de test doivent passer par un test fermé avec 12 testeurs pendant 14 jours continus avant demande d’accès à la production. [Expo SDK et versions cibles](https://docs.expo.dev/versions/latest/) · [Apple et versions de SDK](https://developer.apple.com/news/upcoming-requirements/?id=04282026a) · [Google Play, API cible](https://support.google.com/googleplay/android-developer/answer/11926878?hl=en-GB_ALL) · [Google Play, tests des comptes personnels](https://support.google.com/googleplay/android-developer/answer/14151465)

```sh
npx eas-cli@latest build --platform android --profile production
npx eas-cli@latest build --platform ios --profile production
npx eas-cli@latest submit --platform ios --profile production
```

Pour Android, téléverser le premier AAB via Play Console si le compte n’a jamais importé de build pour cette fiche. Utiliser la piste interne. Configurer ensuite le compte de service Google pour `eas submit --platform android --profile production` si la soumission automatisée est choisie. Un upload iOS va d’abord dans App Store Connect et TestFlight. La publication nécessite la revue de chaque store. [Procédure Expo](https://docs.expo.dev/deploy/submit-to-app-stores/) · [Premier upload Android](https://docs.expo.dev/submit/android/)
