# Comparatif des prestataires candidats — SMTP, IA, notifications push

Statut : **document d'aide à la décision. Rien n'est activé** : aucun compte créé, aucune clé réelle, aucun appel réseau, aucun coût engagé.
Les prestataires ci-dessous sont des **candidats à évaluer**, pas des choix. Ce document complète `06-INTEGRATIONS-EXTERNES.md` (contrat technique commun) et `10-SMTP-ACTIVATION.md` (procédure SMTP).

## Avertissement sur les chiffres

Les offres, prix, quotas et conditions de ces services changent souvent et je n'ai pas pu les vérifier en ligne pendant cette session. Toute valeur chiffrée est donc marquée :

- **[stable]** : élément structurel connu et peu susceptible de changer (par exemple « nécessite un compte développeur Apple payant ») ;
- **[à vérifier]** : ordre de grandeur donné de mémoire, **à confirmer sur le site du prestataire avant toute décision**. Aucun de ces chiffres ne doit être repris dans un budget sans vérification.

La **disponibilité au Cameroun** est examinée à trois niveaux : (1) le service est-il utilisable depuis le Cameroun (création de compte, moyen de paiement) ; (2) les messages sont-ils correctement délivrés aux boîtes des clients camerounais (Gmail, Yahoo, Outlook, opérateurs locaux) ; (3) existe-t-il une contrainte légale ou de localisation des données. Les points (1) et (3) sont **à vérifier** pour chaque prestataire.

## 1. Ce que NÉVARYS a déjà préparé (côté code)

| Domaine | État | Où |
|---|---|---|
| E-mail transactionnel | Prêt : file sortante idempotente avec reprises (5 essais), backend SMTP Django sélectionné par `EMAIL_HOST`, **console par défaut**, diagnostic Direction (`/reglages/…`), commande `nevarys_smtp_diagnostic` | `operations/outbox.py`, `entreprise/diagnostic.py`, `docs/v7/10-SMTP-ACTIVATION.md` |
| Notifications internes (D10) | Livrées et testées : notifications dans le compte client, **sans canal externe** | `messaging/` |
| IA | **Aucune IA active.** Recommandations déterministes (D04) ; l'interface d'une future IA est préparée mais non branchée | `catalog/recommandations.py` |
| Push mobile | **Non activé.** Préférences et liens profonds relèvent du lot D18/L8 ; aucun fournisseur configuré, aucune APK reconstruite | `mobile/` |

Principe commun (rappel) : une interface minimale, un adaptateur `simule` par défaut, une variable `NEVARYS_<SERVICE>_ADAPTATEUR`, secrets dans `web.env` (mode 600) et jamais en base, envoi **toujours via la file sortante**, interrupteur `NEVARYS_<SERVICE>_ACTIF=0`, liste blanche des hôtes sortants.

---

## 2. E-mail transactionnel (SMTP / API)

### 2.1 Besoin NÉVARYS

Reçu de commande, expédition, livraison, annulation, accusé SAV, codes OTP de compte, réinitialisation de mot de passe, rappels d'échéance de Box, réponses de la messagerie (D10). Volume de départ faible (quelques dizaines à centaines par jour). Contenus **transactionnels uniquement** ; les e-mails d'actualités exigent un consentement (D01) et ne sont pas lancés.

### 2.2 Comparatif

| Critère | Brevo (ex-Sendinblue) | Mailjet | Amazon SES | Postmark | Mailgun | Gmail / Google Workspace SMTP |
|---|---|---|---|---|---|---|
| Type | SMTP + API, marketing inclus | SMTP + API, marketing inclus | SMTP + API, infrastructure brute | SMTP + API, **transactionnel pur** | SMTP + API | SMTP de messagerie |
| Offre gratuite | Oui, quota quotidien **[à vérifier]** | Oui, quota quotidien/mensuel **[à vérifier]** | Paiement à l'usage, très bas coût par millier **[à vérifier]** | Essai limité **[à vérifier]** | Essai limité **[à vérifier]** | Inclus avec un compte, **plafonds stricts** **[à vérifier]** |
| Coût au-delà | Forfaits mensuels **[à vérifier]** | Forfaits mensuels **[à vérifier]** | Au volume, le moins cher à l'échelle **[à vérifier]** | Forfait à partir d'un volume de 10 000/mois environ **[à vérifier]** | Forfaits **[à vérifier]** | Non adapté au volume |
| Prérequis | Domaine + SPF/DKIM/DMARC **[stable]** | idem **[stable]** | idem + sortie du « bac à sable » à demander **[stable]** | idem, vérification du domaine **[stable]** | idem | Mot de passe d'application, 2FA **[stable]** |
| Délivrabilité transactionnelle | Bonne, IP partagées **[à vérifier]** | Bonne **[à vérifier]** | Bonne si réputation gérée (suppression, plaintes) **[à vérifier]** | **Réputée la meilleure** en transactionnel **[à vérifier]** | Bonne **[à vérifier]** | Moyenne, risque de blocage |
| Hébergement des données | UE (France) **[à vérifier]** | UE (France) **[à vérifier]** | Région au choix **[à vérifier]** | États-Unis **[à vérifier]** | UE ou États-Unis au choix **[à vérifier]** | États-Unis |
| Création de compte depuis le Cameroun | À vérifier (moyen de paiement) | À vérifier | À vérifier (carte internationale) | À vérifier | À vérifier | Possible |
| Intégration NÉVARYS | SMTP via `EMAIL_HOST` — **aucun code** | idem | idem (SMTP SES) | idem | idem | idem |
| Points d'attention | Plafond quotidien du gratuit ; mentions légales dans le pied de page | idem | Gestion des rebonds et plaintes à notre charge | Interdit le marketing sur le flux transactionnel | — | Ne pas utiliser en production commerciale |

### 2.3 Implications techniques (communes)

- Aucune modification de code : renseigner `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` dans `web.env`, puis suivre `10-SMTP-ACTIVATION.md`.
- Côté DNS : SPF, DKIM, DMARC sur le domaine d'envoi (à configurer chez l'hébergeur de domaine).
- Ouvrir l'hôte SMTP dans la liste blanche réseau (`sortie`) et demander explicitement l'accès pour la recette.
- Gérer les **rebonds et plaintes** (liste de suppression) : prévu comme évolution de la file sortante ; **à ne pas activer avant** pour éviter les envois répétés vers des adresses invalides.
- Les fonctionnalités dépendant de l'e-mail (réponses de la messagerie, OTP, rappels de Box, codes de cartes cadeaux au destinataire) **ne sont présentées comme pleinement opérationnelles qu'après activation et recette réelle** ; d'ici là, elles passent par des liens privés et des notifications internes.

### 2.4 Recommandation provisoire

1. **Recette** : un prestataire à offre gratuite avec SMTP standard (Brevo ou Mailjet) pour valider la chaîne de bout en bout avec de vraies boîtes camerounaises, **sans aucun envoi marketing**.
2. **Production** : choisir entre Brevo/Mailjet (simplicité, hébergement UE, offre inclusive) et Postmark/SES (délivrabilité transactionnelle) selon le résultat de la recette et le coût réel. Décision à valider par le propriétaire.
3. **Jamais** de SMTP de messagerie personnelle en production.

---

## 3. IA (assistance de contenu, recherche, recommandations)

### 3.1 Position actuelle

**Aucune IA n'est utilisée** et aucune n'est requise par les 344 éléments. Les recommandations (D04) sont **déterministes**, publiées et vérifiables. Toute IA future devra respecter : pas de donnée client personnelle dans les requêtes, **aucune décision automatique** sur une commande ou un paiement, contenu généré **relu avant publication**, journalisation de l'usage, interrupteur coupable sans déploiement.

### 3.2 Cas d'usage envisageables (par ordre de risque croissant)

1. Aide à la rédaction d'articles et de fiches (côté WORKSHOP, relecture humaine obligatoire).
2. Suggestion de réponses pour la messagerie (brouillon pour l'agent, jamais envoi automatique).
3. Recherche sémantique du catalogue.
4. Recommandations personnalisées (nécessite des données clients : **à n'envisager qu'avec base légale et consentement**).

### 3.3 Comparatif des candidats

| Critère | Anthropic (Claude) | OpenAI | Mistral AI | Google (Gemini) |
|---|---|---|---|---|
| Accès | API, facturation à l'usage au volume de texte **[à vérifier]** | idem **[à vérifier]** | idem, offre européenne **[à vérifier]** | idem, via Google Cloud **[à vérifier]** |
| Disponibilité depuis le Cameroun | **À vérifier** (liste des pays pris en charge, moyen de paiement) | À vérifier | À vérifier | À vérifier |
| Localisation / traitement des données | Selon les conditions et options du contrat **[à vérifier]** | idem | Entreprise européenne, hébergement UE possible **[à vérifier]** | Régions Google Cloud au choix **[à vérifier]** |
| Politique sur les données soumises | Conditions API à lire (usage pour l'entraînement) **[à vérifier]** | idem | idem | idem |
| Qualité en français | Très bonne **[à vérifier]** | Très bonne | Très bonne (origine francophone) | Bonne |
| Coût | Au volume de texte, modèles de tailles différentes **[à vérifier]** | idem | idem | idem |
| Intégration NÉVARYS | Adaptateur `NEVARYS_IA_ADAPTATEUR` à écrire (interface prévue, **aucun code d'appel** aujourd'hui) | idem | idem | idem |
| Points d'attention | Plafond de dépense mensuel à configurer | idem | idem | idem |

### 3.4 Implications techniques

- Hôte sortant à ouvrir dans la liste blanche ; clé API dans `web.env` ; plafond de dépense journalier côté NÉVARYS **et** côté prestataire.
- Contrat de sortie strict (texte seul, longueur bornée), **échappement systématique** à l'affichage (la CSP `'self'` reste inchangée).
- Aucune donnée personnelle dans les invites ; journal des requêtes sans contenu sensible.
- Tests : adaptateur `simule` déterministe dans toute la suite.

### 3.5 Recommandation provisoire

**Ne rien activer pour l'instant.** Si le propriétaire souhaite une aide à la rédaction : démarrer par le cas d'usage 1, avec un seul prestataire, après vérification de la disponibilité au Cameroun, des conditions sur les données et d'un plafond de dépense.

---

## 4. Notifications push (application mobile)

### 4.1 Besoin NÉVARYS

Notifications d'état de commande, réponse de la messagerie, offres (avec consentement), rappel d'échéance de Box. L'application est en Expo / React Native. **Aucun fournisseur n'est activé et aucune APK n'est reconstruite ni publiée sans autorisation distincte du propriétaire.**

### 4.2 Comparatif

| Critère | Expo Push Service | Firebase Cloud Messaging (FCM) direct | OneSignal | Notification Hubs / autres |
|---|---|---|---|---|
| Principe | Service d'Expo qui relaie vers FCM (Android) et APNs (iOS) | Service Google pour Android (et iOS via APNs) | Plateforme tierce de gestion de campagnes | Services cloud génériques |
| Coût d'envoi | Gratuit avec limites de débit **[à vérifier]** | Gratuit **[à vérifier]** | Offre gratuite + forfaits **[à vérifier]** | Variable **[à vérifier]** |
| Prérequis Android | Projet Firebase + clé de serveur FCM/identifiants **[stable]** | idem **[stable]** | idem **[stable]** | idem |
| Prérequis iOS | **Compte Apple Developer payant (annuel)**, clé APNs **[stable]** | idem **[stable]** | idem **[stable]** | idem |
| Publication Android | Compte Google Play (paiement unique) **[stable]** pour publier ; l'APK de recette peut circuler hors store | idem | idem | idem |
| Disponibilité au Cameroun | Services mondiaux ; création de compte et paiement à vérifier | idem | idem | idem |
| Données | Jetons d'appareil (identifiants techniques) transitent par le prestataire | idem | idem + données de profil si envoyées | idem |
| Intégration NÉVARYS | Jeton d'appareil stocké côté serveur (modèle à créer), envoi **via la file sortante** | idem | idem | idem |
| Points d'attention | Limites sur les appareils réels (les téléphones sans Google Play Services ne reçoivent pas FCM) | idem | Dépendance à un tiers de plus | — |

### 4.3 Implications techniques

- Modèle `AppareilPush` (jeton, plate-forme, consentement, dernière activité) et révocation à la déconnexion.
- Envoi uniquement pour des événements déjà notifiés en interne (D10) : la notification interne reste la **source de vérité**, le push n'est qu'un canal de plus.
- Préférences par type (commande, messagerie, offres) et **consentement distinct** pour les offres.
- Reconstruction de l'APK avec les identifiants du projet : **soumise à autorisation distincte**.
- Tests sur appareils Android et iOS réels : plan de recette préparé dans le lot D18/L8.

### 4.4 Recommandation provisoire

**Expo Push Service** (cohérent avec la pile Expo/React Native, aucun SDK natif supplémentaire) pour la recette, **à confirmer** après vérification des limites et de la fiabilité sur les appareils camerounais courants. L'iOS exige un compte Apple Developer payant : à décider selon la part réelle d'utilisateurs iOS. Android d'abord.

---

## 5. Prochaines décisions attendues du propriétaire

| # | Décision | Pré-requis côté propriétaire | Effet |
|---|---|---|---|
| 1 | Choix du prestataire SMTP de recette | Compte et domaine d'envoi, accès DNS | Active les e-mails transactionnels réels (après recette) |
| 2 | Choix du prestataire SMTP de production | Résultat de la recette et coût réel | Idem |
| 3 | Souhait d'une IA d'assistance rédactionnelle (oui/non) | Politique sur les données, plafond de dépense | Écriture d'un adaptateur ; sinon rien |
| 4 | Fournisseur push et plate-formes ciblées (Android seul ou + iOS) | Projet Firebase, éventuel compte Apple Developer | Adaptateur push + reconstruction d'APK (autorisation distincte) |

Aucune de ces décisions n'est nécessaire pour poursuivre la production des 344 éléments : les parties indépendantes sont construites avec les adaptateurs simulés.
