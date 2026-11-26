# Points ouverts

| # | Point | Criticité | Action recommandée | Qui |
|---|---|---|---|---|
| 1 | Aucun test sur **appareils physiques** (Android d'entrée et de milieu de gamme, iPhone, iPad, pliable) | Élevée avant production | Recette manuelle avec la liste ci-dessous, sur la VM de recette | équipe |
| 2 | **Safari/WebKit, Firefox, Samsung Internet, navigateurs intégrés** (WhatsApp, Facebook, Instagram, TikTok) non testés | Élevée | Vérifier accueil, fiche, panier, commande, suivi, WORKSHOP connexion et catalogue | équipe |
| 3 | Application : rendu **natif** non vérifié (clavier, encoche, multifenêtre, pliable, rotation) | Moyenne | Relancer le workflow Android puis tester l'APK ; iOS non validé | équipe |
| 4 | `ios.supportsTablet` à `false` | Décision | Activer seulement avec captures iPad et revue App Store | Direction |
| 5 | Performance **réelle** (LCP, INP, CLS au 75e percentile) non mesurée | Moyenne | Lighthouse mobile en recette, puis RUM | équipe |
| 6 | Lecteurs d'écran réels (TalkBack, VoiceOver, NVDA) | Moyenne | Parcours d'achat et menu WORKSHOP | équipe |
| 7 | Administration Django : tableaux de résultats à défilement horizontal sur téléphone ; cases à cocher de 24 à 44 px | Faible | Usage Direction sur ordinateur recommandé ; acceptable | — |
| 8 | Application : catalogue rendu dans un `ScrollView` | Faible | Passer à `FlatList` au-delà d'environ 100 produits | équipe |
| 9 | Libellés de cartes de tableaux relus deux fois sur Firefox < 128 | Faible | Sans action (repli documenté) | — |

## Liste de recette manuelle proposée (appareils réels)

1. Android Chrome 360 px : menu, boutique, fiche, ajout au panier, commande (prestataire simulé), suivi.
2. iPhone Safari portrait et paysage : encoche, barre d'achat, clavier sur le formulaire de commande.
3. Tablette 768–820 px portrait : WORKSHOP catalogue, commandes, stock en cartes ; menu.
4. Lien de la boutique ouvert depuis WhatsApp (navigateur intégré).
5. Taille de caractères système au maximum : boutique et formulaire de commande.
6. Application : rotation, tablette, saisie au clavier.
