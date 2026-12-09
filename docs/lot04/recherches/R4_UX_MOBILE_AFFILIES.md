# R4 — UX mobile, accessibilité et usages au Cameroun pour un espace affilié

Projet : NÉVARYS BEAUTY (site BEAUTY, back-office WORKSHOP, Cameroun)
Lot : 04 — Recherches
Sous-spécialité : UX mobile, accessibilité et usages au Cameroun pour un espace affilié
Date de la recherche : 2026-12-08 et 2026-12-09
Nature : document de recherche uniquement. Aucun test humain n'a été réalisé ni simulé. Aucun fichier existant n'a été modifié.

---

## 1. Méthode et comptage

### 1.1 Question traitée

Comment concevoir, pour des personnes qui utilisent surtout un smartphone Android avec une connexion et un forfait de données limités, un espace affilié mobile-first sur le site BEAUTY ? Cet espace comprend les pages suivantes :

- candidature ;
- connexion ;
- statut de la candidature ;
- liens produits copiables et partageables **à la main** (WhatsApp, réseaux sociaux : aucun envoi automatique) ;
- statistiques agrégées des propres demandes et commandes de l'affilié, sans nom ni téléphone de client ;
- aide.

Contraintes produit rappelées : commissions et retraits **non activés** ; **aucun classement** ; thème Imperial Nocturne (fond violet nocturne, or champagne, Playfair et Manrope).

Ce document complète `docs/lot03/recherches/R4_UX_ACCESSIBILITE_MOBILE.md` (lu en entier). Les exigences A11Y-1 à A11Y-16 de ce lot (cibles 24/44 px, focus, reflow, contraste, libellés, performance, tests) **ne sont pas répétées** ; elles restent applicables. Les 23 sources du lot 03 ne sont pas recomptées ici.

### 1.2 Méthode

- Chaque page a été ouverte avec l'outil de récupération web de la session (WebFetch). Seules les pages effectivement chargées sont comptées comme « lues ».
- L'outil renvoie la réponse d'un modèle d'extraction appliqué à la page. Les passages entre guillemets sont ceux que cet outil a restitués comme textuels. Ils sont fidèles au sens, mais une relecture humaine mot à mot reste nécessaire avant toute citation contractuelle. Les passages en anglais sont cités en anglais et traduits ou résumés en français ailleurs dans le texte.
- Aucune restriction réseau n'a été contournée. Les hôtes refusés sont listés en section 3.
- Une page lue qui n'apporte **aucune donnée utile** est comptée comme lue mais signalée « faible » (S9, S17).
- Codes de statut : **[FAIT]** établi par une source lue ; **[HYP]** hypothèse à vérifier ; **[INC]** inconnue ; **[PROJET]** choix interne, non issu d'une source.

### 1.3 Bilan quantitatif

- **Sources nouvelles lues : 22 pages distinctes**, de 7 organismes : W3C/WAI (6 pages), Nielsen Norman Group (7), Google web.dev (3), Meta/WhatsApp (1), MDN/Mozilla (2), DataReportal/Kepios (1), Banque mondiale (2).
- **Objectif de dix sources lues : atteint**, avec deux réserves :
  - deux de ces pages sont « faibles » (S9 et S17, aucun chiffre ni règle exploitable) ; il reste donc **20 pages avec un contenu utilisé** ;
  - plusieurs thèmes demandés n'ont **aucune source lue** (conception de programmes d'affiliation, données Mobile Money du Cameroun, régulateur sur la mention de partenariat, français clair). Voir sections 3 et 6.
- **Hôtes refusés ou non résolus : 15 hôtes**, détaillés en section 3.

---

## 2. Fiches des sources lues

Format : URL, organisme et auteur, date, passages lus, indépendance, limites, application. Tous les passages ont été lus les 2026-12-08 ou 2026-12-09.

### S1 — WCAG 2.2, critère 3.3.8 Accessible Authentication (Minimum)

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html
- **Organisme** : W3C / WAI
- **Date** : « Updated 06 September 2026 »
- **Niveau** : AA
- **Passages lus** :
  - « A cognitive function test (such as remembering a password or solving a puzzle) is not required for any step » du processus d'authentification, sauf alternative, mécanisme d'aide, reconnaissance d'objet ou contenu personnel ;
  - « Remembering a site-specific password is a cognitive function test. » ;
  - le critère demande la « support for password entry by password managers to reduce memory need » ;
  - « Copy and paste can be relied on to avoid transcription. »
- **Indépendance** : autorité normative unique pour WCAG.
- **Limites** : le texte est général ; il ne dit pas quelle méthode de connexion choisir.
- **Application** : la page de connexion doit accepter le gestionnaire de mots de passe et le collage, et ne pas exiger de recopier un code affiché (pas de CAPTCHA à saisir de mémoire). Un lien de connexion à usage unique ou un code reçu par SMS ou WhatsApp, collable, est compatible ; à valider avec la spécification sécurité du lot.

### S2 — WCAG 2.2, critère 3.3.7 Redundant Entry

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html
- **Organisme** : W3C / WAI
- **Date** : « Updated 17 September 2025 »
- **Niveau** : A
- **Passages lus** : l'information déjà saisie dans le même processus doit être « auto-populated, or available for the user to select » ; « Don't ask for the same information twice in the same activity. »
- **Indépendance** : autorité normative unique.
- **Limites** : le critère vise un même processus ; il ne dit rien de la candidature qui se déroule sur plusieurs jours.
- **Application** : dans la candidature, ne jamais redemander le téléphone ou le prénom saisis plus haut ; proposer un écran de relecture au lieu d'une ressaisie. Pas de champ « confirmer le numéro » : un écran récapitulatif suffit.

### S3 — WCAG 2.2, critère 3.2.6 Consistent Help

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/consistent-help.html
- **Organisme** : W3C / WAI
- **Date** : « Updated 16 November 2026 »
- **Niveau** : A
- **Passages lus** : les mécanismes d'aide répétés « occur in the same order relative to other page content, unless a change is initiated by the user » ; « Put help in the same place when it is on multiple pages. »
- **Indépendance** : autorité normative unique.
- **Limites** : le critère ne fixe pas la forme de l'aide.
- **Application** : le lien « Aide » et le contact (WhatsApp ou téléphone de la boutique) occupent la même place sur toutes les pages de l'espace affilié, y compris sur la page d'erreur.

### S4 — WCAG 2.2, critère 3.3.1 Error Identification

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html
- **Organisme** : W3C / WAI
- **Date** : « Updated 02 November 2026 »
- **Niveau** : A
- **Passages lus** : « If an input error is automatically detected, the item that is in error is identified and the error is described to the user in text. » ; « This criterion does not mandate any particular way in which errors should be displayed. »
- **Indépendance** : autorité normative unique.
- **Limites** : le critère impose le texte, pas la formulation ni le placement.
- **Application** : chaque erreur est décrite en texte, avec le champ désigné. Le détail de la formulation vient de S12 (NN/g) et de S7 (COGA).

### S5 — W3C, Making Content Usable for People with Cognitive and Learning Disabilities (COGA)

- **URL** : https://www.w3.org/TR/coga-usable/
- **Organisme** : W3C, Cognitive and Learning Disabilities Accessibility Task Force
- **Date** : Note du groupe de travail, 29 avril 2021
- **Passages lus** (première partie de la page seulement, environ 100 000 caractères sur 470 000) :
  - « People with language related disabilities may need simple clear language and instructions. » ;
  - « I need an easy to understand, short summary for long pieces of content » ;
  - « When errors occur, make it easy for the user to correct them. » ;
  - « I do not want a session to timeout while I try to find the information needed » ;
  - « I need clear labels, step-by-step instructions, and clear error messages, so I know exactly what to do. »
- **Indépendance** : même organisme que S1 à S4, mais document de lignes directrices non normatif.
- **Limites** : une Note de groupe de travail n'a pas valeur de norme ; la majeure partie du document n'a pas été lue ; aucun contexte africain ou francophone.
- **Application** : une étape par écran pour la candidature, étapes numérotées (« Étape 2 sur 4 »), pas de limite de temps de session pendant la saisie, brouillon conservé, résumé court en tête d'écran d'aide.

### S6 — W3C, Involving Users in Evaluating Web Accessibility

- **URL** : https://www.w3.org/WAI/test-evaluate/involving-users/
- **Organisme** : W3C / WAI
- **Date** : mise à jour le 1er juin 2021 ; liens mis à jour le 30 avril 2024 ; première publication novembre 2005
- **Passages lus** :
  - « Evaluating with users with disabilities and with older users identifies usability issues » ;
  - « Conducting informal evaluations throughout development is more effective than only formal usability testing » ;
  - « Avoid assuming that input from one person with a disability applies to all people with disabilities. » ;
  - « Yet that alone cannot determine if a website is accessible. »
  - La page ne donne **aucun nombre** de participants (« a few people with disabilities » ; les résultats de « only a couple of people » ne se généralisent pas) et **ne traite pas** du consentement.
- **Indépendance** : même organisme que S1 à S5 ; point de vue d'organisme de normalisation.
- **Limites** : aucun effectif, aucun consentement. Le consentement et l'effectif restent appuyés sur NN/g (lot 03, S16 et S19).
- **Application** : le protocole de la section 7 inclut des personnes ayant des besoins d'accessibilité et ne généralise pas à partir d'une seule personne.

### S7 — NN/g, « Designing Empty States in Complex Applications: 3 Guidelines »

- **URL** : https://www.nngroup.com/articles/empty-state-interface-design/
- **Organisme** : Nielsen Norman Group — Kate Kaplan
- **Date** : 19 septembre 2021
- **Passages lus** :
  - « Totally empty states cause confusion about how and whether the system is working. » ;
  - « Do not default to totally empty states. » ;
  - « Empty states present an opportunity to provide contextual help relevant to the user's task. » ;
  - « Tell the user what could be displayed, and how to populate the area with that content. »
- **Indépendance** : cabinet de recherche UX commercial, indépendant du W3C et de Google.
- **Limites** : l'article traite des applications complexes (tableaux de bord professionnels), pas d'un espace affilié ; aucune donnée locale. Source unique sur les états vides.
- **Application** : l'écran de statistiques d'une nouvelle affiliée contient zéro partout. Il doit expliquer quoi y apparaîtra et comment (« copiez un lien, partagez-le »), jamais un tableau vide ni des zéros sans explication.

### S8 — NN/g, « A Checklist for Designing Mobile Input Fields »

- **URL** : https://www.nngroup.com/articles/mobile-input-checklist/
- **Organisme** : Nielsen Norman Group — Raluca Budiu
- **Date** : 14 juin 2015
- **Passages lus** :
  - « Is this field absolutely necessary? » ;
  - « What is the right keyboard for this field? » ;
  - « Do you allow users to enter it in whatever format they like? » ;
  - « Can you make suggestions/autocomplete based on the first letters typed? » ;
  - « Can you use the phone features (camera, GPS, voice, contacts ) to populate it? »
- **Indépendance** : indépendant ; même organisme que S7, S10 à S14.
- **Limites** : article de 2015 ; ne traite ni de l'accessibilité ni des usages africains. L'URL initialement visée (`mobile-forms-design`) a renvoyé une erreur 404 ; c'est cette page qui a été lue à la place.
- **Application** : candidature réduite aux champs indispensables (voir 5.1) ; `type="tel"` et `inputmode="tel"` pour le téléphone ; accepter les espaces et le préfixe +237 dans le numéro et normaliser côté serveur ; `autocomplete` adapté (`given-name`, `tel`).

### S9 — Banque mondiale, Global Findex (page de présentation)

- **URL** : https://www.worldbank.org/en/publication/globalfindex
- **Organisme** : Banque mondiale
- **Date** : aucune date de publication relevée ; le contenu le plus récent cité est un billet du 22 juin 2026
- **Passages lus** : « The Global Findex 2025 introduces the Digital Connectivity Tracker » ; « mobile money and digitally enabled accounts » ; « 40% of adults in developing economies saved in a financial account in 2024 » ; 79 % des adultes dans le monde auraient un compte.
- **Indépendance** : institution multilatérale, indépendante du produit.
- **Limites** : **source faible**. La page ne contient **aucun chiffre pour le Cameroun** ni pour l'Afrique subsaharienne, et aucune donnée sur l'usage du Mobile Money camerounais. Les notes régionales liées n'ont pas été ouvertes.
- **Application** : aucune donnée utilisable. Elle ne soutient que l'idée générale que le Mobile Money est un sujet de mesure de la Banque mondiale. Voir inconnues [INC] en 5.

### S10 — NN/g, « Dashboards: Making Charts and Graphs Easier to Understand »

- **URL** : https://www.nngroup.com/articles/dashboards-preattentive/
- **Organisme** : Nielsen Norman Group — Page Laubheimer
- **Date** : 18 juin 2017
- **Passages lus** :
  - « Dashboards are focused on a single task: communicating critical information. » ;
  - « Their goal is not to facilitate exploration; instead, they provide information that can be consumed fast. » ;
  - « [C]olor should not be used to communicate information about quantitative values or magnitude. » ;
  - « 3D bar charts are also more difficult to properly interpret than their 2D counterparts. »
- **Indépendance** : indépendant ; même organisme que S7, S8.
- **Limites** : article de 2017 centré sur les graphiques ; rien sur la vie privée ni sur l'affiliation ; l'URL `dashboard-design` a renvoyé une erreur 404 et n'est pas comptée.
- **Application** : l'écran de statistiques affiche quelques nombres lisibles d'un coup d'œil (demandes, commandes, période), pas de graphique 3D, et la couleur ne porte jamais seule l'information (cohérent avec A11Y-9). Pas de diagramme complexe sur un petit écran.

### S11 — NN/g, « 10 Usability Heuristics for User Interface Design »

- **URL** : https://www.nngroup.com/articles/ten-usability-heuristics/
- **Organisme** : Nielsen Norman Group — Jakob Nielsen
- **Date** : publié le 24 avril 1994 ; dernière revue le 30 janvier 2024
- **Passages lus** : visibilité de l'état du système (« keep users informed about what is going on ») ; adéquation avec le monde réel (« Follow real-world conventions ») ; prévention des erreurs (« the best designs carefully prevent problems from occurring in the first place ») ; aide (« It's best if the system doesn't need any additional explanation »).
- **Indépendance** : même organisme que S7 ; référence très répandue mais générale.
- **Limites** : principes généraux sans mesure ; ancienneté.
- **Application** : le statut de la candidature est toujours visible et daté (« Reçue le … ») ; vocabulaire de la boutique, pas de jargon d'affiliation anglais.

### S12 — NN/g, « Error-Message Guidelines »

- **URL** : https://www.nngroup.com/articles/error-message-guidelines/
- **Organisme** : Nielsen Norman Group — Tim Neusesser et Evan Sunwall
- **Date** : 14 mai 2023
- **Passages lus** : « Error messages must present themselves noticeably and recognizably to users. » ; « Display the error message close to the error's source. » ; « Merely stating the problem is also not enough; offer some potential remedies. » ; « Don't use phrasing that blames users or implies they are doing something wrong. »
- **Indépendance** : indépendant ; concordant avec S4 (W3C) et S5 (COGA).
- **Limites** : exemples anglophones ; pas de test sur réseaux instables.
- **Application** : messages d'erreur en français courant, près du champ, avec une action de réparation et sans ton accusateur (voir 5.5).

### S13 — NN/g, « Plain Language Is for Everyone, Even Experts »

- **URL** : https://www.nngroup.com/articles/plain-language-experts/
- **Organisme** : Nielsen Norman Group — Hoa Loranger
- **Date** : 8 octobre 2017
- **Passages lus** : « Plain language removes barriers between you and your readers. » ; « Use words that are simple and familiar to your audience instead of fancy or complicated words that confuse readers. » ; « No one has ever complained that a text was too easy to understand. » ; « When you write for everyone, you write for no one » (cité parmi les passages restitués par l'outil, à lire dans son contexte).
- **Indépendance** : indépendant ; concordant avec S5 (COGA).
- **Limites** : texte anglais ; **aucune règle propre au français** ni au français camerounais ; aucune mesure de compréhension locale. Les sources françaises visées (DSFR, FALC) étaient inaccessibles.
- **Application** : mots simples et familiers, phrases courtes ; les libellés de la section 5 sont des **propositions à tester**, pas des textes validés.

### S14 — NN/g, « Deceptive Patterns in UX: How to Recognize and Avoid Them »

- **URL** : https://www.nngroup.com/articles/deceptive-patterns/
- **Organisme** : Nielsen Norman Group — Maria Rosala
- **Date** : 1er décembre 2023
- **Passages lus** :
  - « a design pattern that prompts users to take an action that benefits the company employing the pattern » ;
  - « Deceptive patterns are designs that force the user to take an action that is not in their best interest. » ;
  - « Deceptive patterns harm users by causing financial loss, loss of privacy, and legal control. » ;
  - ces patterns sont « more likely to be successful with vulnerable users ».
- **Indépendance** : indépendant ; source unique sur l'éthique du design dans ce dossier.
- **Limites** : l'article ne traite ni de l'affiliation, ni de la mention de partenariat, ni des classements. Il ne dit pas lui-même que l'érosion de la confiance est un effet ; c'est une inférence du dossier. Aucun texte réglementaire (FTC, DGCCRF, CMA) n'a pu être lu.
- **Application** : justifie l'absence de compteur de pression, de solde fictif ou de classement qui pousserait à recruter ou à surpromouvoir. C'est un **principe de conception**, pas une analyse juridique.

### S15 — web.dev, « Web apps can use the same system-provided share capabilities… » (Web Share API)

- **URL** : https://web.dev/articles/web-share
- **Organisme** : Google / web.dev — Joe Medley
- **Date** : non indiquée dans le texte restitué
- **Passages lus** : l'API « must be invoked in response to a user action such as a click » ; elle « can only be used on a site that is accessed via HTTPS » ; pour des fichiers, « first test for and call `navigator.canShare()` » ; il est recommandé d'utiliser la détection de fonctionnalité. L'article **ne mentionne pas** AbortError.
- **Indépendance** : Google ; confirmé par MDN (S16), qui est indépendant de Google.
- **Limites** : la date n'a pas été relevée ; article orienté développeur.
- **Application** : le bouton « Partager » n'apparaît que si `navigator.share` existe ; sinon seuls « Copier le lien » et « Ouvrir WhatsApp » restent. L'appel part d'un geste explicite de l'affiliée, jamais automatiquement.

### S16 — MDN, `Navigator.share()`

- **URL** : https://developer.mozilla.org/en-US/docs/Web/API/Navigator/share
- **Organisme** : MDN Web Docs (Mozilla et contributeurs)
- **Date** : dernière modification le 16 juillet 2026
- **Passages lus** : « This feature is available only in secure contexts (HTTPS) » ; « This method requires that the current document have the web-share Permissions Policy and transient activation. » ; `NotAllowedError` si la fenêtre n'a pas d'activation transitoire ; `AbortError` : « The user canceled the share operation or there are no share targets available. »
- **Indépendance** : Mozilla ; concordant avec S15 sur HTTPS et le geste utilisateur, et complète sur AbortError.
- **Limites** : la page n'a pas été lue pour le tableau de compatibilité des navigateurs ; la prise en charge sur les navigateurs Android courants au Cameroun n'est pas établie ici.
- **Application** : l'annulation par l'utilisatrice (AbortError) n'est **pas une erreur** à afficher ; aucun message rouge. Les autres échecs ramènent vers « Copier le lien ».

### S17 — MDN, `Clipboard.writeText()`

- **URL** : https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/writeText
- **Organisme** : MDN Web Docs
- **Date** : dernière modification le 30 novembre 2025
- **Passages lus** : « Writing to the clipboard can only be done in a secure context. » ; la méthode renvoie une promesse ; `NotAllowedError` si l'écriture n'est pas autorisée. La page **ne traite pas** en détail l'activation par l'utilisateur ni les permissions.
- **Indépendance** : source unique pour la copie.
- **Limites** : les règles d'activation et de permission sont renvoyées à une autre page non lue. Le comportement sur les navigateurs Android modestes n'a pas été testé.
- **Application** : le bouton « Copier le lien » exige HTTPS, traite le rejet de la promesse, et propose en repli un champ en lecture seule dont le texte se sélectionne d'un appui (pas de dépendance au presse-papiers). Aucune confirmation « Lien copié » ne doit s'afficher si la promesse échoue.

### S18 — WhatsApp Help Center, « How to use click to chat »

- **URL** : https://faq.whatsapp.com/5913398998672934
- **Organisme** : WhatsApp (Meta)
- **Date** : aucune date d'article ; pied de page « © 2026 WhatsApp »
- **Passages lus** : format `https://wa.me/<number>` avec un numéro complet « in international format » ; « Omit any zeroes, brackets, or dashes » ; message prérempli par `?text=urlencodedtext`, qui « will automatically appear in the text field of a chat » ; pour un lien sans destinataire : `https://wa.me/?text=urlencodedtext`.
- **Indépendance** : source officielle unique de la plateforme concernée ; intéressée mais faisant autorité sur son propre format.
- **Limites** : la page ne parle pas du signe « + » dans le texte, seulement dans un exemple à ne pas suivre ; elle ne traite pas de l'usage par des affiliés ni des règles anti-spam de WhatsApp.
- **Application** : pour l'affiliée, le lien « Ouvrir WhatsApp » utilise `https://wa.me/?text=` avec le texte prérempli encodé : **la personne choisit elle-même le contact** et appuie sur Envoyer ; rien n'est envoyé automatiquement. Le numéro de la boutique, lui, s'écrit sans « + » ni zéro initial, avec l'indicatif 237.

### S19 — web.dev, Interaction to Next Paint (INP)

- **URL** : https://web.dev/articles/inp
- **Organisme** : Google / web.dev — Jeremy Wagner et Barry Pollard
- **Date** : publié le 6 mai 2022 ; mis à jour le 2 septembre 2025
- **Passages lus** : « An INP below or at 200 milliseconds means a page has good responsiveness. » ; « An INP above 500 milliseconds means a page has poor responsiveness. » ; « The final INP value is the longest interaction observed, ignoring outliers. »
- **Indépendance** : Google ; confirme les seuils déjà lus au lot 03 (S14 du lot 03), donc **non indépendante** de ce lot.
- **Limites** : seuils mesurés en conditions Google, non calibrés pour le Cameroun.
- **Application** : INP ≤ 200 ms sur les boutons « Copier », « Partager » et sur la bascule de période des statistiques ; ne pas faire de calcul lourd côté client.

### S20 — web.dev, Optimize Largest Contentful Paint

- **URL** : https://web.dev/articles/optimize-lcp
- **Organisme** : Google / web.dev — Philip Walton et Barry Pollard
- **Date** : publié le 30 avril 2020 ; mis à jour le 31 mars 2025
- **Passages lus** : « A high TTFB can make achieving a 2.5 second LCP challenging, or even impossible. » ; « setting a high priority on more than one or two images makes priority setting unhelpful in reducing LCP » ; « Never lazy-load your LCP image, as that will always lead to unnecessary resource load delay ».
- **Indépendance** : Google ; non indépendante des autres sources de performance.
- **Limites** : la page n'a pas été lue en entier ; elle ne donne aucun chiffre propre à l'Afrique centrale.
- **Application** : sur mobile, l'élément principal de la page affiliée est du **texte** (titre, bouton), donc éviter une grande image d'en-tête ; une seule image prioritaire au maximum ; pas de chargement différé pour l'image principale ; TTFB à surveiller côté serveur (hébergement et régions).

### S21 — DataReportal, « Digital 2026: Cameroon »

- **URL** : https://datareportal.com/reports/digital-2026-cameroon
- **Organisme** : DataReportal / Kepios — Simon Kemp
- **Date** : 8 novembre 2025 (données de fin 2025)
- **Passages lus** :
  - 12,6 millions d'internautes fin 2025, soit 41,9 % de la population ;
  - « A total of 29.0 million cellular mobile connections were active in Cameroon in late 2025 » (96,4 % de la population), avec la réserve que certaines connexions peuvent être limitées à la voix et aux SMS ;
  - 5,90 millions d'identités d'utilisateurs de réseaux sociaux en octobre 2025 (19,6 %) ;
  - débit médian **fixe** de 11,01 Mbps (Ookla) ; **le débit mobile n'est pas donné**.
- **Indépendance** : compilation secondaire ; les chiffres viennent de fournisseurs tiers (ITU, GWI, Ookla, etc.).
- **Limites** :
  - le taux d'internautes (41,9 %) est **identique** à celui de l'édition 2025 lue au lot 03, ce qui peut indiquer une estimation reconduite plutôt qu'une nouvelle mesure [HYP] ;
  - les connexions ne sont pas des personnes (multi-SIM) ;
  - un nombre d'identités sociales n'est pas un nombre d'utilisatrices de WhatsApp ;
  - aucune donnée sur WhatsApp ni sur le Mobile Money.
- **Application** : environ 6 personnes sur 10 ne sont pas en ligne ; les affiliées visées sont donc une population déjà connectée, mais le forfait reste un coût. On n'en déduit **aucune** part d'usage de WhatsApp [INC].

### S22 — Banque mondiale, « Cameroon | World Bank Group »

- **URL** : https://www.worldbank.org/en/country/cameroon/overview
- **Organisme** : Banque mondiale
- **Date** : aucune date de publication ; les dates internes les plus récentes sont le 10 septembre 2026 et le 31 août 2026
- **Passages lus** : le projet « Acceleration of the Digital Transformation of Cameroon Project » vise à établir « a more enabling environment for the development of a digital economy » ; « Poverty reduction in Cameroon has stagnated over the past 20 years » ; 23,0 % de la population sous le seuil de pauvreté extrême (enquêtes 2021-2022). Le graphique sur l'usage d'internet (ITU) **n'affichait aucune valeur** ; le Mobile Money n'est pas mentionné.
- **Indépendance** : institution multilatérale ; source de contexte seulement.
- **Limites** : **source faible** pour l'usage mobile ; sans date de publication ; contenu macro-économique.
- **Application** : rappelle que le coût des données et de l'appareil pèse sur une partie des utilisatrices. Aucun chiffre d'usage mobile n'en est tiré.

---

## 3. Sources visées mais non lues (hôtes refusés ou pages absentes)

Les hôtes ont été refusés par l'environnement (non résolus) ou ont répondu par une erreur. **Aucun contournement n'a été tenté** : pas de proxy alternatif, pas de miroir, pas de cache tiers.

| Source visée | URL | Motif | Conséquence |
|---|---|---|---|
| GSMA, Mobile Economy Afrique subsaharienne | https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-economy/sub-saharan-africa/ | HTTP 403 (hôte M4D/GSMA connu pour être bloqué : B-18) | aucune donnée GSMA sur le Mobile Money |
| FTC, guide de mention des liens d'affiliation | https://www.ftc.gov/business-guidance/resources/disclosures-101-social-media-influencers | hôte non résolu | pas d'autorité sur la mention de partenariat |
| FTC grand public | https://www.consumer.ftc.gov/ | hôte non résolu | idem |
| DGCCRF (économie.gouv.fr), influenceurs | https://www.economie.gouv.fr/dgccrf/... | hôte non résolu | pas de source française sur la collaboration commerciale |
| CMA (Royaume-Uni) | https://www.cma.org.uk/ | hôte non résolu | idem |
| Google Search Central, `rel=sponsored` | https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links | hôte non résolu | pas de source sur les liens sponsorisés |
| Google Search Central, aide affiliation | https://support.google.com/webmasters/answer/96569 | hôte non résolu | idem |
| Amazon Associates, contrat | https://affiliate-program.amazon.com/help/operating/agreement | hôte non résolu | aucun programme d'affiliation lu |
| Shopify, affiliation | https://www.shopify.com/blog/affiliate-marketing | hôte non résolu | idem |
| MTN Cameroun | https://www.mtn.cm/ | hôte non résolu | aucune donnée opérateur |
| OMS | https://www.who.int/ | hôte non résolu | sans objet pour le produit (essai de sondage) |
| DSFR / DINUM, contenu clair | https://design.numerique.gouv.fr/articles/redaction-de-contenu-clair/ | hôte non résolu | pas de source de français clair |
| Wikipédia FR (FALC) | https://fr.wikipedia.org/wiki/Facile_à_lire_et_à_comprendre | hôte non résolu | idem |
| Wikipédia EN (paiements mobiles en Afrique) | https://en.wikipedia.org/wiki/Mobile_payments_in_Africa | hôte non résolu | pas de source Mobile Money (et source secondaire de toute façon) |
| The Wall Street Journal | https://www.wsj.com/ | récupération refusée par l'outil | sans objet (essai de sondage) |

Pages d'hôtes autorisés ayant répondu **404** (non comptées, URL devinée à tort) : `nngroup.com/articles/mobile-forms-design/`, `/dashboard-design/`, `/trustworthiness/`, `/gamification-ux/` ; `w3.org/WAI/WCAG2/supplemental/objectives/o4-content-usable/`.

**Incident** : un appel a été interrompu par une limite d'API hebdomadaire ; la page concernée (S20) a été relue sans problème après la reprise.

**Non-atteint, dit honnêtement** : l'objectif « dix sources lues » est atteint en nombre (22), mais **pas par thème**. Les thèmes suivants n'ont aucune source lue :

- design de programmes d'affiliation et d'ambassadeurs (parcours d'inscription, tableaux de bord d'affiliés) ;
- Mobile Money au Cameroun (GSMA, ART/ARCEP, opérateurs : tous inaccessibles ou sans donnée) ;
- obligations de mention de partenariat (aucun régulateur lu) ;
- français clair (aucune source francophone lue).

---

## 4. Synthèse triangulée

Une conclusion est « triangulée » si au moins trois organismes **indépendants** concordent. Les pages du W3C sont comptées comme un seul organisme.

| Conclusion | Sources | Organismes indépendants | Statut |
|---|---|---|---|
| Un partage sûr se fait par un geste explicite de la personne, en HTTPS, avec détection de fonctionnalité et repli | S15, S16, S17, S18 | Google, Mozilla, Meta (3) | **triangulée** |
| Les erreurs sont décrites en texte, près du champ, avec une aide pour réparer, sans blâme | S4, S5, S12 | W3C, NN/g (2) ; S5 est W3C | **partielle (2 organismes)** |
| Authentification et saisie sans test de mémoire ni double saisie (mots de passe collables, pas de ressaisie) | S1, S2, S5 | W3C seul (autorité normative unique) | **autorité unique justifiée** : le W3C définit WCAG |
| Langage simple et instructions pas à pas | S5, S13 | W3C, NN/g (2) | **partielle** |
| États vides explicatifs, jamais totalement vides | S7 (+ S11 sur la visibilité de l'état) | NN/g seul | **source unique**, article sur applications complexes |
| Tableau de bord lisible d'un coup d'œil, couleur seule interdite | S10, S11 | NN/g seul | **source unique** ; la couleur seule est aussi interdite par WCAG 1.4.1 (non lu ici, voir lot 03 A11Y-9) |
| Aucune pression ni classement, pas d'incitation trompeuse | S14 | NN/g seul | **source unique, non juridique** |
| Performance : LCP, INP, TTFB | S19, S20 (+ lot 03 S13, S14, S15) | Google seul | **non indépendante** ; ce sont les définitions de référence de ces métriques |
| Contexte d'usage : mobile d'abord, forfait coûteux | S21, S22 (+ lot 03 S20 à S22) | DataReportal, Banque mondiale, StatCounter | **partielle** ; le forfait prépayé reste une hypothèse [HYP] |
| Évaluer avec des personnes concernées, par petites vagues | S6 (+ lot 03 S16) | W3C, NN/g (2) | **partielle** |
| Programmes d'affiliation, Mobile Money camerounais, mention de partenariat, français clair | aucune | aucun | **non étayée par une source lue** |

**Justification des autorités uniques** :

- **W3C** pour WCAG 3.3.1, 3.3.7, 3.3.8 et 3.2.6 : le consortium rédige la norme ; une seconde source indépendante n'aurait pas autorité sur le texte du critère.
- **WhatsApp** pour le format `wa.me` : seul Meta définit son propre format de lien.
- **NN/g** pour les états vides, les tableaux de bord et les motifs trompeurs : source de pratique reconnue, mais **non normative**. Ces trois recommandations sont à traiter comme des hypothèses de conception à confirmer par le test (section 7), pas comme des faits établis.

---

## 5. Recommandations concrètes

Les libellés sont des **propositions en français simple, à tester et à faire valider** par le métier et le référent juridique (S13 ne fournit aucune règle propre au français). Les exigences A11Y-1 à A11Y-16 du lot 03 s'appliquent à tous les écrans.

### 5.1 Écrans et contenus

| Écran | Contenu minimal | Source |
|---|---|---|
| **Candidature** | Une étape par écran (« Étape 1 sur 3 »). Champs : prénom et nom, téléphone, ville, courte présentation de la façon dont la personne compte partager (facultatif), case d'acceptation des conditions et de la mention de partenariat. Écran de relecture avant l'envoi. Aucune ressaisie (S2). Brouillon conservé si la connexion coupe. | S2, S5, S8 |
| **Connexion** | Un seul identifiant (téléphone). Code à usage unique collable ou mot de passe compatible avec les gestionnaires ; pas de recopie d'un code affiché ; aucun CAPTCHA de mémoire. À valider avec la spécification sécurité du lot. | S1 |
| **Statut** | Un seul état en grand, avec la date : « Candidature reçue », « En cours d'examen », « Acceptée », « Non retenue pour le moment ». Sous l'état, la prochaine étape en une phrase. Les états viennent du serveur, pas du client. | S11 |
| **Liens produits** | Liste de cartes : nom du produit, bouton « Copier le lien » (cible ≥ 44 px), bouton « Partager » (si disponible), bouton « WhatsApp ». Rien n'est envoyé sans geste de l'affiliée. Le lien affiche la mention de partenariat (5.4). | S15 à S18 |
| **Statistiques** | Trois à quatre nombres : visites des liens (si mesurées), demandes, commandes, période. Aucun nom ni téléphone de client. Aucun montant d'argent, aucun solde, aucun « gain estimé » tant que les commissions ne sont pas activées. Bascule de période (7 jours, 30 jours). | S10, S14 |
| **Aide** | Résumé en trois phrases, puis questions fréquentes courtes, contact toujours au même endroit sur toutes les pages. | S3, S5 |

### 5.2 Libellés en français (propositions)

- Boutons : « Candidater », « Envoyer ma candidature », « Se connecter », « Copier le lien », « Partager », « Ouvrir WhatsApp », « Voir mes statistiques », « Aide ».
- Retours : « Lien copié » (affiché seulement si la copie a réussi), « Candidature envoyée. Nous vous répondons sous [délai à fixer par le métier]. »
- À éviter : « gagner », « revenus », « cashback », « bonus », « top affiliés », « débloquez », « dernière chance », ainsi que tout mot qui promet une somme d'argent. **Aucun** libellé ne doit suggérer que des commissions ou des retraits existent.
- Termes anglais (« dashboard », « affiliate link », « click ») remplacés par « tableau de bord » ou mieux « Mes statistiques », « Mon lien », « Visites ». Le test (section 7) vérifie que les mots sont compris.

### 5.3 États vides et erreurs

- **Statistiques vides** (S7) : « Vous n'avez pas encore de visite. Copiez un lien produit, puis partagez-le avec les personnes de votre choix. Vos chiffres apparaîtront ici. » Bouton : « Voir les liens ».
- **Candidature en cours** : « Votre candidature est en cours d'examen. Il n'y a rien d'autre à faire pour l'instant. » plus date de réception.
- **Candidature non retenue** : message poli, sans reproche, avec un contact pour poser une question (S12).
- **Pas de réseau** : « Pas de connexion. Votre saisie est gardée sur ce téléphone. Réessayez dans un instant. » [HYP : le brouillon local doit être validé côté sécurité.]
- **Copie impossible** : « La copie n'a pas fonctionné. Appuyez longuement sur le lien ci-dessous pour le copier. » avec le lien dans un champ sélectionnable (S17).
- **Partage annulé** : aucun message (S16, AbortError).
- **Erreur de champ** (S4, S12) : « Le numéro doit avoir 9 chiffres (exemple : 6 12 34 56 78). » placé sous le champ, avec résumé en tête si plusieurs erreurs, jamais la couleur seule, jamais « Erreur invalide ». *(Le format de numéro est à confirmer avec le plan de numérotation en vigueur [INC].)*
- **Petits effectifs** : lorsque le total d'une période est très petit (par exemple moins de cinq demandes), afficher « moins de 5 » plutôt qu'un détail par jour, afin de limiter le risque de reconnaître un client. [PROJET : seuil à fixer avec la spécification vie privée du lot ; aucune source lue ne le fixe.]

### 5.4 Partage, mention de partenariat et éthique

- **Partage manuel uniquement** : « Partager » ouvre le panneau du téléphone ; « WhatsApp » ouvre `https://wa.me/?text=…` et la personne choisit à qui envoyer. Aucun accès aux contacts, aucun envoi groupé, aucune relance programmée (S15 à S18).
- **Mention de partenariat visible** : un texte court, par exemple « Je partage ce lien en partenariat avec NÉVARYS BEAUTY », est **prérempli** dans le message de partage ; l'affiliée peut le compléter mais l'interface explique qu'il doit rester visible. La page publique atteinte par le lien indique aussi, en une ligne, qu'elle provient d'un lien partenaire. **Aucune source réglementaire n'a pu être lue** ; la formulation et l'obligation légale au Cameroun sont à valider par le référent juridique [INC].
- **Pas de classement, pas de comparaison entre affiliées, pas de compte à rebours, pas de solde fictif, pas de « niveau »** (S14). Aucun encouragement à recruter d'autres personnes : pas de lien de parrainage d'affiliées sur cet espace.
- **Message honnête sur l'état du programme** : « Les commissions et les retraits ne sont pas encore ouverts. » affiché dans l'aide et dans les statistiques, pour éviter une attente non fondée.
- **Aucune donnée de client** : pas de nom, pas de téléphone, pas d'adresse dans les statistiques ; seuls des totaux (S10, S14).

### 5.5 Performance

- Objectifs hérités du lot 03 : LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1 au 75e percentile mobile (lot 03 A11Y-11, S19).
- Contenu principal en **texte**, pas de grande image d'en-tête ; au plus une image prioritaire ; ne jamais différer l'image principale (S20).
- Pages d'affiliation sans bibliothèque lourde ; polices limitées (Playfair pour les titres, Manrope pour le texte) avec `font-display: swap` [PROJET] ; aucune animation indispensable.
- Retour visuel immédiat sur « Copier » et « Partager » (S19).
- Mesure sur un Android d'entrée de gamme, en 3G lente, selon le profil du lot 03 (A11Y-12).

### 5.6 Accessibilité propre à ces écrans

- Connexion sans test de mémoire (S1) ; aide au même endroit (S3) ; aucune ressaisie (S2) ; erreurs en texte (S4).
- Thème Imperial Nocturne : les couples or champagne sur violet nocturne et le texte secondaire doivent être **mesurés** à 4,5:1 (lot 03 A11Y-7) ; les boutons « Copier » et « Partager » ont un état de focus visible sur fond sombre.
- Texte agrandissable à 200 % et lisible à 320 px ; les boutons grandissent sans couper leur libellé.
- Lecteur d'écran : « Copier le lien du produit X » comme nom accessible, et une annonce discrète (zone `aria-live` polie) pour « Lien copié ». [PROJET]
- Cibles de 44 px au minimum pour les trois boutons de partage, espacés pour éviter les appuis involontaires.

### 5.7 WORKSHOP : rubrique Affiliés

La structure à sept rubriques existe déjà dans le dépôt (prototype LOT 01, écran W08 « Affiliés (administration) »). Pour cet espace, la rubrique Affiliés de WORKSHOP doit couvrir seulement ce qui est activé :

- liste des candidatures, avec statut et date ; actions « Accepter » et « Refuser » avec confirmation ;
- aucun écran de validation de commissions ni de retrait tant que ces fonctions ne sont pas activées ; les entrées correspondantes sont masquées ou marquées « Non activé », pas affichées vides ;
- aucune vue de classement ;
- aucune donnée de client dans la vue Affiliés ; une vue de statistiques agrégées par affilié suit les mêmes règles de petits effectifs que l'espace affilié (5.3) ;
- sur mobile, les cartes sémantiques du lot 03 (A11Y-10) remplacent le tableau à plusieurs colonnes.

La barre basse à cinq entrées maximum du lot 03 n'est pas modifiée : Affiliés reste dans « Plus » ou dans le tiroir des sept rubriques, selon le rôle.

---

## 6. Limites

- **Lecture par outil d'extraction** : voir 1.2. Les citations sont à relire sur la page avant tout usage contractuel.
- **Pas de source sur l'affiliation** : aucun programme d'affiliation, aucune étude sur les tableaux de bord d'affiliés n'a été lu. Les recommandations sur la candidature, le partage et les statistiques sont une **transposition** de principes généraux (W3C, NN/g, Google, Mozilla, Meta) ; elles sont à confirmer par le test.
- **Pas de donnée Mobile Money** : GSMA (403), opérateurs et régulateur n'ont pas été lus ; la Banque mondiale (S9, S22) n'a rien fourni de chiffré pour le Cameroun. Comme les retraits ne sont pas activés, cela ne bloque pas cette phase, mais la décision d'activation devra s'appuyer sur de vraies données [INC].
- **Pas de source réglementaire** sur la mention de partenariat ni sur la protection des données au Cameroun.
- **Pas de source de français clair** ; S13 est en anglais.
- **Performance** : sources Google uniquement, donc non triangulée.
- **Datation** : plusieurs pages du W3C et de Google portent des dates de « mise à jour » récentes ; elles ne disent pas quand le contenu a changé pour la dernière fois.
- **Prise en charge des navigateurs** : la disponibilité de `navigator.share` et du presse-papiers sur les Android et navigateurs courants au Cameroun n'a pas été vérifiée [INC].
- **Hypothèses non vérifiées** : forfait prépayé, coupures fréquentes, usage dominant de WhatsApp (lot 03, 5.2) ; aucune donnée locale lue ne les confirme.

---

## 7. Protocole d'un test humain (À PRÉPARER, non exécuté)

**Statut : aucun test n'a été réalisé. Aucun résultat, aucune citation de participant, aucune statistique n'est présenté dans ce document. Le tableau des résultats ci-dessous est volontairement vide.**

### 7.1 Objectifs

1. Vérifier que la candidature, la connexion, le statut, la copie et le partage de lien, les statistiques et l'aide sont **compris et réalisables** sur un smartphone ordinaire.
2. Vérifier que les libellés de la section 5.2 sont compris et ne laissent croire à aucun gain d'argent.
3. Détecter les barrières d'accessibilité que les outils automatiques ne voient pas (lot 03 S11, S12).

### 7.2 Profils et effectif

5 à 8 personnes **par profil** (le minimum de 3 par groupe du lot 03 est dépassé ici sur demande du pilotage) :

| Profil | Description | Effectif visé |
|---|---|---|
| P1 | Candidate potentielle, à l'aise avec WhatsApp, première visite | 5 à 8 |
| P2 | Affiliée acceptée qui revient pour copier un lien et lire ses statistiques | 5 à 8 |
| P3 | Utilisatrice d'un téléphone Android d'entrée de gamme, avec forfait limité, police système agrandie | 5 à 8 |
| P4 | Personne utilisant un lecteur d'écran (TalkBack) ou une aide motrice, si recrutement possible | 5 à 8 si possible, sinon un nombre réduit annoncé honnêtement (S6 : ne pas généraliser) |
| P5 | Agente ou administratrice WORKSHOP traitant les candidatures (rubrique Affiliés) | 5 à 8 |

Une même personne peut relever de plusieurs profils, mais elle n'est comptée qu'une fois dans un seul profil principal. Le recrutement est à faire par le métier ; **les personnes ne sont ni recrutées ni identifiées dans ce document**.

### 7.3 Conditions

- Téléphone personnel du participant de préférence (réglages réels), sinon un Android d'entrée de gamme fourni ; données mobiles réelles, pas le Wi-Fi du bureau.
- Prototype ou version de préparation avec **données fictives** ; aucun lien n'est réellement diffusé ; aucune donnée de client n'existe.
- Séance de 30 à 45 minutes, en français, avec une langue d'appui si besoin.
- Vagues successives : tester, corriger, retester (lot 03 S16 ; S6 : évaluations informelles répétées).

### 7.4 Tâches

| Profil | Tâches |
|---|---|
| P1 | Trouver comment candidater ; remplir la candidature ; provoquer une erreur de numéro et la corriger ; comprendre l'état « en cours d'examen » |
| P2 | Se connecter ; copier le lien d'un produit ; l'ouvrir dans WhatsApp **sans l'envoyer à un vrai contact** ; lire le nombre de demandes ; expliquer ce que l'on peut gagner (la bonne réponse : rien pour l'instant) |
| P3 | Les mêmes tâches avec police agrandie et connexion lente ; noter ce qui bloque |
| P4 | Parcours complet avec TalkBack ou aide motrice |
| P5 | Accepter, refuser une candidature ; retrouver une candidature ; vérifier qu'aucune donnée de client n'est visible |

### 7.5 Questions de compréhension (à poser sans suggérer la réponse)

- « Avec vos mots, que vous propose cette page ? »
- « Que se passe-t-il quand vous appuyez sur "Partager" ? »
- « Comptez-vous recevoir de l'argent avec ce lien ? Pourquoi ? »
- « Que veut dire "Statistiques" pour vous ? Quels chiffres attendez-vous ? »
- « Qui peut voir les noms de vos clients ? »
- « Que voyez-vous de différent entre ce message partagé et un message ordinaire ? » (mention de partenariat)

### 7.6 Consentement et éthique du test

- Formulaire en français, **lu à voix haute** ; but, durée, données collectées, conservation, personnes ayant accès.
- Cases séparées pour l'audio, la capture d'écran et l'image du visage ; droit de retrait à tout moment, **dit explicitement**, y compris à l'équipe salariée du profil P5 pour éviter toute pression.
- Aucune rémunération conditionnée aux réponses ; aucune mention d'argent promis.
- Notes anonymisées ; pas de mineurs sans accord d'un tuteur.
- Validation juridique locale à obtenir avant le premier test [INC].

### 7.7 Mesures et grille de résultats (vide)

Mesures : réussite ou échec par tâche, temps passé, nombre d'erreurs, compréhension des libellés (juste, partielle, fausse), sévérité du problème (bloquant, majeur, mineur), lien avec l'ID de recommandation ou A11Y concerné. Un questionnaire court (SEQ ou SUS en français) peut compléter, sans conclusion statistique à ces effectifs.

| Profil | Participants | Tâches réussies | Problèmes bloquants | Libellés mal compris | Date |
|---|---|---|---|---|---|
| P1 à P5 | *à renseigner après test* | — | — | — | — |

### 7.8 Critères d'arrêt et de décision

- Tout problème bloquant touchant l'accès ou la compréhension de la mention « aucun gain pour l'instant » est corrigé avant la vague suivante.
- Les libellés compris de façon erronée par plusieurs personnes d'un même profil sont réécrits (S13).

---

## 8. Questions ouvertes

1. Quelle est la formulation légale exacte de la mention de partenariat au Cameroun, et où doit-elle apparaître ? (aucune source réglementaire lue)
2. Quel seuil de « petit effectif » masque les statistiques pour protéger les clients ? À fixer avec la spécification vie privée.
3. Quelle est la part réelle de l'usage de WhatsApp et du Mobile Money chez les affiliées visées ? (GSMA, ART et opérateurs non lus)
4. Quel est le débit mobile médian et la latence au Cameroun en 2026 ? (DataReportal ne donne que le fixe)
5. Quelle part des téléphones prend en charge `navigator.share` et le presse-papiers ? Faut-il un repli plus visible ?
6. La connexion par code à usage unique (SMS ou WhatsApp) est-elle compatible avec le coût des SMS et le critère 3.3.8 ? À trancher avec le lot sécurité.
7. Les libellés « Candidater » et « Statistiques » sont-ils compris par le public cible ? Faut-il un vocabulaire local ? (test section 7)
8. Faut-il autoriser un lien de partage pour un produit en rupture de stock ? Quel message afficher ?
9. Quels profils exacts le métier accepte-t-il d'inclure dans le test (P4 notamment) et comment recruter sans pression ?
10. Les statistiques « visites » sont-elles collectées de façon compatible avec la vie privée ? Sinon, ne montrer que demandes et commandes.
11. Quand les commissions et retraits seront activés, quelles données de Mobile Money seront nécessaires et quelles sources faudra-t-il lire ? (à rouvrir à ce moment-là)
