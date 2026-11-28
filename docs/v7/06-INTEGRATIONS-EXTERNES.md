# Préparation des intégrations externes (sans activation)

Statut : **étude et contrat technique uniquement**. Aucun service payant n'est activé, aucune clé réelle n'est utilisée, aucun compte n'est créé, aucun code d'intégration réel n'est écrit. Chaque intégration ne sera construite qu'après validation du domaine de décision concerné (fiche `01-FICHE-DECISIONS.md`) et après votre accord distinct pour le service.

Les noms de prestataires ci-dessous sont des **candidats à évaluer**, pas des choix. Couverture du Cameroun (opérateurs MTN et Orange), tarifs, conditions et localisation des données sont **à vérifier directement auprès de chaque prestataire** avant toute décision : je ne les ai pas vérifiés et ne les affirme pas.

## 1. Principe d'architecture commun

NÉVARYS a déjà deux modèles à réutiliser :

- **Adaptateurs de prestataire** (`payments/fournisseurs/`) : une interface (`base.py`), un adaptateur réel, un adaptateur **simulé** pour le développement, la CI et la recette, sélectionnés par une variable d'environnement (`NEVARYS_PAIEMENT_ADAPTATEUR`). La production refuse le simulateur.
- **File de messages sortants** (`operations/outbox.py`) : écriture idempotente (clé de déduplication), envoi avec reprises bornées (5 essais), échec définitif tracé. Aujourd'hui pour l'e-mail.

Toute nouvelle intégration suit le même schéma :

| Élément | Règle |
|---|---|
| Interface | une classe de base minimale (ex. `EnvoiSMS.envoyer(destinataire, texte, cle)`), indépendante du prestataire |
| Adaptateurs | `simule` (par défaut, local/CI/recette : écrit dans un journal consultable, jamais d'appel réseau), `console`, puis un adaptateur réel par prestataire retenu |
| Sélection | variable `NEVARYS_<SERVICE>_ADAPTATEUR` ; valeur inconnue = erreur au démarrage ; production : le simulateur est refusé |
| Secrets | jamais dans le dépôt ni en base ; fichier `web.env` sur la VM (mode 600) alimenté par les secrets GitHub, comme les clés Notch Pay de test ; vérification de forme au démarrage (clé de test refusée en production) |
| Envoi | toujours via la file sortante (jamais dans la requête de l'utilisateur), idempotent, avec reprises et alerte d'échec |
| Données personnelles | minimales ; aucun contenu sensible dans les journaux ; durée de conservation définie ; mention dans la politique de confidentialité |
| Réseau | liste blanche des hôtes sortants dans la configuration réseau Compose (`sortie`) ; l'environnement de recette ne gagne l'accès à un hôte que sur demande explicite |
| Tests | adaptateur simulé dans toute la suite ; tests de contrat de l'interface ; aucun test n'appelle un service réel |
| Interrupteur | une variable `NEVARYS_<SERVICE>_ACTIF=0` coupe le service sans déploiement de code |

## 2. Services à préparer

### 2.1 Vérification OTP et notifications par SMS (D01, D10)

| | |
|---|---|
| Besoin | code à 6 chiffres à la connexion/inscription client ; éventuels SMS de statut de commande |
| Options | A) **e-mail seul** (aucun coût supplémentaire, aucun service nouveau) ; B) agrégateur SMS international (candidats : Twilio, Infobip, Vonage, Africa's Talking — couverture Cameroun à vérifier) ; C) passerelle d'un opérateur local (MTN/Orange Business — à vérifier) ; D) WhatsApp Business API (messages modèles, validation Meta) |
| Recommandation | commencer par **A** (OTP par e-mail) pour ne dépendre d'aucun service payant ; prévoir l'interface pour ajouter B ou C si l'usage le justifie |
| Coût | à l'unité par SMS ; budget plafonné par jour dans la configuration ; alerte au dépassement |
| Risques | fraude au SMS (pompage de pompe : limiter par numéro et par IP), délivrabilité variable, numéros portés ; code valable 10 min, 5 essais, hachés en base |
| Configuration prévue | `NEVARYS_SMS_ADAPTATEUR` (`simule`\|`console`\|nom), `NEVARYS_SMS_PLAFOND_JOUR`, secrets du prestataire dans `web.env` uniquement |
| Test sans compte | adaptateur `simule` + page de recette listant les codes émis (jamais en production) |

### 2.2 E-mail transactionnel de production (D01, D10, D13)

| | |
|---|---|
| État actuel | file sortante + SMTP configurable (`EMAIL_HOST`…) ; console en local ; **aucun SMTP de production défini** (W167 bloqué) |
| Options | A) relais SMTP d'un hébergeur/transactionnel (candidats : Brevo, Mailjet, Amazon SES, Mailgun, Postmark — tarifs et niveaux gratuits à vérifier) ; B) SMTP de la messagerie du domaine de l'entreprise (limites de volume) |
| Recommandation | A) avec domaine d'envoi dédié (`mail.<domaine>`), SPF/DKIM/DMARC configurés ; aucun changement de code (SMTP déjà supporté) |
| Risques | délivrabilité (réputation du domaine), rebonds non traités ; ajouter la gestion des désabonnements pour tout message non transactionnel (consentement, D10) |
| Configuration | variables `EMAIL_*` existantes + `NEVARYS_EMAIL_EXPEDITEUR` ; rien de nouveau |
| Test sans compte | Mailpit (déjà prévu en local), console, adaptateur simulé |

### 2.3 Notifications push mobile (D18, D10)

| | |
|---|---|
| Besoin | alertes de statut de commande sur l'application |
| Options | A) **Expo Push Notifications** (service d'Expo, s'appuie sur FCM côté Android ; gratuit dans ses limites usuelles, à vérifier) ; B) FCM directement (nécessite un compte Google/Firebase et du code natif) ; C) pas de push, e-mail seulement |
| Recommandation | C pour démarrer ; A si le besoin est confirmé (le projet est déjà sur Expo) |
| Risques | consentement obligatoire (Android 13+ : permission explicite) ; jetons d'appareil = données personnelles (stockage, suppression à la désinstallation/déconnexion) ; contenu des notifications visible sur l'écran verrouillé : jamais de montant ni d'identité |
| Configuration prévue | `NEVARYS_PUSH_ADAPTATEUR`, jeton d'accès du prestataire en secret, table `AppareilPush(jeton, client, actif)` |
| Test sans compte | adaptateur `simule` ; l'application affiche la demande d'autorisation sans enregistrer de jeton réel |

### 2.4 Assistant IA (D04) — bloqué

| | |
|---|---|
| Besoin | conseils olfactifs / aide au choix |
| Options | A) **règles déterministes** (questionnaire → sélection de produits du catalogue réel, sans IA) ; B) modèle de langage via API d'un fournisseur (candidats : API Claude, autres — à évaluer) avec recherche limitée au catalogue ; C) non |
| Recommandation | A d'abord : explicable, gratuit, sans transfert de données ; B seulement après validation du cadre de données |
| Risques | données personnelles envoyées à un tiers ; réponses inexactes (allergènes, contre-indications, promesses non vérifiées : interdit) ; coût variable ; garde-fous : le modèle ne cite que des produits et fiches publiés, aucune allégation santé |
| Configuration prévue | `NEVARYS_ASSISTANT_ADAPTATEUR` (`desactive` par défaut), clé en secret, plafond de coût journalier, journalisation sans données personnelles |
| Test sans compte | adaptateur `simule` (réponses fixes) ; tests des garde-fous |

### 2.4 bis Paiement récurrent et remboursement par API (D05, D17)

Aucune activation : dépend d'une **confirmation contractuelle de Notch Pay** (prélèvement récurrent, remboursement par API, idempotence, délai de validité). Tant que non confirmé : Box à **renouvellement manuel** (un paiement hébergé à chaque échéance) et remboursement **manuel tracé**. L'interrupteur `NOTCHPAY_REMBOURSEMENT_API` existe déjà. À préparer : questions à poser à Notch Pay (liste dans la fiche D05/D17).

### 2.5 Vidéo (D11)

| | |
|---|---|
| Options | A) lien vers une vidéo hébergée par un tiers (YouTube/Vimeo) ; B) fichier hébergé par NÉVARYS (stockage objet + lecteur HTML5) ; C) pas de vidéo |
| Recommandation | B pour de courtes vidéos si le besoin est réel (aucun script tiers, cohérent avec la politique de sécurité) ; A impose d'assouplir la politique de sécurité (`frame-src`) et ajoute des cookies tiers : déconseillé |
| Risques | poids et bande passante (réseaux lents), droits des vidéos, accessibilité (sous-titres obligatoires) |

### 2.6 WhatsApp (conciergerie) (D10)

Option minimale : **lien `wa.me`** vers un numéro professionnel, sans API ni coût ni intégration ; n'envoie aucune donnée de la plateforme. L'API WhatsApp Business (messages automatisés) est payante, soumise à validation et traite des données chez Meta : à n'envisager qu'avec un besoin avéré. Question bloquante : numéro et horaires de l'équipe.

### 2.7 Analytics (D12)

Mesure **côté serveur** à partir des commandes payées (aucun script tiers, aucun cookie) : ventes, produits, zones, paiements. Pas de service externe. Voir aussi l'audit des cookies (`05-AUDIT-COOKIES-TRACEURS.md`, R4).

### 2.8 Stockage des médias, sauvegardes, supervision

Déjà préparés (Google Cloud Storage, deux buckets ; sauvegarde vers un bucket sans droit d'effacement ; sondes) : activation sur instruction distincte, voir `RUNBOOK.md` et `deploy/gcp/preparer-gcp.sh`.

## 3. Récapitulatif

| Service | Domaine | Coût si activé | Recommandation | Bloquant |
|---|---|---|---|---|
| OTP / SMS | D01, D10 | par SMS | commencer par e-mail | canal à décider |
| E-mail de production | D01, D10, D13 | selon volume (souvent gratuit à faible volume : à vérifier) | relais SMTP dédié | choix du prestataire et du domaine d'envoi |
| Push mobile | D18 | gratuit dans les limites usuelles (à vérifier) | reporter ; sinon Expo Push | décision push oui/non |
| Assistant IA | D04 | variable | règles déterministes d'abord | cadre de données |
| Prélèvement récurrent, remboursement API | D05, D17 | commissions | renouvellement et remboursement manuels | confirmation contractuelle Notch Pay |
| Vidéo | D11 | stockage/bande passante | hébergement NÉVARYS | besoin éditorial |
| WhatsApp | D10 | gratuit (lien) / payant (API) | lien `wa.me` | numéro et horaires |
| Analytics | D12 | aucun | mesure serveur | définition des indicateurs |

## 4. Liste de contrôle avant d'activer un service

1. Domaine de décision validé et critères d'acceptation arrêtés.
2. Prestataire choisi par vous ; contrat/CGU lus ; localisation des données connue.
3. Compte créé par vous (ou par délégation explicite) ; **secrets saisis par vous** dans les secrets GitHub, jamais dans le chat ni le dépôt.
4. Adaptateur développé et testé avec le simulateur ; plafond de coût et interrupteur configurés.
5. Recette avec clés de **test** du prestataire uniquement ; résultats consignés.
6. Politique de confidentialité mise à jour (D19) ; durée de conservation fixée.
7. Votre autorisation distincte pour la production.

## Assistant IA — état d'implémentation (D04, session 3)

- Code : `assistant/` (contrat `Fournisseur`, fournisseur `aucun` seul disponible, contexte catalogue **sans donnée personnelle**, page `/assistant/`).
- Réglage : `NEVARYS_ASSISTANT_FOURNISSEUR` (vide = aucun). Toute valeur inconnue retombe sur « aucun ».
- Comportement : la page affiche « Fonction non activée », champs désactivés ; aucune question n'est traitée, conservée ni journalisée ; aucune réponse simulée.
- Pour activer (autorisation distincte requise) : choisir le fournisseur, ajouter son adaptateur dans `assistant/fournisseurs.py`, stocker la clé hors dépôt (variable d'environnement de l'environnement), revue de confidentialité, tests de contrat, preuve réelle, puis passage de B030 de « bloqué » à « complet testé ».
