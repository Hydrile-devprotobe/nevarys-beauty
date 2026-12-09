# R8 — Récupération de compte et vérification e-mail / téléphone (espace affilié NÉVARYS BEAUTY)

Date de la recherche : 2026-12-09. Périmètre : recherche documentaire uniquement, aucun code, aucun envoi réel.

**Statut du seuil : ATTEINT (16 documents effectivement lus ; voir réserves de diversité ci-dessous).**

## 0. Réserves d'honnêteté (à lire en premier)

1. **Diversité d'organismes insuffisante par rapport à la demande.** Le bac à sable réseau n'autorise que quelques hôtes. Cinq organismes ont été réellement lus : OWASP, Django Software Foundation, NIST (via le dépôt GitHub officiel `usnistgov/800-63-4`), GSMA et CNIL (recommandation mots de passe 2022). Je n'ai lu **aucune** source ANSSI, NCSC, IETF, Google ou Microsoft, et aucun article de presse sur le SIM swap.
2. **Hôtes refusés (échec de résolution DNS, non contournés) :** `pages.nist.gov` et `www.ncsc.gov.uk` (**réessayés après l'annonce d'autorisation du coordinateur : toujours non résolus**, donc non lus), `nvlpubs.nist.gov`, `csrc.nist.gov`, `asvs.owasp.org`, `www.rfc-editor.org`, `datatracker.ietf.org` (RFC 4226 et 6238 non lus), `cnil.fr` (nu ; `www.cnil.fr` a fonctionné), `cyber.gouv.fr`, `support.google.com`, `learn.microsoft.com`, `securelist.com`, `issafrica.org`, `www.businessdailyafrica.com`, `techpoint.africa`. Pour obtenir les RFC, l'ANSSI, la CNIL, le NCSC et les guides Google/Microsoft, ces hôtes doivent être autorisés dans les paramètres réseau de la session.
3. **Méthode de lecture.** Les pages ont été récupérées par l'outil WebFetch, qui renvoie un résumé produit par un petit modèle (sauf le PDF GSMA, que j'ai extrait moi-même avec `pdftotext` et lu directement). Les citations ci-dessous sont donc au mieux fidèles au résumé ; à vérifier à la source avant tout usage normatif. Les numéros de section NIST de la page « événements » sont signalés par l'outil comme inférés.
4. **NIST 800-63B-4 : version.** Lu depuis la branche `main` du dépôt officiel (version « 63-4 » en cours de publication sous forme de pages HTML). Je n'ai pas pu confirmer la date de la version finale. Le fichier « authenticators » a été lu sur ses 100 000 premiers caractères sur 111 566 (la fin n'a pas été lue). **800-63A : non lu.**
5. **Résultats de WebSearch non lus comme documents** (snippets seulement, non comptés) : guide ANSSI v2.0 du 8 oct. 2021 (la recommandation « R8 » proscrivant les codes OTP par SMS est rapportée par un snippet : **non vérifiée**), recommandation CNIL MFA de mars 2025, chiffres Interpol/Kenya (+327 % en 2025, non vérifiés, sources de seconde main).

## 1. Fiches documentaires (16 documents lus)

Légende « Indép. » : indépendance de la source vis-à-vis d'un intérêt commercial.

### D1. OWASP Forgot Password Cheat Sheet
- URL : https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html — OWASP (communautaire). Date/version : non affichée par la page (version courante).
- Lu : intégralité du résumé (réponses uniformes, temps de réponse constant, CSPRNG, usage unique + expiration, limitation par compte, jeton en query string, lien construit sur domaine en dur, `Referrer-Policy: no-referrer`, PIN 6 à 12 chiffres par canal tiers puis session limitée, pas de connexion automatique, notification sans mot de passe, invalidation des sessions et des liens en cours, pas de verrouillage de compte sur « mot de passe oublié »).
- Indép. : élevée (non commerciale). Limites : ne dit pas explicitement de hacher les jeton (renvoie à Password Storage) ; rien sur la journalisation.
- Application : base du flux de récupération affilié.

### D2. OWASP Authentication Cheat Sheet
- URL : https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html — OWASP. Version courante.
- Lu : énumération de comptes (réponse générique, temps, code HTTP), récupération, changement d'e-mail/identifiants (ré-authentification, deux nonces à durée limitée, notification à l'ancienne adresse), limitation/verrouillage (compteur par compte, pas par IP), journalisation, MFA.
- Indép. : élevée. Limites : pas de section dédiée à la notification de changement de mot de passe ; pas de procédure de fin des autres sessions.
- Application : changement de canal (e-mail / téléphone) avec double confirmation et notification à l'ancien canal.

### D3. OWASP Multifactor Authentication Cheat Sheet
- URL : https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html — OWASP.
- Lu : risques SMS/voix (SIM swap, coût des envois à abuser), atténuations (surveiller changements de numéro/SIM), récupération qui ne doit pas contourner la MFA, notification hors bande à tout changement de facteur, ré-authentification avant changement, « délais » pour comptes à forte valeur, limites strictes et TTL court, codes de secours à usage unique.
- Indép. : élevée. Limites : aucun chiffre (tentatives, longueur).
- Application : coeur de la période de refroidissement et de la limite d'envois (coût SMS).

### D4. OWASP Logging Cheat Sheet
- URL : https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html — OWASP.
- Lu : données à ne pas journaliser (mots de passe, identifiants de session, jetons, secrets, valeurs sensibles d'URL, données bancaires) ; événements d'authentification toujours journalisés ; assainissement CR/LF ; pseudonymisation des identifiants.
- Indép. : élevée. Limites : exemples orientés Java.
- Application : journal d'audit sans secret (voir §3.12).

### D5. OWASP Session Management Cheat Sheet
- URL : https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html — OWASP.
- Lu : renouvellement de l'ID après changement de privilège (dont mot de passe) ; entropie d'ID d'au moins 64 bits (128 recommandés) ; invalidation côté serveur.
- Indép. : élevée. Limites : **ne dit pas** explicitement de révoquer toutes les sessions après un changement de mot de passe (inférence).
- Application : révocation de sessions après récupération (couvert par D7 et D9).

### D6. OWASP ASVS 5.0, chapitre V6 Authentification
- URL : https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x15-V6-Authentication.md — OWASP. Version : non indiquée dans le fichier (branche `master`, dossier `5.0`).
- Lu : V6.4.1 à 6.4.6, V6.5.1 à 6.5.8, V6.6.1 à 6.6.4, V6.3.5/6.3.7/6.3.8, V6.1.1. Points clés : codes hors bande à usage unique (6.5.1), CSPRNG (6.5.3), au moins 20 bits d'entropie (6.5.4), validité maximale 10 min (6.5.5), SMS seulement pour numéros validés avec alternative et information sur les risques (6.6.1), code lié à la demande (6.6.2), limitation de débit (6.6.3), notification des changements d'authentification (6.3.7, L3), pas d'énumération y compris « mot de passe oublié » (6.3.8, L3), pas de questions secrètes (6.4.2), réinitialisation ne contournant pas la MFA (6.4.3).
- Indép. : élevée. Limites : paraphrase par l'outil ; numérotation à reconfirmer sur la release officielle 5.0.0.
- Application : grille de vérification des critères d'acceptation.

### D7. OWASP ASVS 5.0, chapitre V7 Gestion de session
- URL : https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x16-V7-Session-Management.md — OWASP.
- Lu : 7.4.3 (proposer de terminer les autres sessions après changement/suppression de facteur, y compris récupération), 7.4.1, 7.4.2, 7.5.1 (ré-authentification complète avant modification de l'e-mail, du téléphone, de la MFA ou des infos de récupération), 7.5.2, 7.2.4.
- Indép. : élevée. Limites : 7.4.3 est formulé comme « option » (L2), plus faible que ce qu'impose OWASP Forgot Password après compromission.
- Application : révocation des sessions ; ré-authentification avant changement de numéro de retrait.

### D8. OWASP ASVS 5.0, chapitre V16 Journalisation
- URL : https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md — OWASP.
- Lu : 16.3.1 (toutes opérations d'authentification journalisées, succès et échecs), 16.2.5 (journalisation selon niveau de protection : masquage/hachage), 16.5.1 (message générique pour les erreurs sensibles).
- Indép. : élevée. Limites : paraphrase.
- Application : journal d'audit.

### D9. Django 5.2, « Using the Django authentication system »
- URL : https://docs.djangoproject.com/en/5.2/topics/auth/default/ — Django Software Foundation. Version 5.2. Lu : 100 000 premiers caractères sur 101 871.
- Lu : `PasswordResetView` n'envoie rien (sans erreur) si l'adresse est inconnue, inactive ou sans mot de passe utilisable ; avertissement explicite sur l'attaque de **temporisation** (l'envoi du courriel coûte du temps) ; `get_session_auth_hash()` (HMAC du hash du mot de passe) invalide toutes les sessions au changement de mot de passe ; `update_session_auth_hash()` conserve la session courante et fait pivoter la clé de session ; dépendance à `SECRET_KEY`.
- Indép. : élevée (documentation de l'éditeur). Limites : ne décrit ni `PASSWORD_RESET_TIMEOUT` ni le générateur de jeton en détail.
- Application : comptes affiliés distincts (modèle utilisateur dédié ou profil) : vérifier que le modèle hérite d'`AbstractBaseUser`.

### D10. Django 5.2, référence des réglages
- URL : https://docs.djangoproject.com/en/5.2/ref/settings/ — DSF. Lu : `PASSWORD_RESET_TIMEOUT` (défaut 259 200 s = 3 jours ; la doc précise que le réduire ne protège pas réellement contre la force brute, car le jeton y résiste sans délai ; il limite surtout l'exploitation d'archives d'e-mails), `SECRET_KEY_FALLBACKS`, `PASSWORD_HASHERS` (PBKDF2 par défaut), `AUTH_PASSWORD_VALIDATORS` (vide par défaut).
- Indép. : élevée. Limites : lu en deux passes (le texte entier n'a pas été passé en revue).
- Application : réglages à définir explicitement pour les affiliés.

### D11. Django 5.2, code source `django/contrib/auth/tokens.py`
- URL : https://raw.githubusercontent.com/django/django/5.2/django/contrib/auth/tokens.py — DSF. Lu via résumé (WebFetch) ; **la copie locale installée** `.venv/lib/python3.13/site-packages/django/contrib/auth/tokens.py` est citée par grep (lignes 79 et 107) dans le dépôt NÉVARYS.
- Constat : jeton = horodatage en base 36 + HMAC-SHA256 tronqué (un caractère sur deux) ; valeur hachée = `pk + hash du mot de passe + last_login + horodatage + e-mail` ; comparaison en temps constant ; expiration vérifiée après la signature. Conséquence : le jeton est **sans état** (pas de stockage), s'invalide au changement de mot de passe, à la connexion (`last_login`) et au changement d'e-mail, **mais n'est pas strictement à usage unique** tant que ni mot de passe ni `last_login` ne changent. Il ne convient pas à un code numérique court.
- Indép. : élevée (code source). Limites : lecture via résumé.
- Application : acceptable pour un lien e-mail ; ne pas l'utiliser pour les codes de vérification de numéro.

### D12. Django 5.2, « Cryptographic signing »
- URL : https://docs.djangoproject.com/en/5.2/topics/signing/ — DSF. Lu : `TimestampSigner`, `max_age`, `salt` (espaces de noms de signature), `dumps/loads`.
- Constat : une valeur signée est lisible (base64), valable jusqu'à expiration, **sans usage unique intégré** (la page n'aborde pas le rejeu ; il faut tracer les valeurs consommées en base).
- Indép. : élevée. Application : ne pas utiliser seul pour des jetons de récupération ; toujours un sel dédié par usage.

### D13. NIST SP 800-63B-4, section 4 (Gestion des événements d'authentificateur), récupération de compte
- URL : https://raw.githubusercontent.com/usnistgov/800-63-4/main/sp800-63b/events/index.html — NIST (agence fédérale américaine). Version : projet 63-4 sur `main`, date non confirmée.
- Lu : 4.2 (récupération = toujours une notification), 4.2.1.1 (codes enregistrés : au moins 64 bits, **stockés hachés** avec fonction à sens unique approuvée, vérification limitée, invalidés après usage et renouvelés), 4.2.1.2 (codes émis : au moins six chiffres décimaux ; validité maximale **10 min pour SMS/voix, 24 h pour e-mail**, 21/30 jours courrier ; adresses de récupération vérifiées par code ; au moins deux adresses de récupération), 4.2.2 (AAL2 : deux codes de méthodes différentes, ou un code + un authentificateur monofacteur lié, ou re-vérification d'identité), 4.1.2.1 (ajout d'authentificateur : notification par un mécanisme **indépendant** de la transaction), 4.2.3 et 4.6 (au moins deux adresses de notification ; instructions claires et contact en cas de contestation).
- Indép. : élevée. Limites : numéros de section inférés par l'outil ; cadre pensé pour des CSP à grande échelle (IAL/AAL), à transposer.
- Application : modèle de durée de vie et de notification.

### D14. NIST SP 800-63B-4, section 3 (Authentificateurs), hors bande, OTP, limitation
- URL : https://raw.githubusercontent.com/usnistgov/800-63-4/main/sp800-63b/authenticators/index.html — NIST. Lu : 100 000 caractères sur 111 566.
- Lu : 3.1.2 (codes de secours : 6 chiffres minimum, usage unique, hachés ; salés et limités si < 112 bits), 3.1.3.1 (**l'e-mail ne doit pas servir d'authentification hors bande**), 3.1.3.2 (secret ≥ 6 chiffres, valable **≤ 10 min**, usage unique ; limitation obligatoire si < 64 bits ; **un nouveau secret ne remet pas à zéro le compteur d'échecs**), 3.1.3.3 (le RTC/SMS est un authentificateur **restreint**, un changement de numéro est une nouvelle liaison ; le vérificateur DEVRAIT tenir compte de « device swap, SIM change, number porting » avant d'envoyer par RTC ; il doit proposer des alternatives), 3.1.4 (OTP : 6 chiffres minimum, un seul usage), 3.2.2 (au plus **100** échecs consécutifs avant désactivation de l'authentificateur ; défis anti-robots et délais croissants permis).
- Indép. : élevée. Limites : pour les 11 566 derniers caractères, non lus.
- Application : paramètres chiffrés du §3.

### D15. GSMA, « Mobile money fraud typologies and mitigation strategies »
- URL : https://www.gsma.com/mobilefordevelopment/wp-content/uploads/2024/03/GSMA-Fraud-Typologies-04-03-24.pdf — GSMA Mobile Money (financé par la Fondation Gates), mars 2024, 57 pages. PDF extrait avec `pdftotext` et lu directement (pages 20 à 22, 46 à 47).
- Lu : définition du SIM swap (le fraudeur fait porter le numéro de la victime sur une SIM qu'il contrôle), SIM swap vs prise de contrôle de compte, usurpation par de faux agents du service client, pour obtenir PIN et pièce d'identité, **le fraudeur modifie les coordonnées de contact du compte pour empêcher la victime de reprendre le contrôle et de recevoir les alertes**, complicité d'employés, biométrie à l'enregistrement des SIM (un répondant cite −90 % de SIM swap en Tanzanie), réduction du délai de validité des OTP, verrouillage de la SIM par l'abonné (USSD) avec swap possible uniquement en boutique avec pièces.
- Indép. : moyenne à élevée (association d'opérateurs : intérêt sectoriel ; enquête auprès d'opérateurs). Limites : le rapport est centré sur l'opérateur, pas sur une application tierce ; chiffres d'enquête auto-déclarés ; **recommande la « modification fréquente forcée des mots de passe »**, contraire à NIST (voir §4).
- Application : modèle de menace du futur numéro de retrait Mobile Money.

### D16. CNIL, « Mots de passe : recommandations pour maîtriser sa sécurité »
- URL : https://www.cnil.fr/fr/mots-de-passe-une-nouvelle-recommandation-pour-maitriser-sa-securite — CNIL (autorité française de protection des données), publiée le 14 octobre 2022 (délibération n° 2022-100 du 21 juillet 2022). Lu via résumé WebFetch.
- Lu : limitation des tentatives (blocage après 10 échecs avec déblocage ; **3 tentatives** lorsque l'utilisateur détient aussi un matériel comme une carte SIM), pas de stockage en clair, fonction non réversible avec sel (scrypt, Argon2 cités), renouvellement périodique **plus recommandé** pour les comptes standards, risque lié aux questions secrètes, notification en 72 h à la CNIL en cas de compromission.
- Indép. : élevée (autorité publique). Limites : ne détaille aucun canal de réinitialisation ; cadre RGPD français, non applicable tel quel au Cameroun.
- Application : appuie la limite stricte (3 à 5 essais par défi) quand une SIM intervient, et la non-obligation de renouvellement.

## 2. Ce qui n'a pas pu être lu (liste franche)
RFC 4226 (HOTP), RFC 6238 (TOTP), NIST 800-63A, ANSSI, CNIL (recommandation MFA 2025), NCSC UK, Google, Microsoft, articles de presse africains sur le SIM swap. Les affirmations de ce document à leur sujet sont **limitées** à ce que les sources lues (NIST, ASVS, GSMA) en disent.

## 3. Synthèse triangulée

Sources de chaque ligne : OWASP (D1 à D8), Django (D9 à D12), NIST (D13, D14), GSMA (D15), CNIL (D16).

| # | Sujet | Convergence | Valeur retenue pour NÉVARYS |
|---|---|---|---|
| 3.1 | **Entropie des jetons** | NIST : codes enregistrés ≥ 64 bits ; ASVS 6.5.4 : ≥ 20 bits (plancher), 6.6.3 suggère 64 bits ; OWASP Session : ≥ 64 bits, 128 recommandés. | Lien e-mail : 256 bits (`secrets.token_urlsafe(32)`). Code numérique : 6 chiffres (≈ 20 bits, plancher NIST/ASVS) uniquement avec limitation stricte ; 8 chiffres recommandés pour le numéro de retrait. |
| 3.2 | **Stockage haché** | NIST 4.2.1.1 : codes enregistrés hachés ; ASVS 6.5.2 : sous 112 bits, hachage de mot de passe salé ; au-delà, hachage standard suffisant. OWASP Forgot : « stocké de façon sécurisée ». | Jeton à 256 bits : SHA-256 (ou HMAC avec clé serveur) suffit. Code numérique court : HMAC-SHA256 avec clé serveur + sel par enregistrement (un SHA-256 nu d'un code à 6 chiffres se casse en un million d'essais). Ne jamais stocker en clair. |
| 3.3 | **Expiration** | NIST : SMS/voix 10 min, e-mail 24 h ; ASVS 6.5.5 : ≤ 10 min hors bande ; Django : défaut 3 jours (et la doc admet que l'expiration n'est pas le contrôle principal). | Code (SMS simulé) : 10 min max, 5 recommandées. Lien e-mail de récupération : 1 h (≤ 24 h NIST). Le défaut Django de 3 jours est trop long pour des profils monétisés : surcharger. |
| 3.4 | **Usage unique** | NIST, ASVS 6.5.1, OWASP : unanimes. Django : **non garanti** par `PasswordResetTokenGenerator` ni par `signing` (D11, D12). | Table de jetons avec `consumed_at`, consommation atomique (`UPDATE ... WHERE consumed_at IS NULL`). |
| 3.5 | **Invalidation à l'usage et au changement de mot de passe** | OWASP Forgot : invalider les liens en cours ; Django : le hash du mot de passe est dans la valeur du jeton ; NIST : code invalidé après usage. | Au succès : consommer le jeton, invalider tous les autres jetons ouverts de ce compte, en créer aucun nouveau. Idem au changement de mot de passe ou de canal. |
| 3.6 | **Limites de débit** | NIST 3.2.2 : ≤ 100 échecs avant désactivation ; < 64 bits : limitation obligatoire et un nouveau secret **ne réinitialise pas** le compteur ; OWASP : par compte, pas par IP ; ASVS 6.6.3. | Voir §5 (valeurs proposées, plus strictes que 100, car code court). Limites **par compte ET par destinataire ET par IP** pour les envois ; le compteur d'échecs survit à la régénération du code. |
| 3.7 | **Réponses uniformes (anti-énumération)** | OWASP, ASVS 6.3.8 (L3), Django D9 : unanimes ; Django signale l'attaque par **temporisation** (l'envoi coûte du temps). | Même message, même code HTTP, même forme de page ; envoi hors chemin de réponse (tâche différée ou envoi simulé à durée constante). |
| 3.8 | **Révocation des sessions après récupération** | ASVS 7.4.3 : proposer ; OWASP Forgot : invalider après compromission suspectée ; Django : se fait « gratuitement » par le hash de session au changement de mot de passe. | Révoquer **toutes** les sessions affiliées par défaut (sessions DB) ; ne pas connecter automatiquement (OWASP Forgot). |
| 3.9 | **Notification à l'ancien canal** | NIST 4.1.2.1/4.2.3/4.6 : notification obligatoire, canal indépendant de la transaction, instructions de contestation ; OWASP Authentication : notification à l'ancienne adresse lors du changement d'e-mail ; ASVS 6.3.7 (L3) ; GSMA : le fraudeur change les coordonnées pour couper les alertes. | À tout changement de mot de passe, d'e-mail, de téléphone, de numéro de retrait, notifier l'**ancien** canal ET le canal conservé, avec lien « ce n'était pas moi ». |
| 3.10 | **Période de refroidissement** | OWASP MFA : « délais » pour comptes à forte valeur ; ASVS 7.5.1 : ré-authentification avant changement de téléphone/infos de récupération ; GSMA : le verrou SIM impose un passage en boutique. **Aucun document lu ne fixe une durée chiffrée.** | Voir §5 : durée de **72 h** proposée comme décision de conception (pas une exigence sourcée). |
| 3.11 | **Risques SMS OTP / SIM swap** | NIST : RTC « restreint », tenir compte de SIM change/porting (SHOULD), proposer des alternatives ; ASVS 6.6.1 : SMS seulement sur numéros validés, alternatives et information sur les risques (interdit à L3) ; OWASP MFA : sensible au SIM swap, coût des envois ; GSMA : SIM swap et complicités internes avérés. | Le SMS prouve seulement « le détenteur actuel de la SIM », pas « le détenteur légitime ». Ne jamais en faire l'unique garde d'une opération monétaire. |
| 3.12 | **Vérification du numéro par code** | NIST 3.1.3.3 : un numéro défini ou changé = nouvelle liaison ; ASVS 6.6.1/6.6.2 : numéro validé ; code lié à la demande. | Code lié à (compte, numéro, objectif, demande) ; numéro non actif tant que non confirmé. |
| 3.13 | **Journalisation sans secret** | OWASP Logging, ASVS 16.2.5/16.3.1 : journaliser toutes les opérations d'authentification ; jamais jetons, mots de passe, ID de session ; pseudonymiser. | Journal d'audit : type d'événement, ID de compte, ID de demande, motif d'échec, empreinte courte du destinataire (jamais le code ni le jeton, ni le numéro/e-mail complet). |

### Contradictions et tensions relevées
1. **Fréquence de changement de mot de passe.** GSMA (D15) cite parmi les contrôles « des changements de mot de passe fréquents imposés » ; la CNIL (D16, lue) ne le recommande plus pour les comptes standards, et NIST, OWASP et, selon un snippet **non lu**, l'ANSSI, le déconseillent le renouvellement périodique forcé. Retenu : ne pas forcer, renouveler sur suspicion de compromission.
2. **E-mail hors bande.** NIST 3.1.3.1 interdit l'e-mail comme authentification hors bande, alors que NIST 4.2.1.2 admet un code de récupération envoyé par e-mail (24 h) et ASVS 6.3.6 (L3) interdit l'e-mail comme facteur. Résolution : l'e-mail est un canal de **récupération et de notification**, pas un facteur de connexion.
3. **Durée de validité.** Django : 3 jours par défaut ; NIST : 24 h pour l'e-mail, 10 min pour SMS ; ASVS : 10 min hors bande. Retenu : valeurs courtes, la doc Django elle-même minimise l'intérêt d'un délai long.
4. **Révocation des sessions : fort ou faible.** ASVS 7.4.3 (« proposer une option ») vs OWASP Forgot (invalidation après compromission suspectée). Retenu : révocation par défaut.
5. **Usage unique.** Les sources de normes l'exigent ; Django ne le garantit pas pour ses générateurs sans état (D11, D12). C'est un écart d'implémentation, pas de norme.
6. **SMS.** ASVS L3 exclut SMS/téléphone, NIST le tolère comme restreint avec alternatives. Pour des utilisateurs camerounais sur téléphones modestes, SMS (et USSD) est souvent le seul canal : le risque est accepté mais **compensé** (refroidissement, plafonds, notification).
7. **Limite de 100 essais (NIST) vs OWASP « strict ».** 100 est un plafond de désactivation, pas une cible : pour un code à 20 bits, c'est beaucoup trop permissif (voir §5).

## 4. Pertinence pour le contexte NÉVARYS
- **Utilisateurs camerounais sur téléphones modestes** : e-mail souvent non consulté, SMS dominant. Prévoir un code court saisissable (pas seulement un lien), compatible numéros à 9 chiffres (+237), et un message clair en français.
- **Numéro de retrait Mobile Money** : la cible financière de l'attaque est précisément « changer le numéro de retrait puis encaisser ». GSMA décrit ce schéma (le fraudeur change les coordonnées pour couper les alertes). Priorité : **refroidissement + notification à l'ancien numéro/e-mail + blocage des retraits en cours de refroidissement**.
- **Sessions DB** : le dépôt utilise `SESSION_ENGINE = django.contrib.sessions.backends.db` (`nevarys/settings/base.py:165`) ; le test utilise MD5 comme hasher (tests uniquement, `nevarys/settings/test.py:19`). Les sessions DB permettent une révocation ciblée par compte.

## 5. Recommandations concrètes (adaptateurs locaux simulés)

Les valeurs chiffrées sont des **choix de conception** déduits des planchers cités, pas des exigences sourcées, sauf mention.

### 5.1 Architecture des adaptateurs
- Interface `Notifier` avec deux implémentations de développement : `LocalEmailAdapter` et `LocalSmsAdapter`. Elles **n'envoient rien** : elles écrivent dans une table ou un fichier de « boîte d'envoi simulée » (`outbox`) visible en développement et en test uniquement.
- L'adaptateur reçoit : destinataire, modèle, charge utile. **Le code ou le lien clair apparaît uniquement dans l'outbox simulée**, jamais dans les journaux applicatifs, jamais en production (verrou de réglage : le mode simulé est refusé si `DEBUG=False` sans variable explicite).
- Les adaptateurs retournent un résultat opaque `{accepté, id_message}` ; la logique métier ne connaît pas le transport (changement vers un canal réel sans toucher au flux).
- Simuler aussi les échecs (délai, rejet, numéro invalide) pour tester le comportement uniforme.

### 5.2 Modèle de données (une seule table de « défis » pour tout)
`VerificationChallenge` : `id`, `account_id`, `purpose` (`password_reset`, `email_verify`, `phone_verify`, `payout_number_change`), `channel`, `target_fingerprint` (HMAC du destinataire, pas le destinataire clair), `secret_hash` (HMAC-SHA256 clé serveur + sel), `created_at`, `expires_at`, `consumed_at`, `failed_attempts`, `locked_at`, `request_id`. Contrainte : un seul défi actif par (compte, finalité) ; un nouveau défi invalide l'ancien **sans remettre à zéro le compteur d'échecs** (NIST 3.1.3.2).

### 5.3 Valeurs proposées
- Lien de récupération par e-mail : jeton 256 bits, validité 1 h, usage unique. Ne pas utiliser `PasswordResetTokenGenerator` seul (non à usage unique strict) ; s'il est conservé pour le lien, y ajouter la table de consommation. Fixer `PASSWORD_RESET_TIMEOUT` à 3600 s.
- Code numérique (vérification de numéro, changement de numéro de retrait) : 8 chiffres, validité 10 min (5 min recommandées), lié à (compte, numéro, finalité, demande) (ASVS 6.6.2).
- Échecs : 5 essais par défi, puis verrouillage du défi ; 10 échecs cumulés par compte et par heure, puis pause de 1 h (le **verrouillage du compte entier est à éviter**, OWASP Forgot ; verrouiller le défi, pas le compte).
- Envois : 3 par destinataire et par heure, 10 par compte et par jour, plafond par IP ; chaque envoi coûte (OWASP MFA).
- Réponses : formulaire « mot de passe oublié » renvoie toujours le même message et le même code HTTP ; envoi différé.
- Récupération réussie : consommer le jeton, invalider tous les autres défis du compte, changer le mot de passe, **supprimer toutes les sessions affiliées** (ou s'appuyer sur le hash de session Django), ne pas connecter automatiquement, notifier l'e-mail et le téléphone enregistrés avec lien « ce n'était pas moi ».
- Changement de numéro de retrait : ré-authentification complète (ASVS 7.5.1), code sur le **nouveau** numéro et confirmation sur l'**ancien** canal ; état `pending` ; **refroidissement de 72 h** (choix de conception) pendant lequel les retraits sont gelés ou limités au numéro ancien ; notification à l'ancien numéro/e-mail à l'ouverture et à l'activation ; annulation en un clic depuis l'ancien canal ; un changement de mot de passe/e-mail dans les 72 h précédentes prolonge le refroidissement.
- Signal « SIM change/porting » (NIST SHOULD) : non disponible côté application sans API d'opérateur ; le remplacer par un signal indirect : changement récent de numéro, mot de passe récemment récupéré, nouvelle session.
- Pas de questions secrètes (ASVS 6.4.2). Pas de MFA contourné par la récupération (ASVS 6.4.3).

### 5.4 Journalisation (audit sans secret)
Événements : `challenge_created`, `challenge_sent`, `challenge_failed`, `challenge_consumed`, `challenge_locked`, `recovery_completed`, `sessions_revoked`, `payout_number_change_requested/activated/cancelled`. Champs : horodatage, ID de compte, finalité, canal, `request_id`, empreinte courte du destinataire, motif de rejet. **Jamais** : code, jeton, mot de passe, numéro ou e-mail complets, ID de session. Assainir CR/LF (OWASP Logging).

### 5.5 Tests à écrire au lot de réalisation
Réponse identique compte existant / inexistant (corps, code, durée dans une tolérance) ; usage unique sous concurrence ; compteur non remis à zéro par régénération ; expiration ; invalidation croisée des défis ; révocation des sessions ; refroidissement ; absence de secret dans les journaux (test sur la capture de logs).

## 6. Ce qu'il faudra pour un canal réel (LOT 06)
1. **Fournisseur SMS** avec couverture Cameroun (opérateurs locaux), identifiant d'expéditeur enregistré, accusés de livraison, coûts par SMS, plafonds. Contraintes réglementaires locales : **non étudiées** dans ce document.
2. **Fournisseur e-mail transactionnel** : SPF, DKIM, DMARC sur le domaine d'envoi, liens construits sur un domaine en dur (OWASP Forgot), gestion des rebonds.
3. Secrets de fournisseur hors du code ; retraits simulés **désactivés** par réglage en production.
4. Repli quand le SMS échoue (aucun SMS n'est garanti) : second canal (e-mail), pas de contournement de la vérification.
5. **Signal opérateur** (SIM change, portage) : à étudier (APIs d'opérateurs ou d'agrégateurs ; GSMA mentionne le verrou SIM et la biométrie à l'enregistrement, mais cela relève des opérateurs). Pas de promesse tant qu'une API n'est pas confirmée.
6. Surveillance et alertes (pics d'envois, échecs en rafale), procédure humaine de récupération assistée (à ré-vérifier selon ASVS 6.4.4/6.4.6 : l'administrateur peut déclencher une réinitialisation mais ne choisit jamais le mot de passe).
7. Revue juridique des données personnelles (numéros de téléphone) : **à faire**, hors périmètre de cette recherche.
8. Compléter la recherche avec les sources non lues (RFC 4226/6238, ANSSI, CNIL, NCSC, Google, Microsoft, 800-63A) dès que les hôtes seront autorisés.

## 7. Sources (URL)
- https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x15-V6-Authentication.md
- https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x16-V7-Session-Management.md
- https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md
- https://docs.djangoproject.com/en/5.2/topics/auth/default/
- https://docs.djangoproject.com/en/5.2/ref/settings/
- https://raw.githubusercontent.com/django/django/5.2/django/contrib/auth/tokens.py
- https://docs.djangoproject.com/en/5.2/topics/signing/
- https://raw.githubusercontent.com/usnistgov/800-63-4/main/sp800-63b/events/index.html
- https://raw.githubusercontent.com/usnistgov/800-63-4/main/sp800-63b/authenticators/index.html
- https://www.gsma.com/mobilefordevelopment/wp-content/uploads/2024/03/GSMA-Fraud-Typologies-04-03-24.pdf
- https://www.cnil.fr/fr/mots-de-passe-une-nouvelle-recommandation-pour-maitriser-sa-securite
