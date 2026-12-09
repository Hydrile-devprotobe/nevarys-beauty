# R3 (LOT 04) — IAM, sessions et sécurité applicative pour un espace affilié (NÉVARYS BEAUTY)

> Sous-mission de recherche « IAM, sessions et sécurité applicative pour un espace affilié » — lot 04.
> Date de lecture des sources : **2026-12-08 / 2026-12-09**. Rédaction : sous-spécialiste IAM (agent Claude).
> Statut : document de recherche DOCUMENTAIRE, **non normatif** tant qu'il n'est pas validé par l'équipe. Aucun code, aucun
> fichier existant n'a été modifié ; aucun retrait n'est exécuté ni préparé techniquement ici.
> Prérequis lus, non recomptés : `docs/lot03/recherches/R3_IAM_SECURITE.md` (16 documents : OWASP, NIST, Django) et
> `docs/lot01/phase-E/03_SPEC_SECURITE_VIE_PRIVEE.md` (jetons HMAC, limiteurs atomiques, journal append-only, cookies `__Host-`).
> Les sources S1–S16 du lot 03 sont citées « (R3-lot03 Sx) » sans être recomptées.

Typologie des énoncés : **[NORME]** exigence normative d'une source lue ; **[BP]** bonne pratique ; **[HYPOTHÈSE]** choix
proposé par l'auteur, non issu d'une source lue ; **[NON LU]** information venue d'un résultat de moteur ou de la mémoire,
jamais utilisée comme preuve.

---

## 1. Méthode et comptage

### 1.1 Méthode

1. Chaque source du tableau a été **ouverte** avec l'outil de récupération web (page HTML ou fichier Markdown brut du dépôt
   officiel). Les extraits d'un moteur de recherche n'ont servi qu'à **trouver des URL** ; ils ne sont comptés nulle part.
2. **Limite d'outil** : la lecture passe par un modèle extracteur qui renvoie les passages demandés ; les citations ci-dessous
   sont celles qu'il a renvoyées (brèves, parfois reformulées quand il l'a signalé). Deux pages ont été lues **partiellement** :
   la référence des réglages Django (100 000 caractères sur 158 661, la partie « Sessions/Auth » n'a PAS été lue) et NIST
   SP 800-63B-4 en HTML (100 000 sur 352 134).
3. Aucun contournement des hôtes bloqués (voir § 2). Les alternatives autorisées utilisées : dépôt GitHub officiel d'OWASP
   (fichiers Markdown bruts d'ASVS 5.0), `cheatsheetseries.owasp.org`, `docs.djangoproject.com`, `www.w3.org`, MDN,
   `www.postgresql.org`.
4. Triangulation : une conclusion est **✅ triangulée** si elle est portée par ≥ 3 documents d'au moins 2 organismes
   distincts ; **◐** si 2 documents ou un seul organisme ; **◇ autorité unique** (justifiée) ; **✱ hypothèse**.

### 1.2 Décompte exact

**Documents nouveaux réellement lus (hors lot 03) : 18** (dont 1 lu partiellement, N12), répartis en **6 organismes** :

| Organisme | Documents nouveaux | Nombre |
|---|---|---|
| OWASP | Password Storage CS ; Forgot Password CS ; Credential Stuffing Prevention CS ; Transaction Authorization CS ; ASVS 5.0 V2 ; V6 ; V11 ; V14 ; Top 10 2021 A07 | 9 |
| Django Software Foundation | CSRF ; Passwords (hashers, validateurs) ; Settings (lecture partielle) | 3 |
| Jazzband (django-axes) | Installation ; Configuration | 2 |
| W3C | Good Practices for Capability URLs (TAG) ; Referrer Policy (CR) | 2 |
| Mozilla (MDN) | Referrer-Policy | 1 |
| PostgreSQL Global Development Group | INSERT (ON CONFLICT) | 1 |

Relectures **non comptées** (déjà au lot 03) mais avec **passages nouveaux** : ASVS 5.0 V7 (7.1.2, 7.2.3, 7.2.4, 7.4.3,
7.5.1–7.5.3) ; NIST SP 800-63B-4 HTML (§ 2.x timeouts, § 3.1.x limitation de débit) ; Django « Security in Django » (absence de
throttling, lue deux fois, donc non nouvelle).

**Objectif « au moins dix nouvelles sources » : atteint (18 documents ; total 9 + 3 + 2 + 2 + 1 + 1).** Réserve honnête : **l'indépendance est faible** — 9
documents sur 18 sont d'OWASP, et les deux documents Axes viennent d'un même projet. Ce qui n'a PAS pu être lu (hôtes bloqués) :
les CWE (639, 384, 307), les RFC/UUID, NIST CSRC/pages.nist.gov, et **toute source sur la prise de contrôle de compte dans les
programmes d'affiliation / fintech** (voir § 2). Ces manques sont portés dans les conclusions concernées.

---

## 2. Hôtes bloqués (aucun contournement tenté)

Erreur observée pour chacun : `getaddrinfo ENOTFOUND` (hôte hors des domaines autorisés de la session).

| Hôte | Source visée | Conséquence |
|---|---|---|
| `cwe.mitre.org` | CWE-639 (IDOR), CWE-384 (fixation de session), CWE-307 (tentatives excessives) | Aucune CWE lue. Les notions sont couvertes par ASVS/OWASP/Django mais **pas par la taxonomie CWE** |
| `www.rfc-editor.org`, `datatracker.ietf.org`, `www.ietf.org` | RFC 9562 (UUID v4/v7), autres RFC | Entropie des UUID tirée d'**ASVS 11.5.1** (qui dit « UUIDs do not respect this condition »), non du RFC |
| `csrc.nist.gov`, `pages.nist.gov` | NIST SP 800-63B-4 (versions officielles) | Compensé comme au lot 03 par le dépôt GitHub NIST (HTML ; le PDF fait foi) |
| `stripe.com` | « Scaling your API with rate limiters » | Aucun article d'ingénierie sur les limiteurs lu ; le jeton à seau est cité **[NON LU]** |
| `getverdict.com`, `help.awin.com`, `help.impact.com` | Fraude au paiement / prise de contrôle de compte d'affilié, vérification avant changement de coordonnées de paiement | **Aucune source ATO affiliation/fintech lue.** Les pratiques de réseaux (pause des paiements après changement bancaire, vérification d'identité) ne sont connues que par des extraits de moteur : **[NON LU]**, non utilisées comme preuve |
| `brandur.org` | Limiteurs GCRA | Non lu |
| `docs.python.org` | `secrets`, `uuid` | Non lu ; le choix `secrets.token_urlsafe(32)` du spec E reste sans citation de la doc Python |

Non essayés (consigne « arrêter après plusieurs échecs ») : CNIL, ANSSI, CIS, ISACA, droit camerounais. Chemins GitHub
inexistants (HTTP 404, aucune donnée) : WSTG « Account Enumeration » (deux URL), `0x22-V14…` (corrigé en `0x23-V14…`).

Pour combler : autoriser `cwe.mitre.org`, `www.rfc-editor.org` (ou `datatracker.ietf.org`), `csrc.nist.gov`, `pages.nist.gov`,
`docs.python.org`, `stripe.com`, `help.awin.com`, `help.impact.com`, puis relancer une passe ciblée.

---

## 3. Tableau des sources nouvellement lues

Colonnes : URL ; organisme/auteur ; date ; passages lus (citations brèves) ; indépendance ; limites ; application.
Les cheat sheets OWASP et les pages Django n'affichent pas de date de publication : « non datée, lue le 2026-12-09 ».

| # | Source (URL) | Organisme / auteur | Date | Passages réellement lus | Indépendance | Limites | Application |
|---|---|---|---|---|---|---|---|
| N1 | Password Storage CS — https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html | OWASP | non datée | « Use Argon2id with a minimum configuration of 19 MiB of memory, an iteration count of 2, and 1 degree of parallelism » ; scrypt (2^17) en repli ; bcrypt « legacy » avec facteur ≥ 10 et limite 72 octets ; « PBKDF2-HMAC-SHA256: 600,000 iterations » ; « A unique salt must be added to each password » ; pepper « should not be stored along with the generated hash » ; re-hachage à la prochaine connexion | OWASP (liée à ASVS) | Non datée ; valeurs minimales susceptibles d'évoluer | Choix du hacheur et des paramètres pour les mots de passe d'affiliés |
| N2 | Forgot Password CS — https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html | OWASP | non datée (cite NIST 800-63B-4 et ASVS 5.0 V6.4) | « Return a consistent message for both existent and non-existent accounts » ; « Ensure that the time taken … is uniform » ; jeton généré par « cryptographically secure random number generator », « Single use and expire after an appropriate period » ; limitation « per-account basis » et contre le brute-force de jeton dans l'URL ; « Referrer Policy tag with the no-referrer value » ; invalider les sessions après récupération ; e-mail de notification sans mot de passe | OWASP | Ne décrit pas le hachage des jetons (renvoie à Password Storage) | Récupération de compte affilié, candidature neutre, jetons à usage unique |
| N3 | Credential Stuffing Prevention CS — https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html | OWASP | non datée (cite ASVS 5.0 6.4.2) | « MFA is by far the best defense against the majority of password-related attacks » ; limitation « should consider a multitude of abuse scenarios, and not rely on a single predictable volume limit » ; blocage IP « should not be used as the sole or primary defense » ; CAPTCHA « not perfect » ; empreinte d'appareil « can potentially be spoofed » ; vérifier les mots de passe contre des jeux fuités ; ne PAS notifier une tentative à mot de passe faux, notifier un échec de MFA après mot de passe correct | OWASP | Ne traite pas le verrouillage par compte ni ses effets de bord (constaté) | Défense en couches de la connexion affilié |
| N4 | Transaction Authorization CS — https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html | OWASP | non datée | « the user should be able to identify the target account and amount » ; données de transaction « generated and stored on a server » puis transmises au composant d'autorisation ; si la transaction change, le code « could invalidate any previously entered authorization data » ; « Accept each authorization credential only once » ; « Using different methods to authenticate and to authorize » ; étapes à exécuter dans l'ordre ; TOCTOU, rétrogradation de méthode, rejeu, force brute | OWASP (seule source de ce type lue) | Orientée bancaire ; pas de durées chiffrées ; ni « hors bande » ni « liaison dynamique » en tant que termes | Liaison de l'autorisation au bénéficiaire et au montant ; changement de numéro de retrait |
| N5 | ASVS 5.0 V6 Authentication — https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x15-V6-Authentication.md | OWASP | ASVS 5.0, branche `master` | **6.2.1 (L1)** min. 8 car., 15 « strongly recommended » ; **6.2.9 (L2)** ≥ 64 car. permis ; **6.1.1/6.3.1 (L1)** défense contre le bourrage d'identifiants et le verrouillage malveillant ; **6.3.8 (L3)** pas de détection des utilisateurs valides par message, statut ou temps, « Registration and forgot password functionality must also have this protection » ; **6.4.2 (L1)** pas de questions secrètes / KBA ; **6.4.3 (L2)** la réinitialisation ne contourne pas le MFA ; **6.4.4 (L2)** perte de MFA ⇒ preuve d'identité « at the same level as during enrollment » ; **6.3.7 (L3)** notification après changement d'identifiant ; **6.4.6 (L3)** l'admin ne choisit pas le mot de passe ; **6.5.1** usage unique ; **6.5.4** ≥ 20 bits ; **6.5.5** hors bande 10 min, TOTP 30 s ; **6.6.1** SMS seulement si numéro déjà validé, interdit en L3 ; **6.6.2** code lié à la requête d'origine ; **6.6.3** limitation de débit | OWASP (même famille qu'ASVS du lot 03) | Numérotation différente de la version du lot 03 (V6.3.x/6.5.x) ; extraction par modèle | Mots de passe, récupération, MFA, énumération |
| N6 | ASVS 5.0 V11 Cryptography — https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x20-V11-Cryptography.md | OWASP | ASVS 5.0 | **11.5.1 (L2)** valeurs non devinables : CSPRNG et « at least 128 bits of entropy », avec la note « UUIDs do not respect this condition » ; **11.5.2 (L3)** CSPRNG fiable sous charge ; **11.4.2 (L2)** mots de passe via une « computationally intensive » KDF approuvée, paramètres « based on current guidance » | OWASP | Pas de valeurs chiffrées de coût | Identifiants opaques, hachage |
| N7 | ASVS 5.0 V14 Data Protection — https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x23-V14-Data-Protection.md | OWASP | ASVS 5.0 | **14.2.1 (L1)** « the URL and query string do not contain sensitive information, such as an API key or session token » ; **14.3.2 (L2)** `Cache-Control: no-store` ; **14.1.2/14.2.4 (L2)** documenter et appliquer la journalisation des données sensibles ; **14.2.7 (L3)** suppression automatique des données obsolètes | OWASP | L'extraction n'a trouvé aucune exigence sur Referer | Liens à jeton, journal, conservation |
| N8 | ASVS 5.0 V2 Validation and Business Logic — https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x11-V2-Validation-and-Business-Logic.md | OWASP | ASVS 5.0 | **2.4.1 (L2)** « anti-automation controls are in place to protect against excessive calls » ; **2.3.2** limites métier appliquées ; **2.3.1 (L1)** flux dans l'ordre des étapes ; **2.3.5 (L3)** « high-value business logic flows require multi-user approval » | OWASP | Textes tronqués par l'extraction | Limites candidature/lien ; retraits futurs : double approbation |
| N9 | OWASP Top 10 2021, A07 — https://raw.githubusercontent.com/OWASP/Top10/master/2021/docs/en/A07_2021-Identification_and_Authentication_Failures.md | OWASP | édition 2021 | Description : bourrage d'identifiants, « weak or ineffective credential recovery », « Exposes session identifier in the URL », « Does not correctly invalidate Session IDs » ; prévention : MFA, messages identiques, délai progressif sans déni de service, nouvel identifiant de session fort après connexion, expiration inactive et absolue | OWASP | Passages partiellement reformulés ; édition 2021 | Justification de risque |
| N10 | Django 5.2 — CSRF — https://docs.djangoproject.com/en/5.2/ref/csrf/ | Django Software Foundation | 5.2 | « the value of the secret is changed each time a user logs in » ; jeton de formulaire masqué à chaque réponse ; contrôle d'`Origin` puis, en HTTPS sans `Origin`, « strict referer checking » ; **sous-domaines** : peuvent poser des cookies et « circumvent the CSRF protection » ; HSTS requis ; **`Referrer-Policy: no-referrer` « cause[s] a CSRF failure on requests with "unsafe" methods »** | Éditeur du framework | Ne décrit pas `rotate_token` (constaté) | CSRF de l'espace affilié ; conflit avec `no-referrer` |
| N11 | Django 5.2 — Passwords — https://docs.djangoproject.com/en/5.2/topics/auth/passwords/ | Django Software Foundation | 5.2 | « uses PBKDF2 by default » ; liste des hacheurs par défaut ; nombre d'itérations non indiqué (augmenté à chaque version) ; Argon2 « not the default … requires a third-party library » et « recommends immediate use of Argon2 » ; mise à niveau automatique à la connexion ; `MinimumLengthValidator` (8), `CommonPasswordValidator` (20 000 mots) ; **attaque temporelle d'énumération** entre hash ancien et utilisateur inexistant, atténuée par `harden_runtime` | Éditeur | Paramètres Argon2 par défaut non cités | Hacheur et énumération temporelle |
| N12 | Django 5.2 — Settings (lecture partielle) — https://docs.djangoproject.com/en/5.2/ref/settings/ | Django Software Foundation | 5.2 | `CSRF_COOKIE_SAMESITE` défaut `'Lax'` ; `SECURE_REFERRER_POLICY` défaut `'same-origin'` | Éditeur | **Sections Sessions/Auth non lues** (troncature) ; valeurs `SESSION_COOKIE_AGE` etc. **non citées** | Défauts d'en-têtes |
| N13 | django-axes — Installation — https://github.com/jazzband/django-axes/blob/master/docs/2_installation.rst | Jazzband (django-axes) | branche `master` | « AxesStandaloneBackend should be the first backend in the AUTHENTICATION_BACKENDS list » ; réglages `AXES_ENABLED`, `AXES_HTTP_RESPONSE_CODE` | Projet communautaire | Page d'installation seulement | Axes existant au dépôt |
| N14 | django-axes — Configuration — https://github.com/jazzband/django-axes/blob/master/docs/4_configuration.rst | Jazzband | branche `master` | `AXES_FAILURE_LIMIT` défaut 3 ; `AXES_COOLOFF_TIME` : « If None, lockout is permanent » ; `AXES_LOCKOUT_PARAMETERS` défaut `["ip_address"]`, combinaisons possibles (ex. `["ip_address", ["username","user_agent"]]`) ; gestionnaire **base de données** (« persist until removed ») vs **cache** (« less secure … can be purged ») vs dummy (« effectively disables ») ; avertissement : en-têtes d'IP « must be secure and trusted » sinon « the client can spoof IP addresses » ; caches locaux par processus ; `AXES_SENSITIVE_PARAMETERS` masque identifiant et IP dans les journaux | Projet communautaire | Rien sur l'énumération de noms d'utilisateur (constaté) | Limiteur de connexion persistant |
| N15 | W3C TAG — Good Practices for Capability URLs — https://www.w3.org/TR/capability-urls/ | W3C Technical Architecture Group ; éditrice Jeni Tennison | **First Public Working Draft, 18 février 2014** (non destiné à devenir une Recommandation) | « Capability URLs grant access to a resource to anyone who has the URL » ; « should also avoid being guessable » (UUID cité en exemple) ; « Capability URLs should expire » ; fuite par `Referer` ; apparaissent dans « application logs … and in browser history » ; « Third party scripts … can access that URL » ; exposition aux raccourcisseurs « such as t.co » ; `rel="noreferrer"` | W3C (indépendant d'OWASP) | Brouillon de 2014 ; l'exemple UUID est contredit par ASVS 11.5.1 | Liens de suivi, liens d'invitation, partage |
| N16 | W3C — Referrer Policy — https://www.w3.org/TR/referrer-policy/ | W3C ; éditeurs J. Eisinger, E. Stark (Google) | Candidate Recommendation **26 janvier 2017** | `no-referrer` : « no referrer information is to be sent along with requests » ; § 10.1 : `origin`, `origin-when-cross-origin`, `unsafe-url` peuvent faire fuiter l'URL ; § 1.2 : les URL à capacité peuvent fuiter par le Referer ; défaut de l'époque `no-referrer-when-downgrade` | W3C | Défaut périmé (voir N17) | Choix de la politique de Referer |
| N17 | MDN — Referrer-Policy — https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy | Mozilla (MDN) | non datée | `no-referrer` : en-tête « omitted » ; `same-origin` : chemin et requête envoyés seulement en même origine ; **défaut actuel `strict-origin-when-cross-origin`** ; `unsafe-url` « will leak potentially-private information » | Mozilla (indépendant de W3C/OWASP, documentation de navigateur) | Descriptif, non normatif | Valeur explicite recommandée |
| N18 | PostgreSQL — INSERT — https://www.postgresql.org/docs/current/sql-insert.html | PostgreSQL Global Development Group | doc « PostgreSQL 19 » (courante à la lecture) | « ON CONFLICT DO UPDATE guarantees an atomic INSERT or UPDATE outcome … even under high concurrency » ; `RETURNING` renvoie les lignes réellement insérées ou mises à jour | Éditeur de la base | Pas de modèle de limiteur ; version 19 (vérifier la version déployée) | Compteur atomique du limiteur persistant |

*Total : 18 lignes = 18 documents nouveaux (OWASP 9, Django 3, Axes 2, W3C 2, MDN 1, PostgreSQL 1).*

---

## 4. Synthèse triangulée

Légende : ✅ ≥ 3 documents et ≥ 2 organismes ; ◐ moins ; ◇ autorité unique ; ✱ hypothèse. « Org. » = organismes distincts.

**C1 — Hacher les mots de passe avec une fonction à coût mémoire (Argon2id) et migrer à la connexion.** N1 (Argon2id ≥ 19 MiB, t=2, p=1 ;
PBKDF2-HMAC-SHA256 600 000 itérations si FIPS), N6 (11.4.2 KDF approuvée, paramètres « current guidance »), N11 (Argon2
recommandé, absent par défaut, mise à niveau à la connexion). ✅ (OWASP + Django ; N1/N6 de la même famille).

**C2 — Nouveau jeton de session à chaque authentification, fin de toutes les autres sessions à un changement de facteur, durées
d'inactivité et absolue.** N5 + ASVS V7 relu (7.2.4 nouveau jeton y compris à la ré-authentification ; 7.4.3 fin des autres sessions ;
7.3.1/7.3.2) ; N9 (nouvel ID après connexion, expiration inactive et absolue) ; N2 (invalider les sessions après récupération) ;
N10 (le secret CSRF change à chaque connexion) ; lot 03 (S2, S12, S13 : `cycle_key`, `get_session_auth_hash`). ✅ (OWASP, Django, NIST
pour les plafonds de durée au lot 03). Limite : aucune source nouvelle ne chiffre une durée ; les valeurs retenues sont des hypothèses.

**C3 — Ré-authentification complète avant toute modification d'attribut sensible, liée à l'opération.** ASVS V7 relu (7.5.1 L2 ;
7.5.3 L3 « further authentication » pour les opérations très sensibles) ; N5 (6.4.3 la réinitialisation ne contourne pas le MFA ;
6.4.4 preuve d'identité au niveau de l'inscription) ; N4 (autorisation liée au bénéficiaire et au montant, usage unique,
invalidation si les données changent, méthode d'authentification ≠ méthode d'autorisation) ; N8 (2.3.5 approbation multi-utilisateur
des flux à forte valeur). ◐ : un seul organisme (OWASP) ; les pratiques de réseaux d'affiliation (pause des paiements après changement
bancaire, vérification d'identité) sont **[NON LU]**. La liaison « bénéficiaire + montant » repose sur **◇ N4** : unique source lue ;
justification : c'est le seul document lu qui traite précisément de l'autorisation d'une transaction ; à confirmer par une source
bancaire/fintech indépendante dès que `help.awin.com`, `help.impact.com` ou équivalent seront joignables.

**C4 — Limitation de débit multicouche, jamais par IP seule, sans verrouillage permanent exploitable.** N3 (« not rely on a single
predictable volume limit » ; IP « not the sole or primary defense ») ; N5 (6.1.1 prévenir le verrouillage malveillant ; 6.3.1 ; 6.6.3
codes) ; N8 (2.4.1 anti-automatisation) ; N2 (par compte ; jeton dans l'URL) ; N9 (délai progressif sans déni de service) ; NIST
800-63B-4 relu (§ 3.1.1.2 « rate-limiting mechanism that effectively limits the number of failed authentication attempts ») ;
Django (« does not throttle requests », lot 03 S16) ; N14 (Axes verrou temporaire configurable). ✅ (OWASP, NIST, Django/Axes).

**C5 — Limiteur persistant et atomique en base.** N18 (upsert atomique « even under high concurrency ») ; N14 (gestionnaire base :
persistance ; cache : « less secure », purgeable ; caches locaux par processus) ; spec E § 8 (incrément atomique + clé HMAC). ◐
(2 organismes lus + le spec projet) ; la comparaison avec un seau à jetons industriel (Stripe) est **[NON LU]**.

**C6 — Ne pas permettre l'énumération de comptes (message, statut, durée), y compris à l'inscription/candidature et à la
récupération.** N5 (6.3.8 L3, formulation explicite pour l'inscription et le mot de passe oublié) ; N2 (message cohérent,
durée uniforme) ; N9 (messages identiques) ; N11 (écart temporel entre hash ancien et utilisateur inexistant, `harden_runtime`) ;
spec E § 2 (réponse neutre). ✅ (OWASP, Django). Limite : WSTG (test d'énumération) non joignable (404).

**C7 — Identifiants opaques : CSPRNG, ≥ 128 bits, usage unique/expiration pour les jetons ; un UUID n'est pas un secret.** N6 (11.5.1 : 128
bits, « UUIDs do not respect this condition ») ; ASVS V7 relu (7.2.3 128 bits) ; N2 (CSPRNG, usage unique, expiration, limitation
de la force brute du jeton dans l'URL) ; N15 (inaccessibilité par devinette, expiration — **mais cite l'UUID comme exemple** : divergence, tranchée en faveur
d'ASVS 5.0, plus récent et normatif) ; lot 03 S4 (un identifiant complexe ne remplace pas le contrôle d'accès). ✅ sur le principe ;
◐ sur l'UUID : le RFC 9562 n'a pas pu être lu (bloqué) ; on sait seulement par ASVS qu'il ne satisfait pas 128 bits.

**C8 — Fuite d'un lien à jeton : Referer, journaux, historique, scripts tiers, raccourcisseurs.** N15 (journaux, historique, scripts
tiers, `t.co`, `rel="noreferrer"`), N16 (`no-referrer` ; l'URL peut fuiter), N17 (valeurs, défaut `strict-origin-when-cross-origin`),
N2 (`no-referrer` sur la page de réinitialisation), N7 (14.2.1 pas de donnée sensible dans l'URL ; 14.3.2 `no-store`), N9 (ID de session
dans l'URL), N10 (**nuance** : `no-referrer` peut casser le CSRF des POST). ✅ (W3C, Mozilla, OWASP, Django). Divergence de défaut de
navigateur (W3C 2017 `no-referrer-when-downgrade` ; MDN actuel `strict-origin-when-cross-origin` ; Django `same-origin`) : **toujours
poser l'en-tête explicitement**.

**C9 — Journal sans secret ni donnée personnelle, avec conservation définie.** N7 (14.1.2, 14.2.4, 14.2.7), N14 (masquage des
paramètres sensibles par défaut dans Axes), N15 (les URL se retrouvent dans les journaux d'accès), lot 03 S3/S7 (V16.2.5). ◐ → ✅ avec
le lot 03.

**C10 — Compte affilié séparé du back-office.** Aucune source nouvelle n'est nécessaire : lot 03 (ASVS V8, NIST AC-5/AC-6) et spec E § 3 ;
N10 ajoute que des sous-domaines partagés permettent de contourner le CSRF (isoler l'espace affilié de tout domaine non maîtrisé). ◐.

---

## 5. Recommandations concrètes (Django 5.2 / PostgreSQL)

Tout ce qui est chiffré sans source est **[HYPOTHÈSE]**. Rien ci-dessous n'exécute ni ne prépare de retrait réel : les interfaces
(demande de changement de numéro, demande de retrait) restent sous le drapeau de configuration « aucun retrait réel » du spec E § 8.

### 5.1 Stockage de mot de passe

1. **Argon2id en premier** dans `PASSWORD_HASHERS` (extra `django[argon2]`), PBKDF2 conservé en suite pour la mise à niveau
   transparente à la connexion (N11) ; paramètres **au moins** ceux d'OWASP (19 MiB, t=2, p=1 — N1). **À vérifier** : les paramètres par
   défaut du hacheur Django Argon2 n'ont pas été lus ; les fixer explicitement si l'on veut garantir ≥ N1. Si Argon2 est écarté
   (contrainte de dépendance), PBKDF2-SHA256 ≥ 600 000 itérations (N1) en acceptant le coût CPU.
2. Politique de longueur : minimum **12 à 15** (ASVS 6.2.1 : 8 minimum, 15 « strongly recommended » ; N5), maximum permissif ≥ 64 caractères
   (6.2.9) avec **plafond technique anti-déni de service, par ex. 128** ✱ ; pas de règles de composition ni de rotation périodique ✱
   (NIST lot 03, non revérifié ici) ; `CommonPasswordValidator` + `UserAttributeSimilarityValidator` (N11).
3. Contrôle de mots de passe compromis (N3 le recommande) : **question ouverte** car un service externe (Pwned Passwords) ajoute un hôte
   sortant ; alternative locale : liste embarquée plus large que les 20 000 de Django.
4. Pas de questions secrètes ni d'indices (6.4.2), pas de « 4 derniers chiffres » (DEC-249, cohérent) ; l'administrateur ne choisit
   jamais le mot de passe d'un affilié (6.4.6) : il déclenche un lien de réinitialisation.
5. Identité affilié **distincte** : modèle/profil séparé, `is_staff=False`, aucun groupe WORKSHOP, backend d'authentification propre ; un
   test refuse l'accès WORKSHOP à tout compte affilié (spec E § 3 ; lot 03 § 6.1). Pas de compte partagé.

### 5.2 Session (durée, rotation, révocation par époque)

1. **Rotation** : `login()` (cycle_key, lot 03 S13) à toute authentification **et** à toute ré-authentification réussie (ASVS 7.2.4) ;
   le secret CSRF change à la connexion (N10) : prévoir le rechargement de page.
2. **Durées** [HYPOTHÈSE dans les plafonds lus] : inactivité **30 min**, durée absolue **12 h** pour la session affilié ordinaire (NIST AAL2
   ≤ 1 h / ≤ 24 h ; ASVS 4.0.3 L2 30 min, lot 03) ; **fenêtre de ré-authentification récente** pour les actions sensibles : **5 à 10 min** ✱
   (aucune source ne chiffre cette fenêtre ; ASVS 6.5.5 donne 10 min comme durée maximale d'un code hors bande, ce qui borne la
   durée de vie du défi lui-même). Stockage serveur (base), pas de cookies signés (lot 03 S13). `SESSION_COOKIE_AGE` et valeurs par
   défaut Django : **non lus** (N12 tronqué) ; les fixer explicitement.
3. **Révocation par époque** : champ entier `epoque_session` sur l'identité affilié, incorporé dans `get_session_auth_hash()` (mécanisme
   documenté au lot 03 S12) **et** copié dans la session ; un middleware compare à chaque requête. Incrémenter : suspension,
   changement ou ajout de facteur MFA, changement de mot de passe, **changement de numéro de retrait**, réinitialisation, « fermer toutes les
   sessions », détection d'abus. Fondement : ASVS 7.4.3 (fin des autres sessions après changement de facteur), 7.5.2 (l'utilisateur peut terminer
   ses sessions après ré-authentification), N2 (invalider sessions **et liens de récupération en cours** après récupération).
4. **Liste « mes sessions » (affilié)** avec clé **hachée** seulement (lot 03 § 6.6, V16.2.5) ; plafond de sessions simultanées à documenter
   (ASVS 7.1.2).
5. Cookies `__Host-` HttpOnly Secure SameSite=Lax (existant) ; **espace affilié sur le même hôte**, pas sur un sous-domaine partagé avec des tiers (N10).
6. CSRF sur tout POST (existant) ; pages porteuses de jeton **et** de POST : voir 5.7 (conflit `no-referrer`).

### 5.3 Ré-authentification (step-up)

- **Déclencheurs** : changement de numéro de retrait (Mobile Money), création de demande de retrait (future), changement d'e-mail/téléphone de
  contact, ajout/retrait d'un facteur MFA, fermeture des autres sessions (ASVS 7.5.1, 7.5.3 ; N4).
- **Liaison à l'opération** (N4) : le défi mentionne le **nouveau numéro masqué** (et plus tard le montant) ; le code d'autorisation est à
  **usage unique** (N4 ; ASVS 6.5.1), lié à la requête d'origine (6.6.2), invalidé si le numéro ou le montant change entre la demande et la
  confirmation (N4), durée ≤ 10 min (6.5.5). Étapes dans l'ordre imposé côté serveur (ASVS 2.3.1).
- **Facteur** : mot de passe **+** TOTP. Le TOTP existe côté WORKSHOP (`accounts/mfa.py`) ; **le réutiliser pour les affiliés est un choix à valider**
  (inscription obligatoire avant toute activation des retraits). **Le numéro à changer ne peut pas être son propre canal de vérification** ;
  le SMS/WhatsApp automatique n'est de toute façon pas autorisé (spec E § 1) et ASVS 6.6.1 le déconseille (interdit en L3).
- **Après changement de numéro** : époque de session incrémentée ; notification **à l'ancien canal** et au canal de contact (N2, N3,
  ASVS 6.3.7) ; **délai de carence avant tout retrait** vers le nouveau numéro et **revue humaine** ✱ : aucune source lue ne l'impose
  (pratiques de réseaux d'affiliation **[NON LU]**) — à décider avec le métier.
- **Perte du TOTP** : preuve d'identité de niveau équivalent à l'inscription (ASVS 6.4.4), jamais par KBA (6.4.2), traitée par une personne
  habilitée distincte de l'opérateur de retraits ✱ ; la réinitialisation ne contourne pas le MFA (6.4.3).
- **Futurs retraits** : double approbation (demandeur ≠ approbateur, lot 03 § 6.4 ; ASVS 2.3.5 L3).

### 5.4 Limitation de débit (candidature, connexion, lien)

- **Persistance** : table de compteurs PostgreSQL, incrément `INSERT … ON CONFLICT DO UPDATE … RETURNING` (N18), clé = HMAC à clé dédiée
  de `portée:valeur` (spec E § 8), aucun identifiant en clair ; **jamais de cache local ni mémoire de processus** (N14). Axes (existant) : garder le
  gestionnaire **base** ; ne pas utiliser le gestionnaire cache en production (N14).
- **Couches** (N3, N5, N8) : par **compte** (candidature : par e-mail/téléphone HMAC), par **adresse** (signal, jamais seul : N3 ; CGNAT : spec E § 8),
  **globale** par fonction (plafond absolu). Pour l'IP : n'utiliser l'en-tête de proxy que s'il est maîtrisé (N14 : sinon falsifiable).
- **Verrouillage temporaire** et progressif (N9 ; ASVS 6.1.1 : empêcher le verrouillage malveillant) : par ex. 5 échecs puis délai croissant
  jusqu'à 15 min ✱ ; Axes par défaut = 3 échecs, verrou permanent si `COOLOFF_TIME=None` (N14) : **à régler explicitement**. Un verrou par compte
  seul permet à un tiers de bloquer un affilié : combiner compte + adresse (`AXES_LOCKOUT_PARAMETERS` combiné, N14).
- **Candidature** : plafonds par jour/IP/identifiant, réponse identique que le candidat existe ou non (5.5), file de revue humaine ;
  CAPTCHA seulement en renfort (« not perfect », N3).
- **Lien/code public** : limiteur sur les essais de code invalide et sur la création de liens (force brute et énumération, N2).
- **Codes TOTP/défis** : limitation spécifique (ASVS 6.6.3) et décompte non réinitialisé par la régénération d'un code (NIST relu, § 3.1.3.2).
- Fenêtre : fenêtre glissante ou seau à jetons plutôt que fenêtre fixe (rafale 2× à la frontière — constat du spec E ; sans source externe lue).

### 5.5 Énumération de comptes

- Connexion : message **unique** pour identifiant inconnu / mot de passe faux / compte suspendu (lot 03 S6 ; ASVS 6.3.8).
- Récupération et **candidature** : message neutre, **travail équivalent** (même nombre de requêtes SQL, même gabarit, e-mail envoyé de façon
  asynchrone) — N2 et N5 6.3.8 incluent explicitement l'inscription et le mot de passe oublié.
- **Attaque temporelle** : tout compte (même inexistant) subit un calcul de hachage du même coût ; si des hachages anciens subsistent, utiliser
  `harden_runtime` (N11) et migrer les hachages.
- Statuts HTTP identiques (200/302 selon le même schéma) et pas de différence de durée : exiger un test comparatif **par le nombre de requêtes**,
  pas par chronométrage (spec E § 8).

### 5.6 Identifiants opaques de liens et de codes publics

- Distinguer **trois objets** ✱ : (a) **identifiant interne** (clé primaire, jamais exposé) ; (b) **code public d'affilié** (partagé volontairement dans des
  liens de promotion : c'est un identifiant **non secret**, il ne donne aucun accès, ne contient aucune donnée personnelle et n'est pas déductible
  du nom) ; (c) **jeton privé** (invitation, récupération, lien de suivi privé) : secret de capacité.
- **Jeton privé** : `secrets.token_urlsafe(32)` (256 bits, spec E § 1) ⇒ au-dessus de ASVS 11.5.1 (≥ 128 bits) ; stocké sous forme **HMAC** (clé dédiée),
  unique, expirant, **usage unique** pour invitation/récupération (N2), révocable, comparaison à temps constant ; **ne pas utiliser un UUID v4 seul**
  comme secret (ASVS 11.5.1 ; le RFC n'a pas pu être lu). Jamais un identifiant séquentiel ni dérivé de `SECRET_KEY` (spec E § 8).
- **Code public** [HYPOTHÈSE] : 8 à 10 caractères d'un alphabet sans ambiguïté (base 32, sans O/0/I/1), tirés par CSPRNG, **sans signification** ; ses ~40 à 50 bits
  ne le rendent PAS non devinable : il faut donc (i) un limiteur sur sa résolution, (ii) une **réponse uniforme** pour un code inconnu/suspendu, (iii) aucune
  donnée sensible derrière lui. Un code public doit **pouvoir être révoqué et remplacé** sans casser le compte.
- **Contrôle d'accès objet** malgré tout (IDOR, lot 03 S4) : l'affilié ne voit que **ses** lignes (requêtes restreintes à `affilie=request.user`).
- Interdire l'utilisation d'un jeton privé comme identifiant dans une URL **partagée publiquement** ; pour les liens à jeton : N15/N16/N7 (5.7).

### 5.7 Fuite de liens et journaux (liens à jeton, partage)

- Pages à jeton : `Cache-Control: no-store, private` (ASVS 14.3.2), `X-Robots-Tag: noindex`, aucun lien sortant ni script tiers (N15), `rel="noreferrer"` sur
  les rares liens (N15, N10), en-tête de politique de Referer **explicite** (N17 : défauts divergents).
- **Point d'attention à trancher** : le spec E demande `no-referrer` sur les pages de suivi ; N10 avertit que `Referrer-Policy: no-referrer` « cause[s] a
  CSRF failure on requests with "unsafe" methods ». Règle proposée ✱ : `no-referrer` sur les pages **sans POST** (lecture de suivi) ; `same-origin`
  (N17 : chemin envoyé seulement en même origine) sur les pages à jeton **qui portent un formulaire POST** ; **à tester** avec le comportement réel des navigateurs
  (Origin envoyé en POST) au LOT 02.
- **Jetons hors URL quand c'est possible** (ASVS 14.2.1) : échanger le jeton d'invitation contre une session puis **rediriger** vers une URL sans jeton ; jeton à usage
  unique consommé à la première lecture.
- **Journaux d'accès / proxy** : masquer le chemin et la requête des routes à jeton (N15, N7) ; N14 montre qu'Axes masque déjà identifiant et IP par défaut.
- **Raccourcisseurs** (N15) : ne jamais envoyer un lien privé via un raccourcisseur ; les liens publics de promotion peuvent l'être mais sont non secrets.

### 5.8 Journal sûr

- **Liste blanche de clés** (spec E § 8) : identifiants opaques, code d'action, résultat, époque, `id_requete` ; **jamais** mot de passe, secret TOTP, jeton, valeur
  de numéro de retrait en clair (au plus « 4 derniers caractères » ou empreinte HMAC), nom, téléphone, e-mail, adresse IP en clair si évitable (clé de limiteur =
  HMAC) (ASVS 14.1.2, 14.2.4 ; lot 03 S3).
- Les entrées de changement de numéro enregistrent **qu'un changement a eu lieu**, la méthode de step-up utilisée et l'époque, pas l'ancien ni le nouveau
  numéro. Les échecs d'authentification et de limitation sont journalisés (N9) ; **pas d'e-mail de notification pour un simple mot de passe faux** (N3).
- Conservation : durée à définir (ASVS 14.2.7 : suppression planifiée) ; **à valider juridiquement** (spec E § 6).
- Append-only et chaînage de hachage : voir spec E § 8 ; aucune nouvelle source ici.

---

## 6. Questions ouvertes

1. **Taxonomie CWE** (639, 384, 307) et **RFC 9562** non lus : à relancer dès autorisation de `cwe.mitre.org` et `www.rfc-editor.org` ; pas de changement attendu mais la
   citation normative manque.
2. **Prise de contrôle de compte dans les programmes d'affiliation / fintech** : aucune source lue ; la carence avant retrait et la revue humaine d'un changement de
   numéro sont des hypothèses (5.3). Souhaitable : une source réseau d'affiliation + une source réglementaire/bancaire.
3. **Paramètres Argon2 par défaut de Django** et réglages de session par défaut (`SESSION_COOKIE_AGE`, etc.) : non lus (page tronquée / non ouverte).
4. **TOTP pour les affiliés** : réutilisation de `accounts/mfa.py` ou sous-système distinct ? Récupération du TOTP sans centre d'appels dédié ? Passkeys (NIST lot 03) hors périmètre court terme ?
5. **Contrôle des mots de passe compromis** : service externe (hôte sortant, vie privée) ou liste locale ?
6. **Fenêtre de ré-authentification récente** (5–10 min), durées d'inactivité/absolue, plafond de sessions simultanées : décisions d'équipe, aucune source ne les fixe.
7. **`no-referrer` vs CSRF** sur les pages à jeton avec formulaire (5.7) : test de non-régression à prévoir ; mise à jour du test `storefront/tests/test_achat.py` (spec E § 8).
8. **Code public d'affilié** : longueur, alphabet, politique de rotation, traitement d'un code déjà diffusé après suspension.
9. **Délai de carence et revue humaine** d'un nouveau numéro de retrait : valeur, responsable, séparation d'avec l'approbation des retraits.
10. **Conformité** : durée de conservation des journaux, statut juridique de l'affilié et obligations de déclaration restent à soumettre à un conseil local (spec E § 6) ; aucune source juridique lue.
11. **Indépendance des sources** : 9 documents sur 18 sont d'OWASP ; les conclusions C3, C5, C9 reposent surtout sur OWASP ou sur des hypothèses.

---

## 7. Limites

- Lecture via un modèle extracteur (citations brèves, parfois reformulées) ; N12 et NIST relu partiellement ; ASVS lu sur la branche `master` (peut évoluer) ; OWASP Top 10 en
  édition 2021.
- N15 est un **brouillon W3C de 2014** et N16 une **Candidate Recommendation de 2017** : les défauts de navigateur ont changé depuis (N17).
- Les cheat sheets OWASP et les pages Django ne portent pas de date de publication.
- Aucun audit du code existant (`accounts/mfa.py`, limiteurs, journal) n'a été fait pour ce document ; les recommandations ne sont pas confrontées à l'implémentation.
