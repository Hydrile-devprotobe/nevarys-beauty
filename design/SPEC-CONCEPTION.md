# NÉVARYS — Spécification de conception (lot 0)

Ce document accompagne le [prototype cliquable](prototype/index.html) et les [captures](captures/). Il fixe les écrans BEAUTY web et WORKSHOP, la navigation, les composants partagés, les états à implémenter et les critères d’acceptation des lots 1 à 6. Il complète le [cadrage](../CADRAGE-NEVARYS.md). En cas d’écart, le cadrage prévaut sur les choix de périmètre et ce document prévaut sur les choix d’interface.

Toutes les données visibles sont fictives : produits, prix, zones, commandes, personnes. Les photos viennent de la démo mobile, ce sont des visuels générés, toujours étiquetés « Visuel de démonstration ». Les produits sans photo affichent un « Visuel provisoire » identifié. Les hôtes `example.com` sont fictifs.

## 0. Ouvrir le prototype

```bash
python3 -m http.server 8000 --directory design/prototype
```

Ouvrir ensuite `http://localhost:8000/#/` pour BEAUTY, `#/ws` pour WORKSHOP et `#/plan` pour le plan des écrans. Le bouton **Prototype · états**, en bas à droite, force les états réseau, les réponses serveur, le statut de la commande de suivi et le rôle WORKSHOP. Ce bouton n’existe pas dans l’implémentation. `?capture` le masque et `?sans-annotations` masque les cartouches d’annotation.

Le prototype est en HTML, CSS et JavaScript sans dépendance, rendu côté client pour la revue. L’implémentation reprend la feuille [`css/nevarys.css`](prototype/css/nevarys.css), les polices et les icônes, mais rend les pages côté serveur avec les templates Django. Le JavaScript se limite alors aux améliorations : barre d’achat, vérification périodique du statut, copie du lien et dialogues.

| Pièce | Contenu |
|---|---|
| `prototype/index.html`, `js/`, `css/`, `fonts/`, `img/` | Prototype des 11 écrans BEAUTY et des 14 écrans WORKSHOP, avec leurs états |
| `captures/beauty-390-*.webp` | 24 écrans de téléphone à 390 × 844 px (densité 2) : parcours complet et états |
| `captures/beauty-1440-*.webp`, `workshop-1440-*.webp` | Pages entières annotées en grand écran, dont les vues par rôle |
| `captures/workshop-390-*.webp` | WORKSHOP sur téléphone |
| `captures/alignement-app-mobile-et-web-390.webp` | App Expo existante, puis web 390 px : accueil, fiche, paiement, suivi |
| `captures/plan-navigation.webp` | Plan écran → action → suite |
| `../identite/nevarys-beauty*.svg`, `nevarys-workshop-ivoire.svg`, `monogramme-nevarys-or.svg` | Déclinaisons ajoutées, dérivées des SVG fournis : signature BEAUTY prune et ivoire, WORKSHOP ivoire, monogramme or |

## 1. Principes

1. **Prix, variante, livraison, action.** Sur la fiche, le panier et la page de paiement, ces quatre informations sont visibles sans défilement à 390 px. Sous 1024 px, une barre fixe en bas d’écran porte le montant et l’action principale.
2. **Une action principale par écran**, en bouton prune plein. Les actions secondaires utilisent le contour. L’or est réservé aux fonds prune : ouverture, signature et repères.
3. **Libellés de l’app mobile.** Accueil, Boutique, Panier, Suivi, « Ajouter au panier », « Continuer vers la livraison », « Payer par Mobile Money », « Ouvrir le paiement Mobile Money », « Actualiser le statut », « Revenir au panier », ainsi que les cinq libellés de statut (§ 4).
4. **Un statut s’écrit et se dessine.** Chaque statut associe un libellé, une icône et une couleur. La couleur seule ne porte jamais l’information.
5. **Le serveur fait foi.** Le retour du navigateur depuis le prestataire déclenche une vérification. Seul le statut vérifié côté serveur affiche « Paiement confirmé ».
6. **Données de recette séparées.** Un bandeau « MODE DÉMONSTRATION · données fictives » s’affiche en recette. Les visuels de démonstration restent étiquetés, et un produit sans visuel validé montre « Visuel provisoire ».
7. **Français d’abord, anglais prêt.** Toutes les chaînes passent par `gettext`. Montants entiers en XAF affichés « 14 500 FCFA », avec une espace fine insécable comme séparateur. Dates en UTC, affichées dans le fuseau `Africa/Douala`.

## 2. Plan de navigation

### BEAUTY

```mermaid
flowchart LR
  A[Accueil<br>/] -->|Découvrir la collection| C[Collection<br>/collection/slug]
  A -->|Tout voir| K[Catalogue<br>/boutique?cat&q&dispo&tri]
  C -->|Ouvrir une fiche| F[Fiche produit<br>/produit/slug]
  K -->|Ouvrir une fiche| F
  F -->|Ajouter au panier| P[Panier<br>/panier]
  P -->|Continuer vers la livraison| L[Livraison et paiement<br>/commande]
  L -->|Payer par Mobile Money| M[Page prestataire<br>hors site]
  M -->|retour navigateur| V[Vérification<br>/commande/retour]
  M -.->|page fermée| S
  V -->|statut serveur| S[Suivi invité<br>/suivi/ref?t=jeton]
  S -->|Refusé ou expiré : Revenir au panier| P
  S -->|En attente : Ouvrir le paiement| M
  R[Retrouver une commande<br>/suivi] -->|référence + téléphone| S
  A -.->|commande en attente sur l’appareil| S
```

Navigation globale : signature (accueil), Boutique, Rituel Éclat (collection active), Soins et Parfums (familles ouvertes seulement), Suivi et Panier avec compteur. Sous 1024 px, un bouton Menu ouvre la même liste avec les libellés de l’app : Accueil, Boutique, Panier, Suivi, Aide. Le pied de page donne Familles, Commande (suivi, livraison et retours) et Informations (CGV, confidentialité).

### WORKSHOP

```mermaid
flowchart LR
  X[Connexion] --> Y[MFA TOTP] --> T[Tableau de bord]
  T --> PR[Produits] --> PE[Édition produit] --> AP[Aperçu BEAUTY] --> PE
  PE -->|Publier, confirmation| PR
  T --> ST[Stock] -->|Ajuster : mouvement motivé| ST
  T --> CO[Commandes] --> CD[Commande détaillée]
  CD -->|En préparation, Expédiée, Livrée| CD
  CD -->|À rapprocher : décision Direction| CD
  T --> ME[Médiathèque] -->|Texte alternatif + droits| ME
  T --> CA[Campagnes] --> CE[Campagne d’accueil] -->|Programmer| CA
  T --> RG[Réglages : marchés, zones, équipe]
```

### Écran → action utilisateur

| Surface | Écran | Route (prototype → Django) | Action principale | Suite |
|---|---|---|---|---|
| BEAUTY | Accueil | `/` | Découvrir la collection | Collection |
| BEAUTY | Collection | `/collection/<slug>/` | Ouvrir une fiche | Fiche |
| BEAUTY | Catalogue filtrable | `/boutique/?cat=&q=&dispo=&tri=` | Filtrer, rechercher, ouvrir une fiche | Fiche |
| BEAUTY | Fiche produit | `/produit/<slug>/` | Choisir la variante, Ajouter au panier | Panier |
| BEAUTY | Panier | `/panier/` | Continuer vers la livraison | Livraison et paiement |
| BEAUTY | Livraison et paiement | `/commande/` | Payer par Mobile Money | Prestataire |
| BEAUTY | Vérification | `/commande/retour/?ref=` | Attendre (automatique) | Suivi |
| BEAUTY | Suivi invité | `/suivi/<ref>/?t=<jeton>` | Selon statut (§ 4) | Panier, boutique ou SAV |
| BEAUTY | Retrouver une commande | `/suivi/` | Référence + téléphone | Suivi |
| BEAUTY | Aide, livraison et retours | `/aide/` | Contacter le SAV | — |
| WORKSHOP | Connexion | `/connexion/` | Continuer | MFA |
| WORKSHOP | MFA | `/connexion/verification/` | Vérifier le code | Tableau de bord |
| WORKSHOP | Tableau de bord | `/` | Ouvrir une file à traiter | Liste filtrée |
| WORKSHOP | Produits | `/produits/?statut=` | Nouveau produit, ouvrir | Édition |
| WORKSHOP | Édition produit | `/produits/<id>/` | Enregistrer, Aperçu, Publier | Aperçu, liste |
| WORKSHOP | Aperçu BEAUTY | `/produits/<id>/apercu/` | Contrôler 390 px et grand écran | Édition |
| WORKSHOP | Stock | `/stock/` | Ajuster (mouvement) | Stock |
| WORKSHOP | Commandes | `/commandes/?file=` | Traiter « À préparer » | Commande |
| WORKSHOP | Commande détaillée | `/commandes/<ref>/` | Étape suivante du flux | Commande |
| WORKSHOP | Médiathèque | `/medias/` | Téléverser, documenter | Détail du média |
| WORKSHOP | Campagnes | `/campagnes/` | Nouvelle campagne, ouvrir | Campagne |
| WORKSHOP | Campagne d’accueil | `/campagnes/<id>/` | Programmer | Campagnes |
| WORKSHOP | Réglages | `/reglages/` | Marchés, zones, équipe | — |

## 3. BEAUTY — écrans

Commun à tous les écrans : en-tête ivoire collant de 68 px, signature `nevarys-beauty.svg` de 46 px de haut, boutons d’icône de 44 × 44 px avec libellé masqué (« Suivi de commande », « Panier, 2 articles »), lien « Aller au contenu » en premier arrêt de tabulation, `<main id="contenu">`. Le focus passe au `<h1>` à chaque changement de page.

| Écran | 390 px | ≥ 1024 px | Contenu obligatoire | Captures |
|---|---|---|---|---|
| **Accueil** | Ouverture de 420 px de haut, puis sélection en 2 colonnes et 4 promesses | Ouverture de 520 px, sélection en 4 colonnes | Ouverture pilotée par la campagne active : surtitre or, titre Instrument Serif, une phrase, un bouton or. Contenu permanent hors période. 3 à 6 références. Bandeau de reprise si une commande attend un paiement sur l’appareil | `beauty-390-01`, `-20`, `beauty-1440-01` |
| **Collection** | Ouverture de 340 px, grille 2 colonnes | Grille 4 colonnes | Titre, une phrase, produits dans l’ordre défini dans WORKSHOP. Un produit en rupture reste visible avec la mention « Rupture de stock » | `beauty-390-02` |
| **Catalogue** | Recherche, puces de famille défilantes, case « Disponibles uniquement », tri, compteur, grille 2 colonnes | Filtres en colonne collante de 240 px, grille 3 colonnes | Familles visibles seulement si elles comptent un article publié (Vestiaire masquée). Filtres = paramètres d’URL, fonctionnels sans JavaScript. Compteur annoncé (`aria-live`) | `beauty-390-03`, `-21`, `-22`, `beauty-1440-02` |
| **Fiche** | Photo 4:5 pleine largeur, vignettes 64 px, puis nom, prix, variante, disponibilité. Barre fixe : prix, nom · variante, « Ajouter au panier » | Galerie collante à gauche (1,1 fr), informations à droite (1 fr) | Ordre : famille, nom, prix FCFA, accroche, variante (radios), disponibilité (« En stock », « Plus que N en stock », « Rupture de stock pour 15 ml »), action, encart livraison, paiement et retours, accordéons Usage, Ingrédients (INCI), Quantité et précautions | `beauty-390-04`, `-05`, `beauty-1440-03` |
| **Panier** | Lignes : vignette 84 px, nom, variante, prix unitaire, quantité −/+ en 44 px, total de ligne, Retirer. Récapitulatif, puis barre fixe : sous-total et « Continuer vers la livraison » | Lignes à gauche, récapitulatif collant de 380 px à droite | Étapes 1-2-3. Livraison « Selon la zone, dès 1 500 FCFA ». Article indisponible : message sous la ligne et action bloquée. Panier verrouillé pendant un paiement en cours | `beauty-390-06`, `-23`, `beauty-1440-04` |
| **Livraison et paiement** | Une seule colonne : 1 Livraison, 2 Paiement, puis récapitulatif. Barre fixe : total et « Payer par Mobile Money » | Formulaire à gauche, récapitulatif collant à droite | Ville = zone (frais et délai), quartier = liste validée + « Mon quartier n’est pas dans la liste », repère facultatif, nom, téléphone `+237` à 9 chiffres commençant par 6, e-mail du reçu, opérateur (MTN MoMo, Orange Money), mention de sécurité (« NÉVARYS ne demande jamais votre code secret »), acceptation CGV et retours. Total livraison incluse, mis à jour en direct | `beauty-390-07` à `-11`, `beauty-1440-05` |
| **Vérification** | Indicateur d’attente et texte | Idem, centré | « Nous interrogeons MTN MoMo pour la commande NV-… ». Redirection automatique vers le suivi | `beauty-390-13` |
| **Suivi invité** | Étapes, carte de statut, lien privé, chronologie, récapitulatif | Deux colonnes | Référence, statut (libellé + icône), texte d’explication, actions de l’état (§ 4), lien privé copiable, heure de dernière vérification, chronologie Commande créée → Paiement → En préparation → Expédiée → Livrée, récapitulatif figé, quartier, opérateur, lien SAV | `beauty-390-14` à `-19`, `beauty-1440-06`, `-07` |
| **Retrouver** | Carte « Dernière commande sur cet appareil » ou état vide, formulaire | Idem | Référence + téléphone, tentatives limitées côté serveur. Le message d’échec ne dit pas lequel des deux champs est faux | — |

La page prestataire simulée (`beauty-390-12`) n’existe qu’en recette. Elle représente la page hébergée du prestataire (Notch Pay en premier candidat). L’adaptateur simulé du lot 3 la sert sur un chemin interne, avec trois issues : autoriser, refuser, fermer sans répondre.

## 4. États — affichage, suite et action

Les cinq statuts client et leurs libellés sont ceux de `mobile/src/App.tsx`. WORKSHOP les regroupe pour l’équipe (`failed` et `expired` → « Paiement non abouti », `review` → « À rapprocher »), conformément au cadrage.

| État | Déclencheur | Affichage | Suite et action disponible |
|---|---|---|---|
| **Vide : panier** | Aucun article | Pictogramme, « Le panier est vide », bouton « Parcourir la boutique » | Boutique |
| **Vide : catalogue ou recherche** | Aucun article publié / aucun résultat | « La boutique se prépare » / « Aucun article ne correspond » | « Suivre une commande existante » / « Effacer les filtres » |
| **Vide : suivi** | Aucune commande sur l’appareil | « Votre dernière commande apparaîtra ici. » + formulaire Retrouver | Retrouver |
| **Chargement** | Requête en cours (navigation JS, vérification) | Squelettes aux dimensions finales (pas de saut de mise en page), `aria-busy`, « Chargement… » annoncé. Bouton occupé : indicateur + libellé (« Préparation du paiement… ») et désactivé | Contenu final. Pages serveur : pas de squelette, rendu direct |
| **Connexion perdue** | `offline`, délai dépassé ou erreur réseau | Bandeau encre en haut : « Connexion perdue. Votre panier et votre commande restent enregistrés. » + « Réessayer ». Paiement et actualisation désactivés avec la raison écrite | Au retour du réseau, nouvelle vérification automatique. Le panier vit en session serveur et en stockage local mobile |
| **Rupture (fiche)** | Disponible = 0 sur la variante | Variante barrée, en pointillés, « Épuisé ». Ligne « Rupture de stock pour 15 ml ». Bouton « Indisponible » désactivé | Choisir une autre variante |
| **Rupture (au paiement)** | `409` : stock pris entre-temps | Retour au panier avec « Ambre de Nuit 50 ml vient d’être vendu. Aucun paiement n’a été lancé. » + ligne marquée | Retirer l’article ou changer de variante |
| **Prix modifié** | `409` : prix recalculé ≠ prix attendu | Avis en tête, focalisé : ancien → nouveau prix, nouveau total, « Aucun paiement n’a été lancé » | « Confirmer le nouveau total » (nouvelle tentative avec un nouveau montant attendu) ou « Revoir le panier » |
| **Adresse hors zone** | Quartier « pas dans la liste » (ou `422` zone) | Avis erreur : quartiers desservis de la ville, invitation à choisir un quartier voisin ou à contacter le SAV. « Payer » désactivé avec la raison sous le bouton | Choisir un quartier desservi. Le panier est conservé |
| **Erreurs de saisie** | Envoi incomplet ou `422` | Résumé focalisé « N informations à corriger », avec liens vers les champs, et message sous chaque champ (`aria-invalid`, `aria-describedby`). L’erreur disparaît à la sortie d’un champ corrigé | Corriger, renvoyer |
| **Paiement en attente** (`pending`) | Tentative créée, autorisation non reçue | « Paiement en attente », montant, opérateur, heure de fin de réservation, dernière vérification | « Ouvrir le paiement Mobile Money » (même tentative, `paymentUrl`), « Actualiser le statut ». Vérification auto toutes les 10 s pendant 2 min, puis manuelle. Panier verrouillé |
| **Refus** (`failed`) | Statut terminal vérifié | « Paiement refusé », réservation libérée, panier conservé | « Revenir au panier », « Payer avec Orange Money » (nouvelle tentative, nouvelle clé) |
| **Expiré** (`expired`) | Délai de réservation (15 min proposé) | « Paiement expiré », réservation libérée | « Revenir au panier » |
| **Reprise après fermeture** | Page ou app fermée pendant l’autorisation | Accueil : bandeau « Commande NV-… : paiement en attente » + « Reprendre le suivi ». Le lien privé (e-mail) rouvre le suivi | Suivi → vérification serveur à l’ouverture. Aucune nouvelle tentative créée |
| **Paiement vérifié** (`paid`) | Webhook signé + consultation serveur conforme (référence, montant, devise) | « Paiement confirmé », reçu envoyé, statut logistique (« En préparation », « Expédiée », « Livrée ») | « Continuer mes achats ». Panier vidé une fois |
| **Incohérence à rapprocher** (`review`) | Succès tardif après libération, montant différent, statut ambigu | Client : « Paiement en cours de vérification. Ne refaites pas de paiement. Nous vous contactons sous 24 h ouvrées. » WORKSHOP : alerte rouge, préparation bloquée | Client : « Contacter le service client », « Actualiser le statut », aucune relance de paiement. Direction : réaffecter le stock, préparer un remboursement, marquer comme rapproché (note obligatoire). Logistique : lecture seule |

**Le retour du navigateur ne confirme jamais le paiement.** `/commande/retour/` affiche la vérification, appelle le service de statut côté serveur, puis redirige vers le suivi. Un paramètre de retour falsifié (`?status=success`) reste sans effet.

## 5. Alignement avec l’app mobile Expo

![Alignement](captures/alignement-app-mobile-et-web-390.webp)

| App (`mobile/src/App.tsx`) | Web BEAUTY | Commun |
|---|---|---|
| Page `home` | Accueil | Hero « La beauté, en signature. », bouton or, « La sélection » / « Tout voir », cartes famille / nom serif / « Dès 22 000 FCFA » |
| Page `catalog` | Catalogue | Recherche « Rechercher un produit », puces de famille. Le web ajoute « Disponibles uniquement » et le tri |
| Page `product` | Fiche | Variantes en puces, « Indisponible », « Ajouter au panier », retour au panier après ajout |
| Page `bag` | Panier | « Votre panier », −/+ (max. 10), « Continuer vers la livraison », « Suivre le paiement » si verrouillé, « Retirer les articles indisponibles » |
| Page `checkout` | Livraison et paiement | Une seule page « Livraison et paiement », mêmes champs (Nom complet, Téléphone de livraison, Quartier, Repère facultatif, E-mail pour le reçu), mêmes zones, mêmes opérateurs, « Payer par Mobile Money » |
| Page `order` | Suivi | Mêmes cinq statuts et libellés, « Ouvrir le paiement Mobile Money », « Actualiser le statut », « Revenir au panier » |
| `GET /catalog`, `POST /checkouts`, `GET /checkouts/{id}` | Mêmes services Django | Le web appelle les services métier en interne. L’app appelle l’API JSON du [contrat](../mobile/README.md). Mêmes prix, stock, tentatives et jeton de suivi |

Écarts retenus et travaux du lot 6 :

1. **Quartier.** L’app saisit le quartier en texte libre. Le web impose la liste validée pour rendre l’état hors zone vérifiable. Proposition de contrat rétrocompatible : `zones[].areas` (facultatif, liste de libellés) et `customer.area` validé côté serveur (`422` hors liste). L’app affichera la même liste au lot 6.
2. **Navigation.** Le web n’a pas de barre d’onglets basse : la barre du navigateur occupe déjà le bas de l’écran et la barre d’achat y prend place. Les libellés et l’ordre (Accueil, Boutique, Panier, Suivi) restent ceux du menu.
3. **Suivi.** L’app conserve la tentative et le jeton dans le stockage sécurisé. Le web utilise le lien privé (cookie de session + jeton dans l’URL envoyée par e-mail) et la paire référence + téléphone.
4. **Opérateur sur refus.** Le web propose « Payer avec Orange Money » après un refus MTN. À ajouter dans l’app (nouvelle clé d’idempotence).
5. **CGV.** Le web exige l’acceptation avant paiement. L’app doit l’ajouter avant la sortie commerciale, après validation juridique.
6. **Polices.** L’app utilise Georgia et le serif système. Le web embarque Instrument Serif et Inter (OFL). Option du lot 6 : `expo-font` avec les mêmes fichiers.

## 6. WORKSHOP — écrans et droits

Charte : surfaces ivoire et blanches, texte encre, navigation latérale prune nuit de 248 px avec signature ivoire et or. L’élément actif porte un filet or et le fond `#3A1445`. Sous 900 px, la navigation passe en bandeau horizontal défilant et les tableaux deviennent des cartes sous 720 px. Le bandeau « RECETTE · Données fictives · paiement simulé » reste visible en bas de la navigation hors production.

| Écran | Contenu et règles | Captures |
|---|---|---|
| **Connexion** | E-mail professionnel, mot de passe, temporisation de 15 min après 5 échecs, aucune inscription libre | `workshop-1440-01` |
| **MFA** | Code TOTP à 6 chiffres (`inputmode=numeric`, `autocomplete=one-time-code`), essais restants affichés, codes de secours au lot 1 | `-02` |
| **Tableau de bord** | Tuiles-liens vers les files : à préparer, paiement en attente, à rapprocher, ruptures, brouillons, campagne en cours. Tableau « À traiter maintenant ». Indicateurs hebdomadaires réservés à la Direction | `-03`, `-17`, `-18` |
| **Produits** | Onglets Tous, Publiés, Brouillons, Avec rupture avec compteurs. Recherche nom ou SKU, famille. Colonnes : vignette, produit, famille, SKU, prix, disponible, statut, complétude | `-04` |
| **Édition produit** | Panneaux Informations, Variantes, prix et stock (prix en lecture seule hors Direction), fiche cosmétique ou textile selon la famille, Médias. Colonne : contrôle avant publication, visibilité marché, historique horodaté et attribué. « Publier » reste focalisable mais `aria-disabled` tant que le contrôle échoue, et la raison est annoncée. Publication confirmée par dialogue | `-05`, `-06`, `-19` |
| **Aperçu** | Gabarit public dans un cadre 390 px ou grand écran, bandeau or « APERÇU — brouillon non publié », ajout au panier désactivé, `noindex` | `-07` |
| **Stock** | Physique, réservé, disponible, seuil, état (« En stock », « Stock bas », « Rupture »). « Ajuster » ouvre un dialogue : type de mouvement, quantité ±, motif obligatoire. Journal des mouvements | `-08` |
| **Commandes** | Files À préparer, En attente de paiement, À rapprocher, Expédiées, Retours, Toutes. Colonnes : référence, date (Douala), client, zone, opérateur, montant, paiement, logistique | `-09` |
| **Commande détaillée** | Statuts en tête, action suivante du flux (Marquer en préparation → Saisir l’expédition → Marquer livrée → Réceptionner le retour), lignes figées, tentatives de paiement (référence marchande, identifiant prestataire, statut vérifié, montant XAF), journal, livraison (coordonnées pour Direction et Logistique), rapprochement financier (Direction) | `-10`, `-11`, `-12` |
| **Médiathèque** | Dépôt JPEG, PNG ou WebP (10 Mo, 6000 px, métadonnées retirées, réencodage, dérivés 400/800/1600). Filtres sans texte alternatif, droits à consigner. Détail : texte alternatif obligatoire, source et titulaire des droits, date de fin, usages autorisés. Publication bloquée sans ces champs | `-13` |
| **Campagnes** | Liste avec emplacement, période (Douala), canal prévu, statut (Programmée, En cours, Terminée) | `-14` |
| **Campagne d’accueil** | Frise de l’emplacement (contenu permanent, campagnes, maintenant), titre éditorial, collection, visuel conforme, début et fin en `datetime-local` (Africa/Douala), retour automatique au contenu permanent, angle, canal prévu, lien UTM généré et copiable, aperçu 390 px. Chevauchement interdit | `-15` |
| **Réglages** | Profils de marché (CM actif, GA et CG non activés), zones et quartiers, équipe, rôles et état MFA | `-16` |

### Matrice des droits

| Action | Direction | Catalogue et Communication | Logistique |
|---|:---:|:---:|:---:|
| Tableau de bord | ✔ complet | ✔ fiches, médias, campagnes | ✔ commandes, stock |
| Créer, modifier une fiche | ✔ | ✔ | — |
| Modifier un prix | ✔ | lecture | — |
| Publier, dépublier une fiche | ✔ | ✔ (droit explicite) | — |
| Médias et campagnes | ✔ | ✔ | — |
| Voir le stock | ✔ | disponibilité dans la fiche | ✔ |
| Ajuster le stock (mouvement) | ✔ | — | ✔ |
| Voir les commandes | ✔ | — | ✔ |
| Voir nom, téléphone, adresse | ✔ | — | ✔ |
| Préparer, expédier, livrer, réceptionner un retour | ✔ | — | ✔ |
| Remettre en stock après inspection | ✔ | — | ✔ |
| Rapprocher, rembourser | ✔ | — | lecture |
| Réglages, marchés, zones, équipe | ✔ | — | — |

Côté serveur, chaque vue vérifie la permission (403) et la navigation n’affiche que les entrées autorisées. Les changements de prix, de stock, de publication, de rôle et de statut créent un `AuditEvent` horodaté et attribué.

## 7. Composants partagés

Les jetons sont des variables CSS de [`nevarys.css`](prototype/css/nevarys.css). Les composants deviennent des gabarits inclus (`templates/components/*.html`) partagés par storefront et workshop.

| Jeton | Valeur | Usage |
|---|---|---|
| `--prune-nuit` | `#24072E` | Boutons principaux, ouvertures, navigation WORKSHOP, titres BEAUTY |
| `--or` | `#E8B74E` | Boutons et repères sur prune uniquement |
| `--pourpre` | `#5C1D64` | Liens, focus, surtitres, état « vérification » |
| `--ivoire` | `#FFF8EC` | Fonds de fiche, en-tête, récapitulatifs |
| `--encre` | `#231823` | Texte courant, prix, tableaux |
| `--papier`, `--sable`, `--voile` | `#FFFDF9`, `#F6EEE2`, `#F2E6EF` | Fond de page, en-têtes de tableau, bandeau démo |
| `--sourdine` | `#66535F` | Texte secondaire (6,7:1 sur ivoire) |
| `--bordure`, `--bordure-forte` | `#E1D3DA`, `#9C8794` | Séparateurs ; contours de champ (3,3:1) |
| `--ok`, `--attente`, `--erreur`, `--verif`, `--neutre` (+ `-fond`) | voir CSS | Statuts, avis |
| `--titre` | Instrument Serif → Iowan, Georgia, serif | Titres éditoriaux BEAUTY |
| `--texte` | Inter → system-ui | Interface, prix, formulaires, tout WORKSHOP |

| Composant | Classes | Règles |
|---|---|---|
| Bouton | `.btn`, `--or`, `--discret`, `--danger`, `--lien`, `--compact`, `--bloc` | 48 px de haut (44 px en compact sous 900 px). Désactivé : fond `#D9CDD3`, texte 5,3:1. Occupé : indicateur + libellé |
| Bouton d’icône | `.btn-icone`, `.pastille` | 44 × 44 px, libellé masqué obligatoire |
| Champ | `.champ`, `.saisie`, `.aide`, `.erreur-champ`, `.prefixe` | Libellé visible, aide liée, erreur liée, 48 px de haut, texte 16 px (pas de zoom iOS) |
| Option exclusive | `.options`, `.option`, `--cartes` | Vrais boutons radio dans un `fieldset`/`legend`. Sélection prune plein. Indisponible : barré et pointillés |
| Case | `.case` | 22 px, zone 44 px |
| Avis | `.avis--info`, `--ok`, `--attente`, `--erreur` | Icône + titre + texte + actions. `role="alert"` pour une erreur bloquante, `status` sinon |
| Statut | `.statut--ok`, `--attente`, `--erreur`, `--verif`, `--neutre` | Pastille icône + libellé |
| Carte produit | `.carte-produit` | Visuel 4:5, famille, nom serif, prix, rupture éventuelle. Lien unique |
| Visuel | `.visuel`, `.etiquette-demo`, `.visuel-provisoire` | Ratio réservé, `loading="lazy"` hors premier écran, étiquette de démonstration |
| Barre d’achat | `.barre-achat` | Fixe en bas sous 1024 px, statique au-dessus |
| Récapitulatif | `.recap` | Liste de définitions, total en gras |
| Étapes, chronologie | `.etapes`, `.chrono` | État textuel masqué pour les lecteurs d’écran (« terminé », « en cours ») |
| Quantité | `.qte` | −/+ 44 px, `output` annoncé |
| Accordéon | `details.accordeon` | Natif |
| Bandeaux | `.bandeau-demo`, `.bandeau-reseau` | Recette ; perte de réseau |
| Squelette | `.squelette` | Animation coupée si `prefers-reduced-motion` |
| WORKSHOP | `.w-lateral`, `.w-haut`, `.panneau`, `.indicateur`, `.onglets`, `.tableau` (`.empilable`), `.liste-controle`, `.journal`, `.media`, `.frise`, `.cadre-apercu`, `dialog` | Chiffres tabulaires, en-têtes `th scope`, tableau défilant atteignable au clavier |

Signatures : `nevarys-beauty.svg` (en-tête BEAUTY), `nevarys-beauty-ivoire.svg` (pied de page prune), `nevarys-workshop.svg` (connexion), `nevarys-workshop-ivoire.svg` (navigation), `monogramme-nevarys-or.svg` (visuel provisoire), `logo-nevarys-original.png` à partir de 160 px (ouvertures, supports de marque). Le libellé BEAUTY a été vectorisé en Inter Bold sur le modèle de la signature WORKSHOP fournie. Le faire valider avec la charte avant production.

## 8. Mise en page

| Paramètre | Valeur |
|---|---|
| Points de rupture | 390 px (référence mobile), 720 px (tablette : 3 colonnes, champs sur 2 colonnes), 1024 px (BEAUTY grand écran), 900 px et 1100 px (WORKSHOP : navigation latérale, colonne d’édition) |
| Largeur utile | BEAUTY 1240 px max. ; WORKSHOP 1360 px max. |
| Gouttières | 16 px sous 720, 24 px à partir de 720, 28 px WORKSHOP ≥ 900 |
| Grilles produits | 2 colonnes (12 px), 3 (20 px), 4 colonnes à partir de 1024 ; catalogue 240 px + 3 colonnes |
| Échelle de titres | `t-xxl` clamp(40–72), `t-xl` clamp(34–48), `t-l` clamp(28–34), `t-m` 24 ; WORKSHOP h1 26 px Inter 700 |
| Texte | 16 px / 1,5 ; secondaire 14 px ; minimum 12 px pour les étiquettes en capitales espacées |
| Images | Produit 4:5 (400 et 800 px de large, WebP), ouverture 830 px avec `srcset`, `fetchpriority="high"` pour le visuel principal seulement, `width` et `height` toujours renseignés |
| Zones de clic | 44 × 44 px minimum, sauf liens dans un paragraphe |
| Collant | En-tête BEAUTY, galerie et récapitulatif ≥ 1024 ; barre d’achat < 1024 (`scroll-padding` de 120 px pour que le focus ne passe pas dessous) |

## 9. Accessibilité : vérifications effectuées sur le prototype

| Test | Méthode | Résultat |
|---|---|---|
| Règles WCAG 2.2 A/AA + bonnes pratiques | axe-core 4.10 sur 24 écrans, à 390 et 1440 px, avec erreurs de formulaire affichées | 0 violation |
| Contrastes | Calcul sur 26 paires de jetons | Toutes ≥ 4,5:1 pour le texte (min. 5,27:1), ≥ 3:1 pour les contours et le focus |
| Clavier | Parcours complet sans souris : lien d’évitement → variante aux flèches → ajout → panier → envoi vide (résumé focalisé) → saisie → opérateur aux flèches → CGV → paiement simulé → suivi « Paiement confirmé » ; WORKSHOP : publication bloquée (raison focalisée et annoncée), dialogue ouvert puis fermé par Échap | Réussi ; focus visible sur 100 % des éléments atteints |
| Zones de clic à 390 px | Mesure de tous les éléments interactifs | Toutes ≥ 44 px de haut ; les liens « Soins » du pied font 42 × 44 px |
| Débordement horizontal | 24 écrans à 320, 390 et 768 px | Aucun |
| Mouvement | `prefers-reduced-motion` | Animations coupées |

Règles d’implémentation : focus déplacé sur le `<h1>` après navigation, titre de page « Écran · NÉVARYS BEAUTY », annonces `aria-live` (prix de variante, quantité, compteur de résultats, statut de paiement), erreurs liées aux champs, `lang="fr"` puis `lang` par marché, aucune information portée par la couleur seule.

Restent à faire au lot 4 : VoiceOver (iOS Safari), TalkBack (Android Chrome), zoom 200 % et 400 %, lecture du PDF du reçu.

## 10. Performance mobile

Mesure du prototype en émulation téléphone (Chromium, 390 px, densité 2, CPU ralenti ×4), première visite de l’accueil, serveur local sans compression :

| Réseau | Octets | FCP | LCP |
|---|---|---|---|
| 3G lente (400 kb/s, 400 ms de latence) | 373 Kio | 5,9 s | 9,0 s |
| 3G (1,6 Mb/s, 150 ms) | 373 Kio | 1,7 s | 2,5 s |

Le prototype construit la page en JavaScript et sert les fichiers sans compression. L’implémentation rend le HTML côté serveur, et Caddy compresse en gzip ou zstd. Budget de recette pour l’accueil BEAUTY : **≤ 250 Kio transférés à la première visite** (polices sous-ensemble latin ≤ 75 Kio, visuel d’ouverture ≤ 60 Kio en 800 px, CSS ≤ 20 Kio compressé, JS ≤ 15 Kio), **LCP ≤ 2,5 s en 3G**, aucun décalage de mise en page (CLS ≤ 0,05). Mesure à refaire au lot 4 sur un téléphone Android courant et sur des réseaux MTN et Orange réels.

## 11. Critères d’acceptation des lots suivants

### BEAUTY (lots 2 et 3)

1. À 390 px, sur la fiche, le prix final en FCFA, la variante sélectionnée, la disponibilité et « Ajouter au panier » sont visibles sans défilement ou dans la barre fixe.
2. Changer de variante met à jour le prix et la disponibilité, et l’annonce. Une variante épuisée reste sélectionnable pour information mais l’ajout est impossible.
3. Une famille sans article publié n’apparaît ni dans la navigation ni dans les filtres. Un brouillon, une variante désactivée ou un média privé renvoie 404 sur BEAUTY.
4. Les filtres de catalogue sont reflétés dans l’URL et fonctionnent sans JavaScript.
5. Le total « livraison incluse » est affiché avant le bouton de paiement et correspond au montant recalculé par le serveur.
6. Un quartier hors liste empêche le paiement, affiche les quartiers desservis et conserve le panier.
7. Un envoi incomplet affiche un résumé focalisé et un message sous chaque champ fautif, et ne crée aucune tentative.
8. Un `409` prix ou stock n’ouvre aucun paiement et affiche l’écart avec l’action de confirmation ou de correction.
9. Après redirection, `/commande/retour/` ne passe jamais à « Paiement confirmé » sans vérification serveur ; un paramètre d’URL falsifié reste sans effet.
10. Fermer la page pendant l’autorisation puis rouvrir le lien privé ou le site sur le même appareil affiche la même commande et la même tentative, sans en créer une nouvelle.
11. Les cinq statuts affichent le libellé, l’icône, le texte et les actions du § 4. `review` ne propose jamais de nouveau paiement.
12. Hors connexion, le paiement et l’actualisation sont désactivés avec la raison ; au retour du réseau, une vérification part automatiquement.
13. Toutes les pages BEAUTY : 0 violation axe-core, navigation complète au clavier, zones de clic ≥ 44 px, aucun débordement de 320 à 1440 px, budget du § 10 respecté.
14. Les visuels de démonstration portent l’étiquette et ne peuvent pas être associés à une fiche publiée en production.

### WORKSHOP (lots 1 à 3)

1. Connexion sans MFA validé = aucun accès. Après 5 échecs, temporisation et alerte.
2. Chaque rôle ne voit que les entrées et les actions de la matrice du § 6 ; l’accès direct à une URL interdite renvoie 403.
3. « Publier » reste impossible tant qu’un élément de la liste de contrôle manque, et la raison est affichée et annoncée ; la publication demande confirmation et crée un `AuditEvent`.
4. L’aperçu rend le gabarit public à 390 px et en grand écran, sans indexation ni ajout au panier.
5. Un prix modifié par la Direction est historisé (ancienne valeur, nouvelle valeur, auteur, heure de Douala) ; le rôle Catalogue ne peut pas le modifier, même par requête forgée.
6. Le stock ne change que par mouvement typé avec motif ; un retour ne remonte qu’après inspection.
7. Une commande `review` bloque la préparation pour la Logistique ; seule la Direction peut la débloquer, avec une note.
8. Une expédition saisie fait passer le suivi client à « Expédiée » et envoie l’e-mail transactionnel.
9. Un média sans texte alternatif ou sans droits consignés ne peut être ni publié ni choisi pour une campagne.
10. Une campagne programmée s’affiche et se retire aux heures prévues (Africa/Douala, stockage UTC) ; l’accueil revient au contenu permanent ; deux campagnes ne se chevauchent pas sur un emplacement.
11. Le lien UTM est généré à partir du canal et du nom ; aucune requête vers une régie.
12. Tableaux : en-têtes `th scope`, chiffres tabulaires, état écrit en toutes lettres, défilement horizontal atteignable au clavier ; 0 violation axe-core.

### App mobile (lot 6)

1. Mêmes libellés et statuts que le § 4 ; quartier choisi dans `zones[].areas` quand le champ est fourni.
2. Après un refus, proposition de l’autre opérateur avec une nouvelle clé d’idempotence.
3. Acceptation des CGV avant paiement, une fois les textes validés.
4. Les parcours du § 4 sont testés sur appareils iOS et Android réels avec l’API de recette.

## 12. Points ouverts

| Sujet | Proposition de conception | Décision attendue de |
|---|---|---|
| Quartiers desservis et frais | Douala et Yaoundé avec quartiers de recette | Référent logistique |
| Durée de réservation | 15 min | Direction + recette prestataire |
| Contact SAV | Téléphone + WhatsApp affichés dans l’aide et le suivi | Direction |
| Textes CGV, retours, confidentialité | Pages et case d’acceptation prévues, contenus provisoires | Validation juridique locale |
| Logos opérateurs | Libellés texte seuls ; logos officiels selon les règles de marque du prestataire | Prestataire retenu |
| Alerte de retour en stock | Hors MVP (pas de compte client, pas de prospection) | — |
| Signature BEAUTY vectorielle | Libellé vectorisé en Inter Bold, à valider | Propriétaire de la marque |
