# NÉVARYS — Lancement e-commerce au Cameroun

**Recommandation** — Lancer au Cameroun une sélection courte de cosmétiques, avec prix en FCFA (XAF) et paiement par **MTN MoMo et Orange Money**. BEAUTY présente les collections et permet l’achat sur mobile. WORKSHOP donne à l’équipe une vue sur les stocks, les paiements et les livraisons. Le logo fourni, un N doré sur fond prune, définit l’identité des deux plateformes.

Le dossier joint présente un logiciel de gestion de salons et de réservation avec **STUDIO** et **BEAUTY**. Votre demande porte sur le commerce de produits. Le cadrage retient donc **NÉVARYS BEAUTY** pour la boutique et **NÉVARYS WORKSHOP** pour le portail commercial. Le catalogue, les stocks, les médias, les droits et les indicateurs du dossier restent de bonnes bases. Les rendez-vous, les plannings de collaborateurs et l’offre multi-établissements restent des pistes indépendantes, à rouvrir si une activité de prestations les justifie.

**Hypothèses de lancement** — Une entreprise, un stock, une boutique B2C d’abord en français avec préparation de la traduction anglaise, et 8 à 15 références commercialisables. Limiter la livraison aux quartiers réellement desservis. Douala et Yaoundé sont des options de pilotage à choisir selon l’emplacement du stock et le transporteur. Le catalogue prévoit les parfums et le vestiaire. Ouvrir ces familles quand les fiches, le stock et la livraison sont prêts.

## 1. Offre et expérience client

| Produit | Public | Promesse | Parcours de référence |
|---|---|---|---|
| **BEAUTY** | Acheteurs sur mobile et ordinateur | Découvrir une sélection lisible et acheter en confiance | Collection → fiche → variante → panier → livraison → paiement → confirmation et suivi |
| **WORKSHOP** | Direction, équipe catalogue et communication, équipe logistique | Publier et traiter les opérations au même endroit | Brouillon → contrôle → publication → commande payée → préparation → expédition → retour éventuel |

- **Merchandising.** Organiser les collections autour des besoins de choix et des usages. Commencer par des catégories simples telles que Soins, Parfums et Vestiaire, et afficher uniquement celles qui comptent une sélection effectivement en vente. La page d’accueil présente une collection, trois à six références prioritaires et l’accès direct au catalogue. Éviter les allégations de fabrication, de performance ou de provenance en l’absence de preuves.
- **Fiche produit.** Montrer le produit réel, sa texture ou son échelle, le prix final en FCFA, la variante, la disponibilité, l’usage et les conditions de livraison et de retour. Pour les cosmétiques, renseigner fonction, ingrédients ou liste INCI fournie, quantité, précautions et informations produit validées par le fournisseur. Pour le textile, prévoir composition et guide de tailles. Vérifier le dossier d’homologation et l’étiquetage camerounais selon la gamme et votre rôle. [DPML sur les produits cosmétiques](https://dpml.cm/index.php/fr/procedure/homologation/produits-cosmetiques?hitcount=0) · [Ministère camerounais de la Santé publique](https://dps.minsante.cm/sous-direction-de-lhygiene-et-assainissement-14/)
- **Achat et après-vente.** Autoriser l’achat invité. Collecter ville, quartier, repère de livraison si utile et numéro de contact camerounais. Afficher frais, délai et total avant de basculer vers le prestataire de paiement. Donner une référence et un lien privé pour revenir à la commande si l’acheteur ferme la page pour autoriser le débit sur son téléphone. Prévoir un reçu électronique et tracer échanges, retours et litiges dans Workshop.
- **Image de marque.** Préparer les packshots, un visuel d’usage et une série cohérente par collection. Maintenir une même précision dans la description, le panier, les e-mails et la présentation du colis. Montrer l’emballage cadeau uniquement si l’équipe sait réellement le proposer.

## 2. Périmètre du MVP et critères de recette

| Priorité | Chantier | Résultat vérifiable |
|---|---|---|
| P0 | Catalogue et collections | Un éditeur crée produit et variantes SKU, renseigne les champs propres à la famille et publie une fiche complète. Un brouillon, une variante désactivée et un média privé restent inaccessibles depuis BEAUTY. |
| P0 | Achat invité | L’acheteur sélectionne une zone livrable, voit le total en FCFA et autorise un paiement MTN MoMo ou Orange Money. Le lien de suivi fonctionne après une coupure réseau. Une hausse de prix ou une rupture demande une nouvelle confirmation. |
| P0 | Paiement et stock | Deux paniers ne peuvent pas payer le dernier article en même temps. Les états montrent « En attente », « Paiement confirmé » ou « Paiement non abouti » selon la vérification serveur. Un webhook rejoué ne déstocke ni ne confirme deux fois. |
| P0 | Workshop commandes | La logistique traite la commande payée et renseigne l’expédition. La direction rapproche règlement, frais, versement et remboursement par référence. Un article retourné revient en stock après inspection et action tracée. |
| P0 | Médias et campagnes | L’éditeur téléverse un visuel, ajoute son texte alternatif, consigne les droits d’usage et programme une mise en avant de collection sur l’accueil. Le site retire le visuel à la fin prévue et retrouve le contenu permanent. Workshop conserve l’angle, le canal prévu et le lien de campagne UTM pour un lancement manuel. |
| P0 | Accès et exploitation | Rôles et MFA vérifiés, deux domaines HTTPS, sauvegarde hors VM et restauration chronométrée, alertes opérationnelles et flux de demande de retour testé avec achat invité. |
| P1 | Acquisition et réachat | Codes promotionnels sous règles validées, campagnes e-mail sur base autorisée, filtres plus fins, comptes clients facultatifs, intégration transporteur ou fulfillment selon le volume. |
| P2 | Expansion | Fidélité, international, intégrations d’achat média, recommandations avancées. Déclencher selon les ventes, la marge et le temps d’exploitation observés. |

**Droits Workshop.** La direction gère les accès, les prix et les actions sensibles. Le rôle Catalogue et Communication gère fiches, médias et campagnes, avec droits de publication explicites et sans accès aux adresses clients. Le rôle Logistique gère stock, commandes, expéditions et demandes SAV avec les seules données nécessaires. Les changements de prix, de stock, de publication, de rôle et de statut sont horodatés et associés à un opérateur. Utiliser l’administration Django personnalisée et des vues dédiées pour les actions métier qui exigent une validation.

**Publicité au lancement.** Workshop gère les mises en avant, les visuels et les liens UTM. Les budgets et la diffusion restent dans les régies. Distinguer les confirmations de commande et d’expédition des campagnes de prospection. Pour la prospection, retenir un consentement explicite et révocable, et vérifier localement les règles de collecte, de traceurs et de transfert. [Loi camerounaise sur les données personnelles](https://www.prc.cm/fr/actualites/actes/lois/7588)

**Avant l’ouverture des ventes.** Faire valider localement les CGV, la politique de retours et de rétractation applicable, les obligations d’information, la fiscalité, la confidentialité et la mise sur le marché des produits. Prévoir un canal SAV visible et un accusé de réception traçable. Obtenir du transporteur son accord par type de produit et par zone, notamment pour les parfums et leurs retours. [ART, textes sur le commerce électronique et la protection du consommateur](https://www.art.cm/site/index.php/fr/textes/lois) · [DPML, procédures cosmétiques](https://dpml.cm/index.php/fr/procedure/homologation/produits-cosmetiques?hitcount=0)

## 3. Direction artistique et logos

La charte **Prune & Or** part du [logo fourni](identite/logo-nevarys-original.png). Le N à empattements, le losange et la courbe restent les éléments distinctifs. Le logo d’origine, avec le métal et l’éclat, sert aux ouvertures de collection et aux supports de marque. Une version vectorielle simplifiée sert à la navigation et à l’impression. Les deux signatures partagent cet emblème et associent le nom NÉVARYS au libellé BEAUTY ou WORKSHOP. Vérifier les antériorités du nom et du signe auprès de l’OAPI avant de lancer la production d’emballages. [OAPI sur la protection d’une marque](https://oapi.int/proteger-la-pi/marque/?print=1&tmpl=component)

| Élément | NÉVARYS BEAUTY | NÉVARYS WORKSHOP |
|---|---|---|
| Couleurs | Prune nuit `#24072E` pour les ouvertures et boutons, or `#E8B74E` sur prune, pourpre `#5C1D64` pour les liens et accent visuel, ivoire `#FFF8EC` pour les fiches | Ivoire `#FFF8EC` et blanc pour les surfaces, encre `#231823` pour le texte, prune nuit pour la navigation, or sur prune pour le repère de marque |
| Typographie | Instrument Serif pour les ouvertures éditoriales en écho aux empattements du N, Inter pour navigation, prix, descriptions et formulaires | Inter pour interface et tableaux, chiffres tabulaires pour prix et indicateurs, signature NÉVARYS en tête |
| Composition | Grille aérée, portraits de produits au ratio 4:5, un visuel fort par ouverture, bouton d’achat mobile accessible | Navigation Catalogue, Médias, Campagnes, Commandes, Stock et Réglages selon droits. Listes compactes, filtres visibles, statuts en toutes lettres |
| Photographie et ton | Lumière latérale, matière réelle, fonds pierre ou tissu, retouches fidèles à la teinte. Phrases courtes, précises, vocabulaire sensoriel lorsque justifié | Aperçus et métadonnées utilisables. Verbes d’action explicites, confirmation des actions qui touchent les ventes ou le stock |

**Règles de production.** Réserver l’or aux fonds prune et aux ornements. Employer l’encre sur ivoire pour les contenus et les prix, et le pourpre pour le focus et les liens sur fond clair. Maintenir des libellés et des icônes pour les états de commande. Réserver autour de l’emblème un espace d’au moins un quart de sa largeur. Utiliser le logo d’origine en carré à partir d’environ 160 px, et la version simplifiée dans l’en-tête et en marquage. À 16–32 px, contrôler le monogramme à taille réelle et utiliser un nom lisible à côté dans la navigation. Vérifier contrastes WCAG AA et navigation clavier. [Planche d’identité Prune & Or](identite/planche-nevarys.png)

## 4. Potentiel IA et conditions d’adoption

| Étape | Usage | Garde-fous | Mesure |
|---|---|---|---|
| Dès la préparation du catalogue | Brouillons de fiches, reformulation et textes alternatifs à partir des données validées. Usage éditorial manuel possible avant toute intégration. | Prendre prix, composition, précautions, origine et allégations dans des champs approuvés. Signaler les données manquantes. Publication humaine et traçabilité. | Minutes par fiche validée et part des fiches réécrites après contrôle |
| Après stabilisation du MVP | Déclinaisons de campagnes, briefs de shooting, suggestions de recadrage ou d’arrière-plan. | Le produit et l’étiquette présentés restent fidèles au visuel de référence. Vérifier droits et cohérence commerciale. L’équipe valide le visuel et le texte avant diffusion. | Temps de production par campagne et part des variantes approuvées |
| Après accumulation de données | Synthèse hebdomadaire des ventes et ruptures. Recherche sémantique ou assistant catalogue si les recherches échouées le justifient. | Calculer chiffres et stocks côté métier. L’IA résume les agrégats et cite les fiches approuvées. Pas d’envoi de commandes, adresses, données de santé ou photos de clients au modèle. | Temps d’analyse, taux de recherches sans résultat, exactitude d’un jeu de requêtes |

Lorsque l’intégration devient utile, l’appeler depuis Workshop par une API gérée, côté serveur, avec quota, délai maximal, journal et désactivation instantanée. Le travail reste un brouillon. Les achats et les opérations restent disponibles en cas d’indisponibilité du fournisseur. La VM n’héberge pas de modèle. Une fonction qui analyse le visage ou prétend diagnostiquer la peau est à exclure de ce programme initial.

## 5. Architecture cible

**Deux applications côté usage, un monolithe modulaire côté exploitation.** Django 5.2 LTS sur Python 3.13, pages HTML rendues côté serveur, CSS partagé et JavaScript minimal. PostgreSQL 17 fait autorité pour catalogue, paniers, stock et commandes. Gunicorn sert les deux interfaces. Docker Compose exécute Caddy, Django, un processus de tâches et PostgreSQL. Des services gérés prennent en charge le paiement, le courrier transactionnel et les objets. [Django 5.2 LTS](https://docs.djangoproject.com/en/5.2/releases/5.2/) · [Liste de contrôle Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [HTTPS automatique de Caddy](https://caddyserver.com/docs/automatic-https)

```mermaid
flowchart LR
    B[Client BEAUTY] --> C[Caddy HTTPS]
    W[Équipe WORKSHOP] --> C
    S[Prestataire Mobile Money] -->|Webhook vérifié| C
    C --> D[Django et Gunicorn]
    D --> P[(PostgreSQL)]
    D -->|Création du paiement| S
    D --> M[Cloud Storage médias]
    J[Processus de tâches] --> P
    J --> S
    J --> E[API e-mail transactionnel]
    P -.->|Export quotidien| X[Cloud Storage sauvegardes privées]
```

| Couche | Choix de mise en œuvre |
|---|---|
| Routage | `beauty.example.com` et `workshop.example.com` sont des exemples. Caddy termine TLS et transmet les hôtes autorisés. Django sélectionne une URLconf par hôte validé. Workshop est inaccessible par le domaine public. Cookies propres à chaque hôte, `Secure`, `HttpOnly` pour les sessions, protection CSRF, MFA TOTP pour le personnel et limitation des tentatives sensibles. |
| Code | Modules `catalog`, `inventory`, `orders`, `payments`, `media`, `campaigns`, `accounts` et `operations`. Vues `storefront` et `workshop`. Les changements de stock et de commande passent par des services métier communs aux vues et aux tâches. |
| Données | `Product`, `Variant`, `StockMovement` et `StockReservation` portent le catalogue et le stock. `Order`, `OrderLine` figée, `PaymentAttempt`, `Shipment` et `ReturnRequest` portent la vente. `PaymentEvent`, `OutboxMessage` et `AuditEvent` couvrent le traitement et la traçabilité. Stocker montants entiers en francs XAF avec code devise et pays sur la commande. Stocker les dates en UTC et les afficher dans le fuseau `Africa/Douala`. |
| Paiement | Page hébergée Mobile Money, MTN MoMo et Orange Money au MVP. La boutique fixe frais, prix et taxes puis réserve les SKU dans une transaction courte. Un adaptateur du prestataire gère l’initialisation, la consultation de statut et les notifications. Utiliser une référence marchande unique par tentative et créer au plus une tentative active par commande. La reprise serveur vérifie l’identifiant provider, les références, le montant, la devise et le succès final. |
| Stock et statuts | Bloquer le stock au début du paiement, convertir la réservation à l’encaissement et la libérer quand le prestataire confirme un état terminal impayé. En cas de timeout ambigu ou de paiement qui reste en attente, rapprocher par référence et alerter l’équipe. Si un succès tardif survient après libération du stock, bloquer la préparation et traiter l’écart. Le stock physique après retour augmente seulement après inspection. |
| Médias | Cloud Storage pour les originaux privés et les dérivés publiés dans des buckets distincts. Autoriser seulement les images JPEG, PNG et WebP décodées et réencodées, avec limites de poids et de dimensions, métadonnées retirées. Servir des tailles adaptées via URLs versionnées. Si la politique GCP interdit un bucket public, servir les dérivés publiés depuis le bucket privé via Caddy et une route Django dédiée avec cache HTTP, puis mesurer le surcoût. |
| Tâches | Processus léger qui traite la boîte de réception Mobile Money et les e-mails, rapproche les paiements en attente et alerte sur les échecs persistants. Verrous courts, reprises avec temporisation et clé logique par intention. Rapprocher toute incertitude avant de déclencher une nouvelle opération financière ou un nouvel envoi. |

### Choix et recette du prestataire Mobile Money

**Tester Notch Pay en premier.** Le prestataire annonce une page de paiement hébergée avec les deux opérateurs en XAF au Cameroun, un bac à sable, des webhooks signés et des exports. **CinetPay** constitue une solution de repli à qualifier. Avant de retenir un contrat, confirmer identité et cadre d’exercice du prestataire ou de son partenaire de paiement, activation du compte marchand, opérateurs activés, minimums/plafonds, commissions, délais de versement, consultation par référence marchande et procédure de remboursement. Vérifier en particulier si les remboursements liés au paiement d’origine, dont les partiels, sont disponibles. À défaut, convenir d’une procédure supportée, à validation humaine, justifiée et rapprochée. [Notch Pay, offre au Cameroun](https://www.notchpay.co/fr/payments) · [Notch Pay, documentation développeur](https://notchpay.co/developers) · [CinetPay, opérateurs pris en charge](https://github.com/cinetpay/cinetpay-js/blob/main/README.md) · [BEAC, règlement sur les services de paiement](https://www.beac.int/systemes-paiement/instructions-circulaires-reglements/)

Le commerçant ne traite ni le PIN ni le code d’autorisation du client. Le retour navigateur et les notifications déclenchent une vérification serveur du statut. Distinguer l’attente d’autorisation, le paiement confirmé, l’échec et l’incertitude. Vérifier les paiements en attente et les versements au moins chaque jour, ainsi qu’après restauration. Effectuer en recette des scénarios d’échec, timeout, webhook rejoué, webhook absent, succès tardif et remboursement sur le circuit retenu. Valider un paiement puis son rapprochement sur chacun des deux opérateurs avant ouverture commerciale, après activation du compte marchand.

### Expansion en Afrique centrale

Préparer un profil par marché avec code pays, devise, langue, fuseau, opérateurs, prestataire, zones livrables, taxes et catalogue autorisé. Activer uniquement `CM` au MVP. Après le pilote camerounais, le Gabon et le Congo-Brazzaville sont deux marchés CEMAC à étudier pour une première expansion. Les départager par la demande constatée, la marge après livraison et retours, la disponibilité des opérateurs et le contrat de versement. Tester un seul marché avec une commande, un versement, une livraison et un retour vérifiés, puis élargir. Confirmer douanes, fiscalité, droit applicable et produits autorisés avant activation. Pour un pays hors CEMAC, vérifier sa devise et ses circuits de paiement séparément. [BEAC, États membres et monnaie commune](https://www.beac.int/billets-pieces/mission-de-beac/)

### Capacité et exploitation de la VM

| Ressource | Budget initial à tester |
|---|---|
| RAM 4 Go | Réserver environ 800 Mio pour l’OS et les agents, 900 Mio pour PostgreSQL, 850 Mio pour Django et Gunicorn, 350 Mio pour le processus de tâches et 150 Mio pour Caddy. Il reste environ 1 Gio de marge en supposant 4 Gio visibles. Ajuster à la mémoire réellement remontée par Linux. |
| 2 vCPU | Démarrer avec deux workers Gunicorn synchrones, un processus de tâches à concurrence limitée et, côté PostgreSQL, `shared_buffers` autour de 256 Mio et une trentaine de connexions maximum. Effectuer les builds et les tests navigateur hors VM. Limiter les uploads et traiter les images par lots courts. |
| Disque 30 Go | Estimation de travail en Go : 7 pour système et agents, 5 pour images et versions de secours, 6 pour données PostgreSQL et WAL, 2 pour journaux et fichiers temporaires, 10 de marge. Mesurer au niveau du système de fichiers, avec alerte à 75 % et escalade à 85 %. Les médias et sauvegardes durables sont hors VM. |
| Récupération | Export PostgreSQL quotidien vers un bucket privé à rétention proposée de 14 jours, compte applicatif sans droit de suppression des sauvegardes, et sauvegarde avant migration à risque. Conserver au moins le digest de la version déployée précédente. Cibles de test initiales : perte de données maximale de 24 h et service rétabli en 4 h, à confirmer par restauration chronométrée. |

**Déploiement.** IP externe réservée et DNS, ports publics 80/443, SSH via IAP, PostgreSQL et Gunicorn sur réseau privé. Compte de service VM dédié, secrets hors dépôt et identifiants Mobile Money de test en recette. La CI teste sur PostgreSQL, construit une image immuable et la publie dans Artifact Registry. Le déploiement par digest applique les migrations une fois et conserve la version précédente pour reprise si le schéma est compatible. Vérifier la latence depuis les réseaux mobiles camerounais. [Google Cloud sur SSH via IAP](https://docs.cloud.google.com/compute/docs/connect/ssh-best-practices/network-access) · [Artifact Registry sur Compute Engine](https://docs.cloud.google.com/artifact-registry/docs/integrate-compute)

**Données clients et région GCP.** La loi camerounaise n° 2024/017 prévoit des formalités préalables pour le traitement et une autorisation préalable pour le transfert de données personnelles vers un État étranger, sous les conditions prévues par le texte. Avant de charger des commandes réelles, faire valider le régime applicable à la VM, aux sauvegardes, aux journaux et aux sous-traitants de paiement et de messagerie, puis obtenir les autorisations requises. Préparer et tester le socle avec des données fictives pendant cette validation. [Texte officiel, art. 19 et 32](https://prc.cm/files/2b/9f/21/1055fa3c2251b4c4248fd301f584daaf.pdf)

**Surveillance.** Journaliser les requêtes par identifiant sans corps de paiement ni données client. Suivre CPU, mémoire, disque, erreurs HTTP, file de webhooks et âge du dernier export. Suivre le temps de confirmation, les abandons et les écarts de rapprochement par opérateur. Tester 20 consultations simultanées sur 15 minutes et les achats concurrents sur le dernier SKU. Cibles initiales : p95 serveur catalogue inférieur à 500 ms, moins de 1 % de réponses 5xx, zéro incident de stock et au moins 512 Mio de mémoire disponible. Mesurer aussi la boutique sur un téléphone courant et une connexion mobile limitée. La VM est un point unique de panne. Ajuster la capacité ou isoler le service qui sature si la charge dépasse ces budgets.

**Coûts à chiffrer après confirmation du projet GCP.** Inclure VM et disque, adresse IP, Cloud Storage et trafic sortant, registre d’images, mail, frais de paiement, transport et retours. Positionner une alerte de budget GCP. La région, le trafic et les contrats fournisseurs déterminent le montant.

## 6. Application mobile BEAUTY

**NÉVARYS BEAUTY** dispose d’un client React Native et Expo pour iPhone et Android. Il reprend le catalogue, le panier en XAF, la livraison et le suivi d’achat invité, avec une interface mobile propre. Le paiement hébergé s’ouvre depuis l’application. Les prix, le stock, la livraison et la confirmation Mobile Money restent vérifiés par le même serveur que la boutique web. L’équipe traite ces commandes dans Workshop.

Le dépôt contient une démo et le contrat de l’API cliente. La sortie commerciale dépend du branchement du serveur, du compte marchand, des tests sur appareils et de la signature des deux binaires sur les comptes NÉVARYS. Le pilote iOS passe par TestFlight et le pilote Android par une piste de test Play Console. [Application et procédure de sortie](mobile/README.md)

## 7. Plan de livraison et pilotage

| Lot | Durée indicative | Livrable de décision |
|---|---:|---|
| 1. Cadrage et socle | Semaine 1 | SKU pilotes, identité Prune & Or, zones de livraison, ouverture de la recette Mobile Money, double routage et PostgreSQL en local |
| 2. Catalogue et atelier | Semaines 2 à 3 | Une collection, publication Workshop, stock, médias et campagne éditoriale en prévisualisation |
| 3. Achat et opérations | Semaines 4 à 5 | Achat invité en XAF et Mobile Money en test, commandes, reçus, expédition, retours et rapprochement |
| 4. Recette et pilote | Semaine 6 | Tests mobile et accessibilité, validation des deux opérateurs après activation, préparation et livraison testées, sauvegarde restaurée |

Estimation de **5 à 7 semaines** avec un développeur expérimenté à temps plein et des contenus, réponses métier et accès fournis en parallèle. Le propriétaire arbitre le catalogue, les prix et les visuels. Le référent logistique valide transport et retours. Le référent technique tient la CI, les secrets, la recette et la restauration. Ouvrir d’abord à un petit groupe d’acheteurs, puis élargir après une commande de bout en bout, une vérification de l’expédition et une revue des écarts opérationnels.

**Tableau de bord hebdomadaire.** Suivre les commandes payées, le taux de paiement par checkout ouvert, le panier TTC moyen, les commandes remboursées, le délai médian paiement → expédition et la part de SKU en rupture. Suivre séparément la marge en tenant compte du coût produit, des frais de paiement, du transport et des retours. Prendre deux semaines de référence avant de fixer des objectifs de progression. Après le pilote, prioriser le point de friction mesuré qui coûte le plus en ventes ou en temps d’équipe.

**À trancher avant la recette** — Villes et quartiers desservis, transporteur et retours, SKU et prix en XAF, statut fiscal, compte marchand Mobile Money, dispositif de remboursement, CGV, droits sur les visuels, région des services GCP, modalités de traitement des données clients, domaine, fournisseur d’e-mail et comptes du personnel. Les étapes sont détaillées dans les [prompts MVP](PROMPTS-MVP-NEVARYS.md).
