# R1 — Affiliation commerciale et fraude (LOT 04, NÉVARYS BEAUTY)

Statut : recherche documentaire, non décisionnelle. Ce document n'est pas un avis juridique. Rien ici ne décide le LOT 05 (commission).
Rédigé le 2026-12-09. Lecture seule sur le dépôt ; aucun fichier existant modifié.

## 0. Avertissement de couverture (à lire en premier)

Le réseau de la session n'autorise qu'une petite liste d'hôtes. Presque toutes les sources attendues par le mandat (plateformes d'affiliation, FTC, ASA, ARPP, travaux académiques sur la fraude d'affiliation) n'ont pas pu être ouvertes. Conséquences :

- **Seuil de dix documents lus : atteint en nombre de documents (13 documents pertinents), mais pas en diversité.** Ces 13 documents viennent de seulement 4 organismes (CNIL, W3C, OWASP, Stripe). Les 7 documents CNIL ne sont pas indépendants entre eux.
- **Aucune source lue sur : Awin, Impact, CJ, Rakuten, ShareASale, FTC, ASA, ARPP, cookie stuffing (académique), auto-référencement, modèles d'attribution premier/dernier clic, fenêtres usuelles.** Les passages de synthèse sur ces points (section 3.1 et 3.2) sont donc **non triangulés** et marqués comme tels. Ils ne s'appuient sur aucune source lue.
- Les résumés de moteur de recherche vus pendant la mission (Snyder/Kanich sur le cookie stuffing, Edelman/Brandi, articles de blogs d'éditeurs) **ne comptent pas comme lus** et ne sont pas utilisés comme preuve.

## 1. Méthode, règle de comptage, hôtes bloqués

**Méthode.** Chaque page a été ouverte par l'outil de lecture web de la session (WebFetch), qui renvoie un extrait répondant à une consigne. Pour trois PDF CNIL, l'outil n'a pas su extraire le texte ; le fichier téléchargé par l'outil a alors été converti localement (`pdftotext`) et lu directement. Aucun contournement du proxy n'a été tenté.

**Règle de comptage.** Une source est « lue » seulement si du contenu exploitable de la page a été reçu et cité. Ne comptent pas : page bloquée (hôte non résolu), 404, page ouverte sans contenu pertinent, résumé de moteur de recherche. Les documents d'un même organisme sont comptés comme documents distincts mais **non indépendants**.

**Hôtes bloqués par le réseau (échec de résolution, non réessayés) :**
www.ftc.gov, www.asa.org.uk, www.arpp.org, www.awin.com, help.impact.com, www.cj.com, rakutenadvertising.com, www.shareasale.com, en.wikipedia.org, arxiv.org, www.cs.uic.edu, people.duke.edu, hbswk.hbs.edu, haus.io, www.adexchanger.com, influencermarketinghub.com, www.legifrance.gouv.fr, eur-lex.europa.eu, www.edpb.europa.eu, economie.gouv.fr, www.cma.gov.uk, support.google.com, developers.google.com, community.owasp.org, www.rfc-editor.org, www.vie-publique.fr, www.service-public.fr, dl.acm.org, papers.ssrn.com, commission.europa.eu, www.gov.uk, www.benedelman.org, help.rewardful.com, tolt.io.

**Hôtes atteints :** www.cnil.fr, cheatsheetseries.owasp.org, owasp.org, github.com, www.w3.org, docs.stripe.com, docs.djangoproject.com, developer.mozilla.org (404 sur l'URL tentée).

**Pages ouvertes mais non comptées :** OWASP « Automated Threats to Web Applications » (page d'accueil, sans définition utile) ; OWASP OAT-019 Account Creation (définition d'une ligne, ni indicateurs ni contre-mesures) ; Django « Security » (sans rapport direct, version 5.0 non supportée) ; Stripe « Disputes » (page d'index sans contenu d'analyse) ; MDN (404).

## 2. Tableau des sources lues

Légende indépendance : O = autorité officielle ; N = organisme de normalisation ; C = commerciale ; Co = communautaire. Toutes les citations sont brèves et extraites des pages réellement reçues.

| # | Source (URL) | Auteur / organisme | Date | Passages réellement lus | Indépendance | Limites | Application à NÉVARYS |
|---|---|---|---|---|---|---|---|
| S1 | CNIL, Questions-réponses sur les lignes directrices modificatives et la recommandation « cookies et autres traceurs » — https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies/FAQ | CNIL | 29 avril 2026 | Q13 : « Les traceurs utilisés pour la facturation des opérations d'affiliation n'entrent pas dans les exemptions » (réponse « Non »). Q16 : les traceurs de lutte contre la fraude, « de manière générale, n'entrent pas dans les exemptions » ; exception possible pour « la sécurité d'un mécanisme d'authentification ». Q21 : conservation du choix, 6 mois « bonne pratique » | O (autorité française) | Droit français/UE ; le Cameroun relève d'un autre régime (loi camerounaise sur les données personnelles, non lue). Extraction par résumé, formulation exacte à revérifier avant citation juridique | Un cookie ou stockage navigateur pour attribuer une vente à un lien d'affilié exige un consentement dans le cadre CNIL. Cela justifie l'option « pas de traceur non essentiel » (voir 4.1) |
| S2 | CNIL, Synthèse des contributions à la consultation « cookies et autres traceurs » (PDF) — https://www.cnil.fr/sites/cnil/files/atoms/files/synthese-contributions-cookies-et-autres-traceurs.pdf | CNIL | consultation lancée 14 janv. 2020 ; PDF lu localement | Les contributeurs demandaient l'exemption pour « les traceurs utilisés pour la facturation des opérations d'affiliation » et pour la lutte contre la fraude. Réponse CNIL : ces traceurs « n'ont pas vocation à faciliter une communication électronique et ne sont pas non plus strictement nécessaires à la fourniture d'un service expressément demandé par l'utilisateur ». Note : un traceur nécessaire « à la viabilité économique du service » n'est pas pour autant strictement nécessaire (Conseil d'État, 6 juin 2018, n° 412589) | O | Document de 2020 ; la FAQ 2026 (S1) le confirme mais il ne remplace pas une analyse juridique | Confirme la réponse S1 par une seconde pièce : l'intérêt économique de l'affiliation ne rend pas le traceur « strictement nécessaire » |
| S3 | CNIL, Recommandation « cookies et autres traceurs », version consolidée (PDF) — https://www.cnil.fr/sites/default/files/2026-01/recommandation_cookies_consolidee.pdf | CNIL | consolidée le 16 janvier 2026 | Pour les traceurs de mesure d'audience exemptés : durée de vie « de treize mois », « pas prorogée automatiquement lors des nouvelles visites » ; informations conservées « vingt-cinq mois » au plus. Description de la finalité publicitaire englobant « la lutte contre la fraude au clic » et « la facturation » | O | Les durées visent la mesure d'audience exemptée, pas l'affiliation. Ne pas les transposer telles quelles à une fenêtre d'attribution | Sert de repère de proportion pour toute durée de conservation de journaux (4.3). Ne crée pas de droit à une fenêtre d'attribution par cookie |
| S4 | CNIL, Synthèse de la consultation sur les pixels de suivi dans les courriels (PDF) — https://www.cnil.fr/sites/default/files/2026-04/synthese_consultation_pixels.pdf | CNIL | avril 2026 (PDF lu localement) | « La lutte contre la fraude ne constitue pas, en tant que telle, une finalité justifiant une exemption » ; rappel de la Q16 : exemption possible si le traceur vise la sécurité de l'authentification « (par exemple, en limitant les tentatives d'accès robotisées ou inattendues) » | O | Porte sur les courriels, appliquée par analogie au web | Troisième pièce confirmant que « on le fait pour lutter contre la fraude » ne dispense pas du consentement. Ne pas déposer de traceur de détection de fraude côté navigateur sans validation juridique |
| S5 | CNIL, Cookies et traceurs : que dit la loi ? — https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies/que-dit-la-loi | CNIL | 29 sept. 2020 | Consentement préalable au dépôt ; retrait « aussi simple » que l'acceptation ; exemptions : traceurs « d'authentification », « panier d'achat », choix exprimé sur les traceurs. Aucune mention de l'affiliation | O | Page générale, ancienne | Le panier et l'authentification restent possibles sans consentement ; l'attribution d'affiliation n'en fait pas partie |
| S6 | CNIL, Cookies et autres traceurs : lignes directrices modificatives et recommandation — https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies/lignes-directrices-modificatives-et-recommandation | CNIL | 29 sept. 2020 | « Certains traceurs sont cependant exemptés du recueil de consentement » ; certains traceurs de statistiques de fréquentation. Ni durée ni affiliation | O | Page d'annonce, contenu mince | Contexte seulement ; compté comme document mais apporte peu |
| S7 | CNIL, Comment mettre mon site web en conformité ? — https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies/comment-mettre-mon-site-web-en-conformite | CNIL | 1er oct. 2020 | « le silence ... doit désormais s'interpréter comme un refus » ; « tout accepter » / « tout refuser » au même niveau ; choix conservé « six mois » en général ; retrait possible à tout moment | O | Aucune mention de l'affiliation ni des partenaires | Si un traceur non essentiel était un jour validé, l'interface de consentement devrait suivre ces règles |
| S8 | W3C Privacy Working Group, Mitigating Browser Fingerprinting in Web Specifications — https://www.w3.org/TR/fingerprinting-guidance/ | W3C (Note de groupe de travail) | 25 sept. 2025 | Fingerprinting : « the capability of a site to identify or re-identify a visiting user » ; distinction passif/actif ; recommande de « minimiser l'état local » et d'éviter les identifiants persistants | N | Guide pour les rédacteurs de spécifications, pas pour les sites marchands. Note du groupe, non endossée par le W3C | Définit ce qu'on s'interdit : toute empreinte d'appareil serait un identifiant ré-identifiant. Fonde l'interdiction du fingerprinting (4.3) |
| S9 | W3C, Tracking Preference Expression (DNT) — Compliance and Scope — https://www.w3.org/TR/tracking-compliance/ | W3C Tracking Protection WG | Note du 22 janv. 2019 | Usage permis « Security (fraud detection) » : détecter les incidents et protéger le service contre les activités frauduleuses, avec préférence pour des réponses graduées ; données de facturation/audit limitées à la transaction ; rétention « no longer than is proportionate to, and reasonably necessary for » | N | Standard abandonné (DNT), non contraignant en droit. Cité comme référence de principe de proportionnalité seulement | Appuie l'idée d'une journalisation de sécurité minimale, graduée et à durée limitée (4.3, 4.5) |
| S10 | OWASP Logging Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html | OWASP (communauté) | page courante, non datée | « Never log data unless it is legally sanctioned » ; exclure jetons, secrets, PII sensibles, valeurs de session (« consider replacing with a hashed value ») ; journaliser « when, where, who and what » | Co (référence reconnue) | Orienté sécurité applicative, pas affiliation. Date et version non lisibles dans l'extrait | Cadre pour les journaux d'anomalies : horodatage, type d'événement, identifiant interne, sans IP brute ni données personnelles (4.3) |
| S11 | OWASP Credential Stuffing Prevention Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html | OWASP | page courante, non datée | Le blocage par IP ne doit pas être « la défense principale » (contournement aisé) ; ne pas se fier à « une seule limite de volume prévisible » ; le fingerprinting « can potentially be spoofed » et bloquer sur non-correspondance n'est pas « practical » ; dégrader sans « user tracking or profiling » | Co | Parle de connexion, pas d'affiliation. Transposition par analogie | Montre que des règles de vélocité et IP sont contournables et génèrent des faux positifs, donc à utiliser comme signal pour revue humaine et non comme verdict |
| S12 | Stripe, Fraud prevention rules (Radar) — https://docs.stripe.com/radar/rules | Stripe | page courante | Règles « review » vs « block » : « If you're not sure how to apply block rules, we recommend using a review rule » ; mode « shadow » à 0 % pour évaluer sans effet ; déploiement progressif ; journal d'activité des règles (audit trail) ; surveiller les faux positifs | C (éditeur de paiement) | Domaine paiement par carte, pas affiliation. Vendeur de la solution | Méthode transférable : démarrer en observation, passer en revue humaine, bloquer en dernier ; historiser les changements de règles |
| S13 | Stripe, Risk settings and risk controls — https://docs.stripe.com/radar/risk-settings | Stripe | page courante | Niveau de risque « Elevated » : « This doesn't mean the payment is fraudulent. Consider reviewing the payment or applying additional checks » ; « Highest » : « Consider blocking ... or requiring additional verification » | C | Idem S12 | Appuie l'idée qu'un score élevé = déclencheur de revue, pas de sanction |

Source communautaire lue mais **non retenue comme preuve** : GitHub, issue FinesseStudioLab/Trivela n° 764 (29 juin 2026, auteur de pseudonyme). Elle propose pour des parrainages : score de risque « (velocity, shared device/IP fingerprint, circular graphs, new-account bursts) » et « flagged and held, not auto-rewarded ». C'est une proposition d'un projet inconnu, donc anecdotique. Elle n'est pas comptée dans les treize.

## 3. Synthèse

### 3.1 Modèles d'attribution et fenêtres usuelles — NON TRIANGULÉ

Aucune des sources lues (S1 à S13) ne décrit les modèles d'attribution de l'affiliation. Cette section ne repose donc sur aucune source lue. Elle indique l'état de connaissance général de l'auteur, à vérifier avant décision :

- Dernier clic : la vente est créditée au dernier lien d'affilié cliqué avant la commande. Modèle historique des réseaux, réputé vulnérable à l'insertion tardive de cookie (cookie stuffing, extensions de coupons). Non vérifié par lecture dans cette mission.
- Premier clic : la vente est créditée au premier lien. Plus stable contre l'insertion tardive, mais peut ignorer la dernière influence réelle. Non vérifié.
- Fenêtres usuelles : plusieurs dizaines de jours (valeurs de 30 jours souvent citées). Non vérifié ; aucune valeur n'est établie par une source lue.

Ce qui est **observé dans les sources lues** et reste pertinent : le droit des traceurs (S1, S2, S4) ne distingue pas le modèle d'attribution ; c'est le dépôt d'un traceur non essentiel qui exige le consentement. La règle pilote de NÉVARYS (conserver l'attribution déjà enregistrée sur la demande, sinon premier lien valide dans une fenêtre, sans écrasement) est un « premier lien valide, verrouillé », cohérent avec une attribution portée par la demande côté serveur plutôt que par un cookie.

### 3.2 Risques de fraude et signaux — partiellement triangulé

Triangulé par des sources lues (portée : détection d'abus automatisés, pas affiliation) :

- L'IP seule est contournable et crée des faux positifs (S11) ; une empreinte d'appareil est falsifiable et ré-identifiante (S8, S11). Trois documents, deux organismes (W3C, OWASP).
- Un score ou un signal de risque élevé ne vaut pas preuve de fraude ; la bonne réponse est la revue ou une vérification supplémentaire (S12, S13, S9 pour la « réponse graduée »). Trois documents, deux organismes (Stripe commercial, W3C norme).
- La lutte contre la fraude, comme finalité, n'exempte pas du consentement lorsqu'elle repose sur des traceurs (S1, S2, S4). Trois documents mais **un seul organisme** : conclusion à autorité unique (CNIL). Justification : c'est l'autorité de contrôle compétente pour ce cadre, et les trois pièces se recoupent. Mais elle vaut pour la France/UE, pas pour le Cameroun (question juridique 5.2).

Non triangulé (aucune source lue ; connaissance générale, à vérifier) : cookie stuffing, auto-référencement, abus de coupons, fraude au parrainage par comptes liés, détournement de marque. Signaux plausibles pour NÉVARYS, à confirmer en recherche complémentaire : plusieurs demandes depuis un même lien en très peu de temps ; demandeur et titulaire du lien partageant téléphone ou adresse de livraison ; annulations ou non-livraisons répétées sur un même lien ; demandes jamais concrétisées.

### 3.3 Contrôles sans sanction financière automatique

Appuyé par S9, S12, S13 (réponse graduée, revue avant blocage, mode observation) et S10 (journal sans donnée inutile) :

1. Observer d'abord (mode « shadow ») : enregistrer qu'une règle aurait déclenché, sans effet.
2. Mettre en revue humaine : l'anomalie place la demande ou la commission future en « à vérifier ».
3. Décider par personnel habilité, avec motif écrit.
4. Ne jamais déduire ni retenir automatiquement un montant sur une simple règle : aucune source lue ne soutient la sanction automatique.

### 3.4 Contestations

Aucune source lue sur les procédures de contestation d'affiliés. Principe de bonne gestion tiré de S12 (journal d'activité des règles et de leurs modifications, évaluation des faux positifs) : toute décision doit pouvoir être expliquée et réexaminée. Le détail (délai, interlocuteur, preuve) est à décider par le propriétaire (5.1).

## 4. Recommandations priorisées

Priorités : P1 = à fixer avant le LOT 04 ; P2 = à prévoir ; P3 = ultérieur. Elles respectent le contexte produit (un seul niveau, pas de droit d'entrée, pas de commission sur recrutement, liens opaques et révocables, attribution unique par vente, aucune décision LOT 05).

### 4.1 Règle d'attribution (P1)

- Attribution portée côté serveur par la demande : un code opaque dans le lien est lu à l'arrivée de la demande ; il est enregistré sur la demande elle-même (lien valide + horodatage). Aucun cookie de suivi non essentiel (S1, S2, S4). Si le visiteur doit être « reconnu » entre deux pages avant la demande, passer par le paramètre de lien dans l'URL de la session de navigation ou un état strictement nécessaire (par exemple panier, S5), et **valider cette conception par un juriste** avant tout stockage navigateur dédié.
- Règle pilote confirmée : (1) si la demande porte déjà une attribution, la conserver ; (2) sinon, premier lien valide dans la fenêtre ; (3) jamais d'écrasement.
- Journaliser l'ordre des liens rencontrés n'est pas nécessaire ; garder uniquement le lien retenu et son horodatage.
- Interdire le cumul avec le parrainage historique (une vente = une seule source ; si les deux existent, le parrainage historique garde la priorité ou la vente part en revue, selon décision propriétaire).

### 4.2 Fenêtre par défaut (P1/P2)

Aucune source lue ne fixe de valeur. Proposition de départ, **à valider par le propriétaire** : fenêtre configurable, **valeur par défaut courte (7 jours)** pour une prestation de beauté en réservation sur demande, avec possibilité de monter à 30 jours après observation. Justification : la fenêtre est un paramètre commercial, pas un seuil légal ; commencer court limite le risque d'attribution indue pendant la phase pilote. Les durées CNIL de 13 et 25 mois (S3) concernent la mesure d'audience et ne servent pas de repère ici.

### 4.3 Anomalies à journaliser sans donnée personnelle (P1)

Appuyé par S10 (« when, where, who and what » sans secrets ni PII), S9 (proportionnalité) et S8 (pas de fingerprinting).

À journaliser (événement, horodatage, identifiant interne du lien et de la demande, règle déclenchée) :

- nombre de demandes par lien sur une fenêtre courte, au-delà d'un seuil configurable ;
- tentatives d'attribuer une demande déjà attribuée (refus d'écrasement) ;
- attribution manuelle : auteur, motif, avant/après ;
- demande rattachée à un lien révoqué ou expiré ;
- taux élevé d'annulations ou de demandes non concrétisées par lien (agrégat, pas par personne) ;
- correspondance entre l'affilié et le demandeur lorsqu'elle est détectée par une comparaison interne (voir auto-attribution) : journaliser « correspondance oui/non », pas les valeurs comparées.

À ne pas journaliser : IP brute, user-agent complet, empreinte d'appareil, coordonnées du demandeur dans le journal d'anomalies, jetons de lien en clair (S10). Si une IP devait servir à une règle de débit, utiliser un compteur éphémère non conservé ou une valeur hachée à durée courte, sur validation juridique. Durée de conservation des journaux : à fixer par le propriétaire et le juriste (5.1, 5.2) ; proportionnée à la finalité (S9).

### 4.4 Auto-attribution (P1)

- Interdire par règle que le titulaire d'un lien soit crédité pour sa propre demande ou celle de son foyer.
- Détection par comparaison côté serveur au moment de la demande entre les données déjà détenues du compte affilié et celles de la demande (téléphone, adresse de livraison) ; le résultat est un **drapeau interne « à vérifier »**, sans refus automatique de la demande du client ni de la vente.
- Les faux positifs sont probables (famille, colocataires ; S11 pour l'IP et l'empreinte). Donc revue humaine obligatoire avant tout effet sur la commission future.
- Non triangulé par une source d'affiliation ; seule la logique « réponse graduée + revue » est appuyée (S9, S12, S13).

### 4.5 Suspension (P1/P2)

- Suspension du lien = **révocation du lien opaque** (fonction déjà prévue : liens révocables). Elle bloque les attributions futures ; elle ne touche pas aux attributions déjà enregistrées.
- Qui peut suspendre : personnel habilité uniquement ; motif obligatoire ; journal immuable de la décision (S12, journal d'activité).
- Étapes proposées : observation, signalement, revue, suspension temporaire du lien, décision finale. Aucune retenue financière automatique (3.3).
- Les effets sur les commissions déjà dues (retenue, annulation) relèvent du LOT 05 et ne sont pas décidés ici. Rappeler seulement : commission future sur vente nette encaissée, livrée et validée.
- Notification et droit de réponse de l'affilié avant décision finale : à décider (5.1).

### 4.6 Mentions de partenariat (P2)

Aucune source lue (FTC, ASA, ARPP bloquées). Principe à vérifier avec un juriste : tout affilié qui promeut NÉVARYS doit indiquer clairement son lien commercial. Prévoir dans les conditions du programme une obligation de mention et un modèle de formulation en français, à valider.

## 5. Questions ouvertes

### 5.1 Pour le propriétaire

1. Fenêtre par défaut : 7 jours (proposé) ou autre ? Révisable après combien de demandes observées ?
2. En cas de conflit entre parrainage historique et lien d'affilié : quelle source gagne, ou la vente part-elle en revue ?
3. Seuils d'alerte (demandes par lien et par période, taux d'annulation) : qui les fixe, qui les revoit, à quelle fréquence ?
4. Procédure de contestation : délai de réponse, interlocuteur, pièces acceptées, instance de recours.
5. Durée de conservation des journaux d'anomalies.
6. Le rattachement manuel avant conversion exige-t-il une double validation ?
7. Que fait-on d'une suspension : information de l'affilié, motif communiqué ou non ?

### 5.2 Pour un juriste

1. Droit applicable au Cameroun : la loi camerounaise sur la protection des données personnelles et les règles sur les traceurs (non lues dans cette mission) imposent-elles un consentement équivalent à l'article 82 français ? Les conclusions CNIL (S1, S2, S4) sont-elles transposables, ou NÉVARYS vise-t-il aussi des résidents de l'UE ?
2. Un code de lien dans l'URL, enregistré sur la demande côté serveur sans cookie, est-il un « accès à des informations stockées sur le terminal » ? Quelle base légale pour enregistrer le lien et l'horodatage ?
3. Une comparaison interne entre données de l'affilié et du demandeur (détection d'auto-attribution) est-elle admissible, et à quelles conditions d'information des personnes ?
4. Journaux d'anomalies : base légale, durée, information, droit d'accès, et traitement d'un affilié qui conteste un drapeau.
5. Statut de l'affilié (indépendant, consommateur) et mentions obligatoires de partenariat commercial applicables (références FTC/ASA/ARPP non lues).
6. Valeur contractuelle d'une clause de suspension sans retenue automatique et d'un droit de réponse.

## 6. Pour aller plus loin (recherche à refaire si l'accès réseau est élargi)

Hôtes à autoriser pour compléter R1 : www.ftc.gov, www.asa.org.uk, www.arpp.org, www.awin.com, help.impact.com, www.cj.com, rakutenadvertising.com, www.shareasale.com, www.legifrance.gouv.fr, eur-lex.europa.eu, www.edpb.europa.eu, ainsi qu'un accès à des travaux académiques (par exemple Edelman et Brandi, Snyder et Kanich sur le cookie stuffing). Sans eux, 3.1 et 3.2 (cookie stuffing, modèles d'attribution, fenêtres) restent non triangulés.
