# R4 — UX et accessibilité mobile, interfaces d'administration

Projet : NÉVARYS BEAUTY (site e-commerce et back-office WORKSHOP, Cameroun)
Lot : 03 — Recherches
Sous-spécialité : UX et accessibilité mobile, interfaces d'administration
Date de la recherche : 2026-12-04

---

## 1. Mission et méthode

### 1.1 Question traitée

Quelles exigences et bonnes pratiques retenir pour un site e-commerce et un back-office utilisés surtout sur des smartphones Android modestes, avec des réseaux mobiles lents ? Les thèmes couverts sont les suivants :

- WCAG 2.2 AA : cibles tactiles (2.5.8, 2.5.5), focus (2.4.11, 2.4.13), redimensionnement du texte (1.4.4), reflow (1.4.10) et contraste (1.4.3) ;
- formulaires accessibles et tableaux de données sur petit écran ;
- navigation d'administration simple ;
- performance perçue (LCP, Core Web Vitals, conditions de test) ;
- parc de terminaux et usage mobile au Cameroun ;
- limites des tests automatiques ;
- protocole de tests utilisateurs.

### 1.2 Méthode

- Le 2026-12-04, chaque page a été ouverte réellement avec l'outil de récupération web de la session. Seules les pages effectivement chargées sont comptées comme « lues ».
- L'outil renvoie le contenu par un modèle d'extraction. Les passages cités en section 2 sont ceux que cet outil a restitués comme textuels. Ils sont fidèles au sens, mais une vérification humaine mot à mot sur la page reste recommandée avant toute citation contractuelle (voir section 7).
- Aucune restriction réseau n'a été contournée. Les hôtes bloqués ou refusés sont listés en section 3.
- Triangulation :
  - Pour les critères WCAG, le W3C est l'autorité normative unique. Une source unique suffit donc pour le texte du critère.
  - Pour les pratiques (tests, tableaux mobiles, performance, contexte local), on a recherché plusieurs sources indépendantes.
- Codes de statut :
  - **[FAIT]** : fait établi par une source lue ;
  - **[HYP]** : hypothèse locale à vérifier ;
  - **[INC]** : inconnue.

### 1.3 Bilan quantitatif

- **Sources lues : 23 pages distinctes**, de 9 organismes : W3C/WAI, Google/web.dev, Google Lighthouse (GitHub), Deque (dépôt GitHub axe-core), Nielsen Norman Group, DataReportal/Kepios, StatCounter, ART Cameroun et le W3C Tutorials.
- **Sources non lues : 9 tentatives**, détaillées en section 3.

---

## 2. Sources lues

> Format de chaque fiche : URL, titre, organisme, date, type, passages lus, limites, application au projet.

### S1 — WCAG 2.2, critère 2.5.8 Target Size (Minimum)

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; la date exacte de la page n'a pas été relevée
- **Type** : document normatif explicatif (« Understanding »)
- **Passages** :
  - « The size of the target for pointer inputs is at least 24 by 24 CSS pixels, except when: » ; les exceptions sont Spacing, Equivalent, Inline, User Agent Control et Essential.
  - Selon la page, 2.5.5 « uses the larger 44 by 44 CSS pixel measure as its threshold size ». Elle recommande de viser ce seuil pour les contrôles importants.
- **Limites** : le seuil de 24 px est un minimum. Il ne garantit pas le confort d'usage avec le pouce.
- **Application** : niveau AA = 24×24 px au minimum. **Cible projet : 44×44 px** pour les actions du back-office (valider une commande, changer un statut, etc.).

### S2 — WCAG 2.2, critère 2.5.5 Target Size (Enhanced)

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; date de la page non relevée
- **Type** : document normatif explicatif
- **Passages** :
  - « Level: AAA » ;
  - « The size of the target for pointer inputs is at least 44 by 44 CSS pixels except when: ».
- **Limites** : il s'agit d'un critère AAA. Il n'est pas exigé pour la conformité AA.
- **Application** : ce critère est adopté volontairement comme objectif interne. Il ne doit pas être présenté comme une obligation AA.

### S3 — WCAG 2.2, critère 2.4.11 Focus Not Obscured (Minimum)

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; date de la page non relevée
- **Type** : document normatif explicatif
- **Passages** :
  - « When a user interface component receives keyboard focus, the component is not entirely hidden due to author-created content. » (niveau AA) ;
  - les en-têtes et pieds de page collants (sticky) sont cités comme cause typique, avec l'échec F110 ;
  - la technique recommandée est le `scroll-padding` CSS.
- **Limites** : un masquage partiel reste conforme au niveau AA.
- **Application** : le back-office aura probablement une barre d'actions collante et une navigation basse. Il faut ajouter `scroll-padding-top` et `scroll-padding-bottom`, puis tester au clavier physique ou Bluetooth.

### S4 — WCAG 2.2, critère 2.4.13 Focus Appearance

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; date de la page non relevée
- **Type** : document normatif explicatif
- **Passages** :
  - « Focus Appearance (Level AAA) » ;
  - l'indicateur doit être « at least as large as the area of a 2 CSS pixel thick perimeter » ;
  - il doit avoir « a contrast ratio of at least 3:1 between the same pixels in the focused and unfocused states ».
- **Limites** : ce critère est **AAA, et non AA**. La consigne de mission qui le regroupe avec 2.4.11 doit être nuancée sur ce point.
- **Application** : au niveau AA, la base est 2.4.7 Focus Visible. Ce critère n'a pas été lu dans cette mission, mais il est connu comme critère AA. On adopte comme règle de style interne un contour de 2 px avec un contraste de changement d'au moins 3:1.

### S5 — WCAG 2.2, critère 1.4.4 Resize Text

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; date de la page non relevée
- **Type** : document normatif explicatif
- **Passages** :
  - « Except for captions and images of text, text can be resized without assistive technology up to 200 percent without loss of content or functionality. » (niveau AA)
- **Limites** : le critère ne précise pas comment tester sur Android. Il faut s'appuyer sur le réglage « Taille de police » du système et sur le zoom du navigateur.
- **Application** :
  - utiliser des unités `rem` ;
  - ne pas bloquer le zoom (pas de `user-scalable=no`) ;
  - éviter les hauteurs fixes sur les boutons et les cellules.

### S6 — WCAG 2.2, critère 1.4.10 Reflow

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; date de la page non relevée
- **Type** : document normatif explicatif
- **Passages** :
  - « …without requiring scrolling in two dimensions for: Vertical scrolling content at a width equivalent to 320 CSS pixels » ;
  - l'exception vise « parts of the content which require two-dimensional layout », par exemple les « data tables (not individual cells) » ;
  - les titres, champs de recherche et la pagination qui entourent un tableau ne sont pas exemptés.
- **Limites** : l'exception des tableaux ne dispense pas de rendre leurs filtres et leur pagination adaptables.
- **Application** :
  - les listes de commandes et de produits peuvent garder un défilement horizontal local ;
  - le reste de l'écran doit fonctionner à 320 px de large.

### S7 — WCAG 2.2, critère 1.4.3 Contrast (Minimum)

- **URL** : https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- **Organisme** : W3C / WAI
- **Date** : WCAG 2.2 ; date de la page non relevée
- **Type** : document normatif explicatif
- **Passages** :
  - « …a contrast ratio of at least 4.5:1… » ;
  - « Large-scale text … at least 3:1 » ;
  - « Text that is part of a logo or brand name has no contrast requirement. »
- **Limites** : le critère ne couvre pas les composants non textuels, qui relèvent de 1.4.11 (non lu ici).
- **Application** :
  - les palettes « beauté » (or, rose poudré, beige) sont à risque ;
  - chaque jeton de couleur doit être validé à 4,5:1 ;
  - l'usage en extérieur, en plein soleil, rend le contraste encore plus important [HYP].

### S8 — Tutoriel W3C, Labeling Controls (formulaires)

- **URL** : https://www.w3.org/WAI/tutorials/forms/labels/
- **Organisme** : W3C / WAI
- **Date** : « Updated 13 May 2024 »
- **Type** : tutoriel officiel, non normatif
- **Passages** :
  - « Whenever possible, use the `label` element to associate text with form elements explicitly. » ;
  - un libellé peut être masqué visuellement, mais il doit rester présent dans le code. Il ne faut pas utiliser `display:none`.
- **Limites** : la page ne traite pas des placeholders.
- **Application** : chaque champ du back-office (prix, stock, téléphone client) doit avoir un `<label>` visible.

### S9 — Tutoriel W3C, User Notifications (erreurs de formulaire)

- **URL** : https://www.w3.org/WAI/tutorials/forms/notifications/
- **Organisme** : W3C / WAI
- **Date** : « Updated 03 June 2022 »
- **Type** : tutoriel officiel
- **Passages** :
  - « it is helpful to list them at the top of the page, before the form » ;
  - « form fields can be associated with the corresponding error message using aria-describedby » ;
  - les exemples associent une icône ou un message à la couleur.
- **Limites** : le tutoriel est générique et n'est pas spécifique au mobile.
- **Application** : prévoir un récapitulatif des erreurs avec des liens vers les champs, plus une erreur sous chaque champ, reliée par `aria-describedby`.

### S10 — Tutoriel W3C, Tables

- **URL** : https://www.w3.org/WAI/tutorials/tables/
- **Organisme** : W3C / WAI
- **Date** : « Updated 16 February 2023 »
- **Type** : tutoriel officiel
- **Passages** :
  - « Header cells must be marked up with `<th>`, and data cells with `<td>`. » ;
  - utiliser `scope="col"` ou `scope="row"` ;
  - ajouter une légende (`caption`).
- **Limites** : le tutoriel ne traite pas de l'adaptation au petit écran.
- **Application** : utiliser des vrais `<table>` sémantiques, même lorsque l'affichage mobile prend la forme de cartes. Les lecteurs d'écran doivent pouvoir associer chaque valeur à son en-tête.

### S11 — W3C, Selecting Web Accessibility Evaluation Tools

- **URL** : https://www.w3.org/WAI/test-evaluate/tools/selecting/
- **Organisme** : W3C / WAI
- **Date** : non relevée
- **Type** : guide officiel
- **Passages** :
  - « Tools cannot check all accessibility aspects automatically. Human judgement is required. » ;
  - « Web accessibility evaluation tools can not determine accessibility, they can only assist in doing so. »
- **Limites** : le guide n'est pas quantitatif.
- **Application** : axe est utilisé en intégration continue, mais il ne suffit pas pour déclarer une conformité.

### S12 — axe-core (README du dépôt)

- **URL** : https://github.com/dequelabs/axe-core
- **Organisme** : Deque Systems
- **Date** : lu le 2026-12-04 ; numéro de version non relevé
- **Type** : documentation d'éditeur (source intéressée)
- **Passages** :
  - « you can find on average 57% of WCAG issues automatically » ;
  - « It returns zero false positives (bugs notwithstanding). » ;
  - certains éléments sont renvoyés comme « incomplete » lorsque « manual review is needed ».
- **Limites** :
  - le chiffre de 57 % est un chiffre d'éditeur, calculé en nombre d'occurrences et non en nombre de critères ;
  - l'étude Deque détaillée n'a pas pu être lue (hôte bloqué).
- **Application** : environ 4 problèmes sur 10, voire plus, échappent à l'outil. Les tests manuels et ceux avec lecteur d'écran sont obligatoires.

### S13 — web.dev, Largest Contentful Paint (LCP)

- **URL** : https://web.dev/articles/lcp
- **Organisme** : Google / web.dev
- **Date** : non relevée
- **Type** : documentation technique
- **Passages** :
  - « strive to have Largest Contentful Paint of 2.5 seconds or less » ;
  - « the 75th percentile of page loads, segmented across mobile and desktop devices ».
- **Limites** : seuils définis par Google. Ils ne sont pas calibrés pour l'Afrique centrale.
- **Application** : objectif LCP ≤ 2,5 s au 75e percentile, mesuré sur mobile.

### S14 — web.dev, Web Vitals

- **URL** : https://web.dev/articles/vitals
- **Organisme** : Google / web.dev
- **Date** : publié le 4 mai 2020, mis à jour le 31 octobre 2024
- **Type** : documentation technique
- **Passages** :
  - « LCP should occur within 2.5 seconds… » ;
  - « INP of 200 milliseconds or less » ;
  - « CLS of 0.1 or less ».
- **Limites** : même origine que S13, donc non indépendante.
- **Application** : retenir les trois seuils LCP, INP et CLS. L'INP est critique sur un processeur modeste, pour les listes et les filtres du back-office.

### S15 — Lighthouse, documentation « Throttling »

- **URL** : https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md
- **Organisme** : Google Chrome (Lighthouse)
- **Date** : branche `main`, lue le 2026-12-04
- **Type** : documentation technique
- **Passages** :
  - « Simulated Slow 4G (150 ms TCP RTT, 1,638.4 Kbps throughput) » ;
  - « Simulated 4x slowdown » pour le processeur ;
  - le multiplicateur processeur est à calibrer selon la machine qui exécute le test.
- **Limites** : le profil est générique. Il peut être plus optimiste que certains réseaux camerounais [HYP].
- **Application** :
  - test de laboratoire de référence : Lighthouse mobile par défaut ;
  - **test renforcé** : 3G lente et processeur 6x ;
  - **test réel** : sur un appareil Android d'entrée de gamme.

### S16 — NN/g, « Why You Only Need to Test with 5 Users »

- **URL** : https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/
- **Organisme** : Nielsen Norman Group (J. Nielsen)
- **Date** : 2000 (article historique)
- **Type** : article d'expert
- **Passages** :
  - « the first study with five participants has found 85% of the usability problems » ;
  - « better to distribute your budget for user testing across many small tests » ;
  - le modèle ne vaut que pour des « comparable users ». Avec des groupes distincts, il faut au moins 3 utilisateurs par groupe.
- **Limites** :
  - modèle statistique ancien et discuté ;
  - il ne s'applique pas aux tests quantitatifs.
- **Application** : prévoir 2 groupes (personnel WORKSHOP et clientes), donc 5 à 8 participants par vague, avec au moins 3 par groupe.

### S17 — NN/g, « Mobile Tables »

- **URL** : https://www.nngroup.com/articles/mobile-tables/
- **Organisme** : Nielsen Norman Group (A. Schade)
- **Date** : 17 septembre 2017
- **Type** : article d'expert
- **Passages** :
  - « the leftmost column … should be locked in place » ;
  - « sticky column headers help users know what they are looking at » ;
  - « Rotating the Phone Is a Last Resort ».
- **Limites** : article ancien. Il ne traite pas des vues en cartes.
- **Application** :
  - figer la colonne identifiant (n° de commande) et les en-têtes ;
  - laisser l'utilisateur choisir les colonnes affichées.

### S18 — NN/g, « Basic Patterns for Mobile Navigation »

- **URL** : https://www.nngroup.com/articles/mobile-navigation-patterns/
- **Organisme** : Nielsen Norman Group (R. Budiu)
- **Date** : 15 novembre 2015
- **Type** : article d'expert
- **Passages** :
  - le menu hamburger rend « the navigation options least discoverable » ;
  - les barres d'onglets sont adaptées à « relatively few navigation options ». Au-delà de 5 éléments, elles deviennent difficiles.
- **Limites** : article ancien, qui ne concerne pas spécifiquement le back-office.
- **Application** : prévoir une barre basse de 4 à 5 entrées maximum pour les tâches quotidiennes, et placer le reste dans « Plus ».

### S19 — NN/g, « Informed Consent »

- **URL** : https://www.nngroup.com/articles/informed-consent/
- **Organisme** : Nielsen Norman Group (T. Fessenden)
- **Date** : 3 juillet 2022
- **Type** : article d'expert
- **Passages** :
  - le consentement peut être modulaire, par exemple : « I consent to audio being recorded… » ;
  - « it may not always be clear that withdrawal is voluntary » ;
  - pour les mineurs, il faut « the consent of their guardian ».
- **Limites** : article d'orientation américaine. Le droit camerounais n'a pas été vérifié [INC].
- **Application** : formulaire de consentement en français, avec des cases distinctes pour l'enregistrement audio, l'écran et la vidéo. Le droit de retrait doit être dit explicitement.

### S20 — DataReportal, « Digital 2025: Cameroon »

- **URL** : https://datareportal.com/reports/digital-2025-cameroon
- **Organisme** : DataReportal / Kepios (S. Kemp)
- **Date** : 3 mars 2025 ; données de début 2025
- **Type** : compilation statistique secondaire
- **Passages** :
  - « 12.4 million individuals using the internet … at the start of 2025 » ;
  - « online penetration stood at 41.9 percent » ;
  - « 25.5 million cellular mobile connections » (86,3 % de la population) ;
  - débit fixe médian : 9,48 Mbps (Ookla).
- **Limites** :
  - source secondaire ;
  - le nombre de connexions n'est pas le nombre de personnes (multi-SIM) ;
  - le débit mobile médian n'a pas été restitué ;
  - les données datent de près de 2 ans.
- **Application** : environ 6 Camerounais sur 10 ne sont pas en ligne. Les utilisateurs connectés le sont surtout par le mobile [FAIT]. Il faut concevoir pour le mobile d'abord.

### S21 — StatCounter, OS mobiles au Cameroun

- **URL** : https://gs.statcounter.com/os-market-share/mobile/cameroon
- **Organisme** : StatCounter
- **Date** : novembre 2026
- **Type** : mesure de trafic web (panel de sites)
- **Passages** :
  - « Mobile Operating System Market Share in Cameroon - November 2026 » ;
  - Android ≈ 84,07 % ;
  - iOS ≈ 15,83 % ;
  - KaiOS ≈ 0,02 %.
- **Limites** : biais du panel de sites. La mesure porte sur des pages vues, pas sur des personnes.
- **Application** : Android et Chrome sont les plateformes de test prioritaires. iOS/Safari doit rester dans la recette.

### S22 — StatCounter, résolutions d'écran mobiles au Cameroun

- **URL** : https://gs.statcounter.com/screen-resolution-stats/mobile/cameroon
- **Organisme** : StatCounter
- **Date** : novembre 2026
- **Type** : mesure de trafic web
- **Passages** :
  - 360×800 : 15,17 % ;
  - 360×806 : 14,63 % ;
  - 414×896 : 8,59 % ;
  - 360×820 : 7,46 % ;
  - 412×915 : 3,84 %.
- **Limites** : la résolution d'écran ne renseigne ni sur la puissance du processeur ni sur la mémoire.
- **Application** : **la largeur de référence est 360 px CSS**. Il faut aussi tester à 320 px, pour le critère 1.4.10 et le texte agrandi.

### S23 — ART Cameroun (page d'accueil)

- **URL** : https://www.art.cm/
- **Organisme** : Agence de Régulation des Télécommunications du Cameroun
- **Date** : lue le 2026-12-04
- **Type** : site institutionnel du régulateur
- **Passage** : aucun chiffre n'est présent sur la page. Il y a seulement un lien vers « Observatoire annuel 2016 V4.pdf » et des rubriques « Observatoire » et « Etudes & enquêtes » sans contenu visible.
- **Limites** : la page a été lue mais n'apporte **aucune donnée exploitable**. L'observatoire disponible date de 2016.
- **Application** : les données officielles récentes du régulateur restent une inconnue [INC]. Il faudra les demander ou les rechercher manuellement.

---

## 3. Sources non lues

| Source visée | URL | Motif |
|---|---|---|
| GOV.UK, test d'outils automatiques sur une page inaccessible | https://accessibility.blog.gov.uk/2017/02/24/what-we-found-when-we-tested-tools-on-the-worlds-least-accessible-webpage/ | hôte non autorisé dans la session (non résolu) — **non lu** |
| Deque, étude de couverture des tests automatiques | https://www.deque.com/automated-accessibility-testing-coverage/ | hôte non autorisé — **non lu** |
| GSMA, Mobile Economy Sub-Saharan Africa | https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-economy/sub-saharan-africa/ | HTTP 403 — **non lu** |
| GSMA, State of Mobile Internet Connectivity | https://www.gsma.com/r/somic/ | HTTP 403 — **non lu** |
| ITU DataHub, Cameroun | https://datahub.itu.int/data/?e=CMR | hôte non autorisé — **non lu** |
| Ookla Speedtest Global Index, Cameroun | https://www.speedtest.net/global-index/cameroon | récupération refusée — **non lu** |
| Banque mondiale, API usage d'internet | https://api.worldbank.org/v2/country/CMR/indicator/IT.NET.USER.ZS | hôte non autorisé — **non lu** |
| digital.gov, introduction aux tests d'utilisabilité | https://digital.gov/resources/introduction-to-usability-testing/ | hôte non autorisé — **non lu** |
| Material Design 3 (cibles de 48 dp) | https://m3.material.io/foundations/designing/structure | hôte non autorisé — **non lu** |

**Conséquences de ces sources manquantes :**

- Aucune donnée GSMA ni ITU n'a été lue. Le contexte réseau et terminaux repose donc sur DataReportal et StatCounter seulement.
- Le débit mobile médian au Cameroun reste **inconnu**.
- Pour lire ces sources, il faudrait autoriser les hôtes correspondants dans les paramètres réseau de la session.

---

## 4. Exigences retenues

Légende des niveaux :

- **AA** : obligation de conformité WCAG 2.2 AA ;
- **Projet** : exigence interne, plus stricte que AA ou hors WCAG.

| ID | Exigence | Niveau | Sources | Vérification |
|---|---|---|---|---|
| A11Y-1 | Toute cible tactile mesure au moins 24×24 px CSS, ou respecte l'exception d'espacement. | AA (2.5.8) | S1 | inspection CSS et test au doigt |
| A11Y-2 | Les actions principales et répétées (statut de commande, valider, enregistrer, ± stock) mesurent au moins 44×44 px CSS. | Projet (2.5.5 AAA) | S1, S2 ; S18 (cibles utilisables en barre) | mesure dans les DevTools |
| A11Y-3 | Un élément qui reçoit le focus n'est jamais entièrement masqué par un en-tête, un pied de page ou une barre d'actions collants (`scroll-padding`). | AA (2.4.11) | S3 | parcours au clavier avec barres collantes |
| A11Y-4 | Le focus est toujours visible : contour d'au moins 2 px, contraste de changement d'au moins 3:1, jamais `outline:none` sans remplacement. | AA (2.4.7) et style interne (2.4.13 AAA) | S4 | inspection visuelle au clavier |
| A11Y-5 | Le texte s'agrandit à 200 % sans perte de contenu ou de fonction ; le zoom n'est pas bloqué ; unités `rem`. | AA (1.4.4) | S5 | zoom du navigateur et taille de police Android |
| A11Y-6 | Pas de défilement dans les deux dimensions à 320 px CSS, sauf dans le tableau lui-même ; filtres, titres et pagination s'adaptent. | AA (1.4.10) | S6, S22 | émulation à 320 et 360 px |
| A11Y-7 | Contraste du texte d'au moins 4,5:1, ou 3:1 pour le gros texte ; les jetons de la marque sont validés. | AA (1.4.3) | S7 | contrôle des jetons de couleur et axe |
| A11Y-8 | Chaque champ a un `<label>` visible et associé ; le placeholder ne sert jamais de libellé. | AA (1.3.1, 3.3.2) | S8 | axe et revue manuelle |
| A11Y-9 | Les erreurs sont listées en tête et affichées sous chaque champ (`aria-describedby`), avec du texte et une icône, jamais avec la couleur seule. | AA (3.3.1, 1.4.1) | S9 | test d'une soumission erronée avec lecteur d'écran |
| A11Y-10 | Les tableaux de données utilisent `<th>`, `scope` et `caption` ; sur mobile, la colonne identifiant et les en-têtes sont figés, ou l'affichage passe en cartes sémantiques. | AA (1.3.1) et Projet | S10, S17, S6 | TalkBack et revue manuelle |
| A11Y-11 | Performance au 75e percentile mobile : LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1. | Projet | S13, S14 | données de terrain (RUM) et Lighthouse |
| A11Y-12 | Recette de performance en trois profils : Lighthouse mobile par défaut, profil renforcé (3G lente et processeur 6x), puis un vrai terminal Android d'entrée de gamme. | Projet | S15, S21, S22 | rapports archivés |
| A11Y-13 | axe (ou équivalent) en intégration continue sans violation ; ce résultat n'atteste jamais la conformité à lui seul. | Projet | S11, S12 | pipeline d'intégration continue |
| A11Y-14 | Audit manuel avant mise en production : clavier, TalkBack sur Android, zoom à 200 %, largeur de 320 px, contraste. | Projet | S11, S12 | grille d'audit signée |
| A11Y-15 | Navigation du back-office : au plus 5 entrées en barre basse pour les tâches quotidiennes ; le reste regroupé et libellé, sans dépendre uniquement d'un hamburger. | Projet | S18 | test utilisateur, réussite des tâches |
| A11Y-16 | Tests utilisateurs par vagues de 5 à 8 participants, avec au moins 3 par profil et un consentement écrit modulaire. | Projet | S16, S19 | dossier de test |

**Triangulation :**

- **Critères WCAG** (A11Y-1 à A11Y-10) : le W3C est l'autorité normative unique, ce qui justifie une source unique pour chaque texte de critère.
- **Limites des outils automatiques** : trois sources concordantes. Le W3C (S11) le dit sous forme qualitative. Deque (S12) donne environ 57 %, ce qui laisse environ 43 % non détecté. La source GOV.UK n'a pas pu être lue. La triangulation est donc **partielle, avec 2 organismes indépendants**.
- **Performance** : web.dev (S13, S14) et Lighthouse (S15) relèvent tous trois de Google. Il n'y a **pas de triangulation indépendante**, mais ce sont les définitions de référence de ces métriques.
- **Tableaux mobiles** : le W3C (S6, S10) et NN/g (S17) sont indépendants et concordants.
- **Taille d'échantillon** : NN/g seul (S16). Ce point est à compléter par une autre source.

---

## 5. Contexte terminaux et réseau au Cameroun

### 5.1 Faits établis (sources lues)

- **[FAIT]** Début 2025, 12,4 millions d'internautes, soit 41,9 % de la population (S20).
- **[FAIT]** Début 2025, 25,5 millions de connexions mobiles, soit 86,3 % de la population (S20). Ce chiffre compte des cartes SIM, pas des personnes.
- **[FAIT]** Le débit fixe médian est de 9,48 Mbps (Ookla, cité par S20).
- **[FAIT]** En novembre 2026, Android représente environ 84 % des pages vues sur mobile, et iOS environ 16 % (S21).
- **[FAIT]** En novembre 2026, les largeurs d'écran dominantes sont de 360 px CSS : 360×800, 360×806 et 360×820 cumulent environ 37 % (S22). Viennent ensuite 412 et 414 px.

### 5.2 Hypothèses locales (à vérifier sur le terrain)

- **[HYP]** Les terminaux du personnel WORKSHOP sont des Android d'entrée de gamme : 2 à 3 Go de RAM, processeur lent, Chrome pas toujours à jour. Il faut les inventorier : modèle, version d'Android, version de Chrome.
- **[HYP]** Le réseau est majoritairement 3G/4G, instable, avec une latence élevée. Le forfait data est prépayé, donc le poids des pages a un **coût direct** pour l'utilisateur.
- **[HYP]** Certains usages se font en extérieur, en forte luminosité. Cela renforce l'importance du contraste.
- **[HYP]** Les utilisateurs agrandissent souvent la police système. A11Y-5 et A11Y-6 sont donc probablement critiques en pratique.
- **[HYP]** Les coupures de connexion pendant une saisie sont fréquentes. Il faut préserver les brouillons de formulaire.

### 5.3 Inconnues

- **[INC]** Le débit mobile médian et la latence au Cameroun en 2026 : Ookla, GSMA et ITU n'ont pas été lus.
- **[INC]** Les données récentes de l'ART : l'observatoire en ligne date de 2016.
- **[INC]** La part des terminaux de moins de 3 Go de RAM.
- **[INC]** Le taux d'usage des lecteurs d'écran (TalkBack) parmi les utilisateurs.
- **[INC]** Le cadre légal camerounais du consentement et des données personnelles pour les tests utilisateurs. Il est à faire valider par le référent juridique.

---

## 6. Recommandations

### 6.1 Back-office en 7 rubriques

> Proposition à valider avec le métier. Le découpage s'appuie sur S18 : au plus 5 entrées visibles, les tâches quotidiennes d'abord.

**Barre basse fixe, 5 entrées de 44 px ou plus avec icône et libellé texte (A11Y-2, A11Y-15) :**

1. **Accueil / Aujourd'hui** : commandes à traiter, alertes de stock, encaissements du jour. Ce sont des cartes d'action, pas des graphiques lourds.
2. **Commandes** : liste filtrable avec statut, actions rapides (Confirmer, Préparer, Expédier, Livré), n° de commande figé et en-têtes collants (A11Y-10).
3. **Produits & stock** : recherche, ajustement ± du stock avec des boutons de 44 px, alerte de rupture.
4. **Clients** : fiche, historique, bouton d'appel ou de message (lien `tel:`).
5. **Plus** : écran listant les rubriques 6 et 7, avec des libellés clairs.

**Rubriques secondaires, accessibles depuis « Plus » :**

6. **Paiements & caisse** : rapprochement des paiements, exports.
7. **Boutique & paramètres** : contenus, promotions, livraison, comptes et rôles du personnel.

**Règles transverses :**

- **Mise en page et défilement :**
  - largeur de référence de 360 px, tests à 320 px ;
  - aucun défilement horizontal hors des tableaux (A11Y-6) ;
  - `scroll-padding` pour la barre basse et la barre d'actions (A11Y-3).
- **Formulaires :**
  - libellés visibles, saisie adaptée (`inputmode="numeric"` pour les prix et le stock, `type="tel"`) ;
  - erreurs en tête et sous chaque champ (A11Y-8, A11Y-9) ;
  - sauvegarde locale du brouillon en cas de coupure [HYP].
- **Tableaux :**
  - un `<table>` sémantique sur les écrans de 600 px et plus ;
  - en dessous, des cartes avec une structure de liste et des libellés explicites ;
  - un sélecteur de colonnes (S17).
- **Performance :**
  - pages du back-office légères, pagination côté serveur (20 à 25 lignes), images en miniature ;
  - retour visuel en moins de 100 ms sur chaque action pour soutenir l'INP (A11Y-11) ;
  - squelettes de chargement plutôt que des écrans blancs.
- **Actions risquées :**
  - confirmation ou annulation (« Annuler » pendant 5 s) pour les actions destructrices ;
  - aucune action critique accessible uniquement par un geste de glissement.

### 6.2 Protocole de tests humains

1. **Objectifs** :
   - mesurer la réussite des tâches quotidiennes ;
   - détecter les barrières d'accessibilité que axe ne voit pas (S11, S12).
2. **Participants** : 5 à 8 par vague (S16), avec au moins 3 par profil :
   - **profil A** : personnel WORKSHOP, pour le back-office ;
   - **profil B** : clientes, pour l'e-commerce ;
   - si possible, 1 ou 2 personnes ayant une déficience visuelle ou motrice, ou utilisant TalkBack ou une grande police.
3. **Itérations** : trois petites vagues valent mieux qu'une grande. Corriger entre chaque vague (S16).
4. **Terminaux** :
   - de préférence le **téléphone personnel** du participant, après accord, pour refléter ses réglages réels ;
   - sinon un Android d'entrée de gamme fourni, sur données mobiles réelles et non sur le Wi-Fi du bureau.
5. **Tâches types pour le back-office** :
   - confirmer une commande et changer son statut ;
   - corriger le stock d'un produit ;
   - retrouver un client par son téléphone ;
   - créer un produit avec un prix, en provoquant une erreur de saisie ;
   - retrouver l'encaissement du jour.
6. **Déroulé** (45 à 60 minutes) :
   - accueil et consentement ;
   - questions de profil (téléphone, forfait, habitudes) ;
   - tâches en pensée à voix haute ;
   - questionnaire court (par exemple SEQ ou SUS en français) ;
   - débriefing.
7. **Consentement** (S19) :
   - formulaire écrit en français, lu à voix haute ;
   - présentation du but, de la durée, des données collectées, de leur conservation et des personnes qui y ont accès ;
   - **cases séparées** pour l'enregistrement audio, la capture d'écran et la vidéo du visage ;
   - droit de retrait à tout moment, sans conséquence, **dit explicitement**, y compris au personnel salarié, pour éviter toute pression hiérarchique ;
   - pas de mineurs sans accord d'un tuteur ;
   - anonymisation des notes ;
   - validation juridique locale [INC].
8. **Mesures** :
   - réussite ou échec par tâche, temps passé, erreurs ;
   - sévérité de chaque problème (bloquant, majeur, mineur) ;
   - lien de chaque problème avec un ID A11Y.
9. **Audit expert complémentaire avant mise en production** (A11Y-14) :
   - clavier Bluetooth sur Android ;
   - TalkBack sur les écrans Commandes et Produits ;
   - zoom à 200 % et police système maximale ;
   - largeur de 320 px ;
   - contraste ;
   - Lighthouse avec les trois profils (A11Y-12).

---

## 7. Limites

- **Lecture par outil d'extraction** : les passages cités ont été restitués par un modèle d'extraction. Une relecture humaine mot à mot est conseillée avant toute citation contractuelle.
- **Dates W3C** : les dates précises des pages « Understanding » du W3C n'ont pas été relevées.
- **Sources clés non lues** (hôtes bloqués) : GSMA, ITU, Ookla, Banque mondiale, Deque (étude détaillée), GOV.UK et Material Design. Le contexte camerounais repose sur 2 organismes (DataReportal et StatCounter), qui sont des sources secondaires ou des panels de trafic. La page de l'ART a été lue, mais elle est sans données.
- **Triangulation incomplète** :
  - performance : sources Google uniquement ;
  - taille d'échantillon : NN/g uniquement ;
  - limites des outils automatiques : 2 organismes sur 3.
- **Ancienneté des articles NN/g** : 2000, 2015 et 2017. Ils sont utiles pour les principes, pas pour des chiffres actuels.
- **Critères WCAG non lus** : 2.4.7, 1.4.11, 1.3.1 et 3.3.x sont cités de mémoire, comme critères AA connus, sans lecture dans cette mission. Ils sont à confirmer.
- **Écart avec la consigne** : 2.4.13 et 2.5.5 sont de niveau **AAA** et non AA. Ils sont traités ici comme objectifs internes.
- **Hypothèses non vérifiées** : les hypothèses sur les terminaux et le réseau WORKSHOP (section 5.2) restent à vérifier par un inventaire réel.
