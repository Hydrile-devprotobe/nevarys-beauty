# R5 — Centre d'appels, CRM et commerce conversationnel (NÉVARYS BEAUTY)

> **Statut : 16 pages réellement ouvertes et lues, issues de 10 organismes distincts.**
> Plusieurs pages viennent du même organisme : CNIL (3), OWASP (2), Meta/WhatsApp (3), Baymard (2). Ces pages ne comptent **pas** comme des sources indépendantes entre elles.
> Plusieurs thèmes de la question restent **sans source lue** :
> - speed-to-lead ;
> - nombre et espacement des tentatives ;
> - verrouillage par agent ;
> - doublons ;
> - indicateurs de joignabilité.
>
> Pour ces thèmes, les recommandations sont des **choix de conception**, signalés comme tels.

---

## 1. Mission et méthode

- **Date** : 2026-12-04.
- **Contexte** : NÉVARYS BEAUTY (cosmétiques, Cameroun). Le client réserve un article sans payer, l'équipe le rappelle pour confirmer, puis une commande est créée. La file de rappels s'appelle « WORKSHOP ».
- **Question** : quelles sont les pratiques établies sur les points suivants : file priorisée par échéance, délai de premier rappel, tentatives, joint / injoignable, attribution par agent, notes minimales, horaires et jours fermés, script de confirmation (accord explicite sur le total et les frais de livraison), WhatsApp manuel au Cameroun, doublons sans fusion automatique, vérification d'identité, indicateurs.
- **Périmètre réseau** : seuls les domaines autorisés par l'environnement ont été consultés, sans aucun contournement :
  - CNIL, OWASP, NIST (www.nist.gov) ;
  - developers.facebook.com, faq.whatsapp.com ;
  - datareportal.com, itu.int, worldbank.org ;
  - design-system.service.gov.uk, nngroup.com, baymard.com ;
  - antic.cm, art.cm, minpostel.gov.cm, afapdp.org.
- **Procédure** :
  1. Recherche web restreinte à ces domaines.
  2. Ouverture de chaque page.
  3. Extraction de passages. Les extraits sont rendus par un outil de lecture automatique : les citations sont fidèles à ce que l'outil a restitué, mais elles n'ont pas été relues dans un navigateur.
  4. Une page n'est comptée comme « lue » que si au moins un passage de fond en a été extrait.
- **Première exécution** (même jour) : 0 source lue. Les domaines hbr.org, cnil.fr (sans www), economie.gouv.fr et journals.ufs.ac.za étaient bloqués. Ils restent non lus (§3).

## 2. Sources lues (16 pages, 10 organismes)

Types de sources :
- **INST** : institutionnel ou normatif ;
- **COM** : éditeur ou acteur à intérêt commercial ;
- **REF** : référentiel technique communautaire ;
- **ÉTUDE** : cabinet de recherche privé (vend ses services, donc intérêt commercial indirect).

### S1 — CNIL : prospection commerciale par téléphone
- **URL** : https://www.cnil.fr/fr/prospection-commerciale-par-telephone-hors-automate-dappel-quelles-sont-les-regles
- **Organisme et date** : CNIL (France), page du 10 juin 2026. **Type** : INST.
- **Passages lus** :
  - « du lundi au vendredi, de 10 heures à 13 heures et de 14 heures à 20 heures », et pas « les samedis, dimanches, et jours fériés », sauf consentement.
  - « Un professionnel peut appeler un consommateur sans son consentement préalable si l'appel porte sur un contrat en cours. »
  - Pour un appel demandé par le consommateur : « l'objet de l'appel est limité aux biens ou services pour lesquels le consommateur a demandé à être appelé ». Délai cité : « dans un délai de 5 jours ouvrables ».
- **Limites** : droit **français**, qui ne s'applique pas au Cameroun. La page lue ne donne pas de plafond de tentatives : aucun chiffre de fréquence n'a été vérifié.
- **Application** : repère de bonne pratique. Le rappel d'une réservation correspond au cas « appel sollicité ou lié à une transaction ». Son objet doit rester limité à la réservation, sans vente additionnelle non demandée. Les horaires et jours fermés doivent être bornés.

### S2 — CNIL : zones bloc-notes et commentaires
- **URL** : https://www.cnil.fr/fr/zones-bloc-note-et-commentaires-les-bons-reflexes-pour-ne-pas-deraper
- **Organisme et date** : CNIL, 28 février 2019. **Type** : INST. **Dépendance** : même organisme que S1 et S3.
- **Passages lus** :
  - « favoriser l'utilisation de menus déroulants proposant des appréciations objectives ».
  - « la personne concernée peut à tout moment exercer son droit d'accès et lire ces commentaires ».
  - « ne pas préciser la pathologie précise affectant la personne concernée ».
- **Limites** : page ancienne (2019), cadre RGPD.
- **Application** : notes courtes, factuelles et non sensibles. Pour un vendeur de cosmétiques, ne pas noter d'informations sur la peau, les allergies ou la santé. Préférer des listes de motifs à du texte libre.

### S3 — CNIL : questions-réponses sur les référentiels « gestion des activités commerciales »
- **URL** : https://www.cnil.fr/fr/questions-reponses-sur-les-referentiels-relatifs-la-gestion-des-activites-commerciales-et-des
- **Organisme et date** : CNIL, 28 janvier 2022. **Type** : INST. **Dépendance** : CNIL.
- **Passages lus** :
  - Clients : données conservées « pendant la relation commerciale », puis « trois ans à compter de la fin de la relation commerciale ». Prospects : « trois ans à compter de leur collecte ».
  - « Les référentiels ne sont pas contraignants. » et « il faut justifier de ses écarts ».
  - « minimiser les données ».
- **Limites** : France. Ce sont des recommandations, non transposables telles quelles au Cameroun.
- **Application** : prévoir une durée de conservation explicite et une purge des réservations non abouties. La durée est à fixer avec un juriste camerounais.

### S4 — OWASP : Forgot Password Cheat Sheet
- **URL** : https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html
- **Organisme et date** : OWASP Foundation, page vivante sans date relevée. **Type** : REF.
- **Passages lus** :
  - « Security questions should not be used as the sole mechanism for resetting passwords », car « their answers frequently being easily guessable or obtainable by attackers ».
  - « Return a consistent message for both existent and non-existent accounts. »
  - « Use a side-channel to communicate the method to reset their password. »
- **Limites** : porte sur la réinitialisation de mot de passe en ligne, pas sur un appel téléphonique. L'application au cas présent est une **transposition**.
- **Application** : une information partielle ou devinable (4 derniers chiffres, prénom) ne suffit pas. Il faut passer par un canal déjà enregistré, par exemple rappeler le numéro de la fiche. Il ne faut pas révéler si un numéro existe dans la base.

### S5 — OWASP : Authentication Cheat Sheet
- **URL** : https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- **Organisme et date** : OWASP, sans date relevée. **Type** : REF. **Dépendance** : même organisme que S4.
- **Passages lus** :
  - « an application must respond with a generic error message regardless of whether: » (le compte existe ou non).
  - « require the current credentials for an account before updating sensitive account information ».
  - Selon l'extrait restitué, les questions de sécurité ne sont pas acceptables pour une ré-authentification (référence ASVS 6.4.2). Ce point est une paraphrase de l'outil.
- **Limites** : contexte applicatif web, transposition.
- **Application** : changer l'adresse ou le numéro d'un client à la demande d'un appelant est une opération sensible. Il faut d'abord vérifier l'appelant par le canal enregistré.

### S6 — NIST : projet SP 800-63 Digital Identity Guidelines
- **URL** : https://www.nist.gov/identity-access-management/projects/nist-special-publication-800-63-digital-identity-guidelines
- **Organisme et date** : NIST (États-Unis), créée le 27 janvier 2020, mise à jour le 30 septembre 2025. **Type** : INST.
- **Passages lus** :
  - « The new guidelines explain the process and technical requirements for meeting digital identity assurance levels ».
  - La suite comprend 800-63A (Enrollment and Identity Proofing), 800-63B (Authentication) et 800-63C (Federation).
  - La révision 4 « has been published ».
- **Limites** : page de présentation seulement. Le texte de 800-63B (pages.nist.gov) n'a pas pu être ouvert, car le domaine était bloqué. **Aucune règle de 800-63 sur les connaissances partielles n'a été vérifiée.**
- **Application** : cadre de référence sur les niveaux de garantie d'identité. Ne fonde aucune règle à elle seule.

### S7 — Meta for Developers : « Get opt-in for WhatsApp »
- **URL** : https://developers.facebook.com/docs/whatsapp/overview/getting-opt-in
- **Organisme et date** : Meta, sans date ; renvoie à la politique WhatsApp Business de novembre 2024. **Type** : COM (éditeur de la plateforme).
- **Passages lus** :
  - « Businesses must clearly state that a person is opting in to receive communication from the business. »
  - « Businesses must clearly state the business's name that a person is opting in to receive messages from. »
  - « Businesses must comply with applicable law. »
- **Limites** : la page porte sur l'API WhatsApp Business (Cloud API), pas sur l'application manuelle. Elle reste un indicateur de l'attente de la plateforme.
- **Application** : le formulaire de réservation doit indiquer clairement que NÉVARYS pourra recontacter le client par téléphone ou WhatsApp au sujet de cette réservation.

### S8 — WhatsApp Help Center : « How to use quick replies »
- **URL** : https://faq.whatsapp.com/1791149784551042/?cms_platform=android
- **Organisme** : WhatsApp (Meta). Date non relevée. **Type** : COM. **Dépendance** : Meta (S7, S9).
- **Passages lus** :
  - « you can create shortcuts for the messages you frequently send to your customers ».
  - « The maximum number of stored quick replies allowed is 50. »
  - « You cannot recover a deleted quick reply ».
- **Limites** : fonctionnalités susceptibles de changer.
- **Application** : les modèles de message de confirmation peuvent être tenus en réponses rapides dans l'application WhatsApp Business. Garder une copie de référence hors de WhatsApp, puisqu'une réponse supprimée est perdue.

### S9 — WhatsApp Help Center : « Business Features »
- **URL** : https://faq.whatsapp.com/825930685527017
- **Organisme** : WhatsApp (Meta). **Type** : COM. **Dépendance** : Meta.
- **Passages lus** :
  - « Create a catalog to showcase your products and services. »
  - L'application inclut des « special tools to automate, sort, and quickly respond to messages ».
- **Limites** : page restituée de façon tronquée.
- **Application** : l'application propose de l'automatisation. Le choix de NÉVARYS d'un **usage manuel** est donc une décision interne, pas une contrainte technique.

### S10 — DataReportal : « Digital 2026: Cameroon »
- **URL** : https://datareportal.com/reports/digital-2026-cameroon
- **Auteur et date** : Simon Kemp (Kepios), 8 novembre 2025. **Type** : ÉTUDE / statistiques secondaires. Les chiffres agrègent d'autres sources, dont GSMA Intelligence.
- **Passages lus** :
  - « There were 12.6 million individuals using the internet in Cameroon at the end of 2025 ».
  - « A total of 29.0 million cellular mobile connections were active in Cameroon in late 2025 ».
  - « there were 5.90 million active social media user identities in Cameroon in October 2025 ».
- **Limites signalées par l'auteur** :
  - une connexion n'est pas une personne (multi-SIM, connexions voix/SMS seules) ;
  - les chiffres d'internet sont publiés avec retard ;
  - la page ne donne **aucun chiffre WhatsApp** pour le Cameroun.
- **Application** : il y a beaucoup plus de connexions mobiles que d'internautes. Une partie des clients pourrait être joignable par appel mais pas par WhatsApp : le téléphone doit rester le canal principal. C'est une hypothèse, à vérifier sur les données de NÉVARYS.

### S11 — UIT : Facts and Figures 2025, « Subscriptions »
- **URL** : https://www.itu.int/itu-d/reports/statistics/2025/10/15/ff25-subscriptions/
- **Organisme et date** : Union internationale des télécommunications, 15 octobre 2025 (d'après l'URL). **Type** : INST.
- **Passages lus** :
  - « Africa where there are 92 subscriptions per 100 inhabitants » (cellulaire mobile).
  - « 56 mobile broadband subscriptions per 100 inhabitants in Africa ».
  - « many individuals hold multiple subscriptions, and some subscriptions belong to connected devices rather than individuals ».
- **Limites** : chiffres pour l'Afrique entière, pas pour le Cameroun.
- **Application** : confirme, à l'échelle régionale, l'écart entre abonnements mobiles et haut débit mobile. Triangule S10 sur ce point.

### S12 — Banque mondiale : The Global Findex Database 2025
- **URL** : https://www.worldbank.org/en/publication/globalfindex
- **Organisme** : Banque mondiale. Page sans date ; élément le plus récent daté du 22 juin 2026. **Type** : INST.
- **Passages lus** :
  - « 84% of adults in LMICs own a mobile phone and 3 billion have smartphones. »
  - « 79% of adults globally now have an account. »
- **Limites** : la page ne donne aucun chiffre pour le Cameroun ni pour le mobile money en Afrique subsaharienne.
- **Application** : contexte général seulement. Possession d'un téléphone répandue, mais un smartphone n'est pas universel.

### S13 — GOV.UK Design System : « Check answers »
- **URL** : https://design-system.service.gov.uk/patterns/check-answers/
- **Organisme** : Government Digital Service (Royaume-Uni). Date de mise à jour non indiquée. **Type** : INST.
- **Passages lus** :
  - Placer la récapitulation « immediately before the confirmation screen ».
  - Elle permet de « reduce error rates as users are given a second chance to notice and correct errors before submitting data ».
  - « make it clear the transaction will not be complete until a user confirms their information is correct ».
- **Limites** : motif conçu pour des formulaires web publics, ici transposé à un script oral.
- **Application** : récapituler toute la commande avant la création, et dire clairement au client que rien n'est confirmé sans son accord.

### S14 — Nielsen Norman Group : « Confirmation Dialogs Can Prevent User Errors — If Not Overused »
- **URL** : https://www.nngroup.com/articles/confirmation-dialog/
- **Auteur et date** : Jakob Nielsen, 18 février 2018, revue le 7 août 2026. **Type** : ÉTUDE (cabinet de conseil).
- **Passages lus** :
  - « Use a confirmation dialog before committing to actions with serious consequences. »
  - « A confirmation dialog must restate the user's request and explain what the computer is about to do. »
  - « if you cry wolf too many times, people will stop paying attention to the question. »
- **Limites** : interfaces logicielles. Transposé ici à l'agent (dans l'outil) et au client (au téléphone).
- **Application** :
  - La confirmation doit **reformuler** précisément les articles, le total et la livraison, pas se limiter à « on valide ? ».
  - Dans l'outil, réserver les confirmations aux actions lourdes (création de commande, clôture « refus »), pas à chaque clic.

### S15 — Baymard Institute : « Reasons for Cart Abandonment »
- **URL** : https://baymard.com/blog/ecommerce-checkout-usability-report-and-benchmark
- **Auteur et date** : Christian Holst, publié le 21 septembre 2016, mis à jour le 2 février 2025. **Type** : ÉTUDE (cabinet commercial).
- **Passages lus** :
  - 42 % des acheteurs en ligne américains ont abandonné un panier parce qu'ils « just browsing / not ready to buy ».
  - 17 % l'ont abandonné pour un « too long / complicated checkout process ».
  - L'étude #GC050 porte sur des acheteurs **américains**.
- **Limites** :
  - population américaine, commerce en ligne avec paiement immédiat ;
  - taille d'échantillon de #GC050 non indiquée sur la page.
- **Application** : une partie des réservations sera « non prête à acheter ». Un refus ou un injoignable est un résultat normal, pas un échec de l'agent.

### S16 — Baymard Institute : « Cart Abandonment Rate: 50 Statistics »
- **URL** : https://baymard.com/lists/cart-abandonment-rate
- **Auteur et date** : Richard Lam, 28 octobre 2026. **Type** : ÉTUDE. **Dépendance** : même organisme et même étude que S15.
- **Passages lus** :
  - 40 % : « Extra costs too high (shipping, tax, fees) ».
  - 12 % : « I couldn't see / calculate total order cost up-front ».
  - 20 % : « Delivery was too slow ».
- **Limites** : acheteurs américains, taille d'échantillon non indiquée sur la page.
- **Application** : les frais de livraison découverts tardivement sont un motif d'abandon documenté, au moins aux États-Unis. Il faut annoncer les frais de livraison et le **total** de façon explicite et obtenir l'accord du client sur ce total.

## 3. Sources non lues

### 3.1 Tentatives d'ouverture en échec

| URL | Motif |
|-----|-------|
| https://hbr.org/2011/03/the-short-life-of-online-sales-leads | Domaine bloqué (1re exécution). Seule source repérée sur le speed-to-lead. |
| https://cnil.fr/... (sans www) ; https://www.economie.gouv.fr/dgccrf/faq-... | Domaines bloqués. La FAQ de la DGCCRF sur la fréquence des appels reste non lue. |
| https://journals.ufs.ac.za/index.php/com/article/view/9321 | Domaine bloqué. Étude WhatsApp Business chez des micro-commerçants sud-africains. |
| https://pages.nist.gov/800-63-4/sp800-63b.html | Domaine bloqué. Le texte de SP 800-63B reste non lu. |
| https://www.nist.gov/blogs/cybersecurity-insights/digital-identity-guidelines-revision-4-whats-new | 404. |
| https://www.cnil.fr/fr/reglementation/rgpd/minimisation-des-donnees ; https://www.cnil.fr/fr/les-zones-bloc-notes-et-commentaires-libres | 404 (URL devinées à tort, remplacées par S2). |
| https://faq.whatsapp.com/1132071067643034 | « Page not found ». |
| https://faq.whatsapp.com/3398508707096369/?cms_platform=android (labels) | Corps de page non restitué. Non compté. |
| https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-economy/sub-saharan-africa/ | HTTP 403. |
| https://www.antic.cm/images/docs/atelierprotectiondonnes2019/REGLEMENTATION%20ET%20PROTECTION%20DES%20DONNEES%20A%20CARACTERE%20PERSONNEL.pdf | PDF sans texte extractible. Non lu. |

### 3.2 Repérées, non ouvertes

| URL | Motif |
|-----|-------|
| https://www.minpostel.gov.cm/images/Les_textes/Lois/Loi_2010-012_cybersecurite_cybercriminalite.pdf | Loi camerounaise de 2010 sur la cybersécurité, non ouverte faute de temps. Le moteur de recherche lui attribue un article 47 sur le consentement, mais **non vérifié**. |
| https://www.cnil.fr/sites/default/files/atoms/files/referentiel_traitements-donnees-caractere-personnel_gestion-activites-commerciales.pdf | Couvert en partie par S3. |
| https://www.itu.int/dms_pub/itu-d/opb/ind/D-IND-ICT_MDD-2025-1-PDF-E.pdf | Index UIT 2025, ligne Cameroun non extraite. |

### 3.3 Non trouvées sur les domaines autorisés

- **Loi camerounaise n° 2024/017** (protection des données) : aucune page des sites antic.cm, art.cm, minpostel.gov.cm ou afapdp.org n'a été trouvée par la recherche. Son contenu reste **non lu**.
- **Speed-to-lead** : délai de premier rappel.
- **Nombre et espacement des tentatives**, statuts joint / injoignable.
- **Attribution et verrouillage** par agent.
- **Doublons sans fusion automatique**.
- **Indicateurs de centre d'appels** : taux de joignabilité, de contact avec la bonne personne, de confirmation.

## 4. Conclusions triangulées

| # | Conclusion | Sources (organismes indépendants) | Niveau |
|---|-----------|-----------------------------------|--------|
| C1 | **Confirmer explicitement avant de valider.** Récapituler les éléments (articles, total, livraison) et dire clairement que rien n'est conclu sans l'accord du client réduit les erreurs. | S13 (GDS), S14 (NN/g), S16 (Baymard) | **Triangulé (3 organismes)**. Contexte web, transposé au téléphone. |
| C2 | **Annoncer les frais de livraison et le total de façon explicite.** Les coûts additionnels et un total invisible sont des motifs d'abandon documentés. | S16 (Baymard), S13 (GDS, récapitulation), S14 (NN/g, reformuler la demande) | Triangulé sur le principe. **Les chiffres viennent d'un seul organisme (Baymard, États-Unis).** |
| C3 | **Minimiser les notes.** Champs objectifs plutôt que texte libre, pas de données de santé, la personne peut lire ses notes, durée de conservation définie. | S2 et S3 (CNIL) ; S7 (Meta : « comply with applicable law ») | **Non triangulé** : un seul organisme de fond (CNIL, cadre français/RGPD). |
| C4 | **Ne pas vérifier l'identité par une information partielle ou devinable.** Passer par un canal déjà enregistré et ne pas révéler l'existence d'un compte. | S4 et S5 (OWASP) ; S6 (NIST, cadre général seulement) | **Partiellement** : OWASP explicite (2 pages, même organisme). NIST lu en surface seulement. |
| C5 | **Borner les horaires d'appel et exclure les jours fermés. L'appel sollicité doit rester limité à son objet.** | S1 (CNIL) | **Non triangulé**, droit français. Simple repère. |
| C6 | **Garder le téléphone comme canal principal et WhatsApp comme canal d'appoint**, car beaucoup plus de connexions mobiles que d'usages internet ou haut débit. | S10 (DataReportal, Cameroun), S11 (UIT, Afrique), S12 (Banque mondiale, monde) | Triangulé sur l'**écart mobile / internet**. **Aucun chiffre WhatsApp Cameroun.** |
| C7 | **Recueillir un accord clair pour être recontacté par WhatsApp**, en nommant l'entreprise. | S7 (Meta) | Un seul organisme, de plus partie intéressée. |
| C8 | **L'usage manuel de WhatsApp est un choix interne** : l'application propose de l'automatisation. | S8, S9 (Meta) | Un seul organisme. Fait descriptif. |

## 5. Hypothèses et inconnues

**Faits établis (par les sources lues)** : C1, C2 (principe), C6 (écart mobile / internet) et C8. C3, C4, C5 et C7 reposent sur un seul organisme.

**Hypothèses locales (Cameroun), à valider :**

- **H1** : un client qui a réservé attend un rappel. Ce cas ressemble à l'« appel sollicité » du droit français (S1). Sa qualification juridique au Cameroun est **inconnue**.
- **H2** : la loi camerounaise n° 2024/017 impose finalité, minimisation et durée de conservation. C'est **présumé, non lu**.
- **H3** : une part des clients n'a pas WhatsApp ou pas de données mobiles en permanence (déduit de S10 et S11). C'est à mesurer sur les données de NÉVARYS.
- **H4** : le multi-SIM est fréquent (S10, S11 le mentionnent en général). Un même client peut donc apparaître sous plusieurs numéros, d'où un risque de **doublons légitimes**. Une fusion automatique par nom serait risquée.

**Inconnues (aucune source lue, aucun chiffre donné) :**

- délai optimal de premier rappel ;
- nombre et espacement efficaces des tentatives ;
- créneaux de meilleure joignabilité à Douala et Yaoundé ;
- jours fériés et usages horaires applicables à un appel commercial au Cameroun ;
- taux de joignabilité et de confirmation de référence ;
- exigences de l'APDP camerounaise ;
- contenu exact de SP 800-63B.

## 6. Recommandations pour la file WORKSHOP

Légende :
- **[S]** : recommandation appuyée sur une source lue ;
- **[C]** : choix de conception non sourcé, paramétrable.

**Aucune promesse de délai au client ; aucun objectif chiffré imposé.**

### 6.1 Priorisation et prochain rappel

- [C] La file est triée par `prochain_rappel_à` croissant, puis par ancienneté de la réservation. Les réservations jamais appelées passent en tête.
- [C] `prochain_rappel_à` est obligatoire après toute tentative sans issue finale. L'outil propose une valeur, que l'agent peut modifier.
- [C] Une réservation expirée sort de la file active avec le statut `expirée`.
- [S1, repère] Le délai de premier rappel est mesuré, mais aucun délai n'est promis. Le délai de 5 jours ouvrables cité par la CNIL est une règle française pour l'appel sollicité, pas une cible.

### 6.2 Attribution et prise en charge

- [C] Bouton « Prendre en charge » avec mise à jour conditionnelle côté serveur : la prise ne réussit que si le dossier est libre. Un seul agent à la fois.
- [C] Un second agent voit « Pris en charge par X depuis HH:MM ». Il peut seulement consulter le dossier.
- [C] Libération manuelle, ou automatique après une inactivité paramétrable. Toute réattribution est journalisée.

### 6.3 Tentatives, joint et injoignable

- [C] Résultats possibles d'une tentative :
  - `joint_confirmé` ;
  - `joint_refus` ;
  - `joint_rappeler` (créneau demandé par le client) ;
  - `injoignable` (pas de réponse, messagerie, éteint) ;
  - `numéro_invalide`.
- [C] Nombre maximal de tentatives et espacement minimal **paramétrables**, sans valeur par défaut imposée par une source. Après le maximum : `injoignable_clos`.
- [S1, repère] `joint_refus` : clôture et aucune relance. L'objet de l'appel reste limité à la réservation.
- [S15] Taux de refus et d'injoignables attendu non nul. Ne pas en faire un indicateur de faute individuelle.

### 6.4 Horaires (Africa/Douala)

- [C] Stockage en UTC, affichage en `Africa/Douala` (UTC+1, pas d'heure d'été).
- [S1, repère] Plages d'appel et jours fermés (dimanche, jours fériés) dans un **calendrier paramétrable**. Un prochain rappel hors plage est décalé à la prochaine ouverture.
- [C] Un créneau demandé explicitement par le client prime et est enregistré.

### 6.5 Script de confirmation

L'agent coche chaque étape dans l'outil :

1. [S4/S5] Identité : l'agent appelle le numéro enregistré, ou vérifie la référence de réservation **et** le numéro complet.
2. [S13] Récapitulatif : articles, quantités, prix unitaires.
3. [S16, S14] Annoncer **séparément** les frais de livraison, puis le **total en FCFA**.
4. Adresse ou zone de livraison et mode de paiement.
5. [S14] Question fermée qui reformule : « Vous confirmez la commande de [articles] pour un total de [X] FCFA, livraison comprise ? »
6. [S13] La commande n'est créée qu'après un **« oui » explicite**. L'outil journalise la case « accord explicite », l'agent et l'heure.
7. [C] Ne donner aucune date de livraison garantie.

### 6.6 WhatsApp (usage manuel)

- [S7] Le formulaire de réservation mentionne que NÉVARYS BEAUTY pourra recontacter le client par appel ou WhatsApp au sujet de cette réservation.
- [S8, C8] Modèles de messages en réponses rapides, envoyés manuellement. Aucune diffusion de masse ni automatisation depuis l'outil. Copie de référence des modèles conservée hors de WhatsApp.
- [S10, S11, H3] WhatsApp sert d'appoint (exemple : « injoignable, message WhatsApp envoyé »). Le téléphone reste le canal principal.
- [S2] L'outil enregistre seulement le canal et la date, pas le contenu de la conversation.

### 6.7 Fiche client minimale, doublons, vérification

- [S2, S3] Champs de la fiche :
  - nom d'usage ;
  - téléphone au format international ;
  - ville ou quartier de livraison ;
  - réservations et commandes liées ;
  - motif de résultat (liste) ;
  - note courte factuelle.
- [S2] Aucune donnée de peau, d'allergie ou de santé dans la fiche.
- [S3] Durée de conservation et purge définies, avec une valeur à fixer selon le droit camerounais (H2).
- [H4, C] Doublons : l'outil **signale** les fiches qui partagent le même numéro normalisé ou un nom proche. Il **ne fusionne jamais automatiquement**. Une fusion éventuelle est manuelle, motivée et journalisée.
- [S4, S5] Suivi de commande demandé par un appelant :
  - ne jamais se fier aux 4 derniers chiffres ni au seul prénom ;
  - exiger la référence de commande et le numéro complet, ou rappeler le numéro enregistré ;
  - réponse neutre si rien ne correspond (« je ne peux pas vous renseigner sur cette base »), sans confirmer l'existence d'une fiche ;
  - aucun changement d'adresse ni de numéro sans cette vérification.

### 6.8 Indicateurs (définitions, sans cible) [C]

- **Taux de joignabilité** = réservations avec au moins un résultat `joint_*` ÷ réservations traitées.
- **Taux de confirmation** = `joint_confirmé` ÷ réservations jointes.
- **Délai jusqu'au premier appel** : médiane, observée.
- **Nombre moyen de tentatives** jusqu'au résultat final.
- **Part de réservations expirées sans contact.**

## 7. Limites

- **16 pages lues, mais 10 organismes seulement.** Les dépendances (CNIL ×3, Meta ×3, OWASP ×2, Baymard ×2) réduisent la triangulation réelle.
- **Biais géographique** :
  - les sources normatives sont françaises (CNIL), britanniques (GDS) ou américaines (NIST) ;
  - les chiffres de comportement d'achat sont américains (Baymard) ;
  - seules S10 et, en partie, S11 portent sur le Cameroun ou l'Afrique.
- **Thèmes sans source lue** : speed-to-lead, tentatives, verrouillage, doublons, indicateurs. Les recommandations correspondantes sont marquées [C].
- **Intérêts commerciaux** : Meta (S7–S9) est partie intéressée ; Baymard et NN/g vendent du conseil.
- **Extraction automatique** : les citations sont fidèles à ce que l'outil de lecture a restitué, sans relecture manuelle dans un navigateur. Certaines pages ont été restituées tronquées (S9).
- **Droit camerounais non lu** (loi n° 2024/017, loi n° 2010/012). Une validation juridique locale est indispensable avant la mise en production.
