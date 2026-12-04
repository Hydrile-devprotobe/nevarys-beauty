# R3 — IAM et sécurité du back-office WORKSHOP (NÉVARYS BEAUTY)

> Sous-mission de recherche « IAM et sécurité d'un back-office » — lot 03.
> Date de la recherche : **2026-12-04**. Rédaction : sous-spécialiste IAM (agent Claude).
> Statut : document de recherche, **non normatif pour le projet** tant qu'il n'est pas validé par l'équipe.

---

## 1. Mission et méthode

### 1.1 Question posée

Quels référentiels établis encadrent, pour un back-office Django 5.2 (WORKSHOP, MFA TOTP déjà en place, petite équipe au Cameroun) :
rôles et moindre privilège (RBAC), refus par défaut, contrôle d'accès au niveau objet (IDOR), séparation des tâches
(demandeur ≠ approbateur, exécution ≠ rapprochement), comptes partagés, invitation / suspension / révocation,
invalidation des sessions selon le risque, délais de session, MFA des comptes internes, journal d'audit, et contrôles
compensatoires pour petite équipe ?

### 1.2 Méthode

1. Ouverture effective de chaque page (outil de récupération web ou téléchargement direct du fichier officiel). Aucune
   source n'est citée sur la seule foi d'un extrait de moteur de recherche.
2. Les passages cités ci-dessous sont ceux renvoyés par la lecture de la page. **Limite d'outil** : la lecture web passe
   par un modèle qui extrait les passages demandés ; certains sont tronqués (« … ») ou paraphrasés lorsqu'il l'a signalé.
   Pour NIST SP 800-53, le texte a été extrait directement du catalogue OSCAL JSON officiel (aucune reformulation).
3. Restriction réseau de la session : plusieurs domaines ne sont pas résolus (voir § 3). Conformément à la consigne, **aucun
   contournement** ; NIST SP 800-63B-4 a été lu sur le dépôt GitHub officiel de NIST (`usnistgov/800-63-4`), qui publie la
   version HTML du document — ce n'est pas un contournement mais une publication officielle de l'organisme (le README précise
   que les PDF restent la version faisant foi).
4. Triangulation : une exigence est dite **triangulée** quand elle est portée par au moins 3 sources d'au moins 2 organismes
   distincts (OWASP, NIST, Django Software Foundation). Limite : seuls **3 organismes** ont pu être lus ; les documents OWASP
   entre eux ne sont pas indépendants.
5. Typologie des énoncés :
   - **[NORME]** exigence normative (« SHALL », « Verify that… » d'ASVS, contrôle NIST) ;
   - **[BP]** bonne pratique (cheat sheets, documentation éditeur) ;
   - **[HYPOTHÈSE]** adaptation proposée pour la petite équipe, non issue d'une source lue.

### 1.3 Décompte

- **16 documents distincts réellement lus**, issus de **3 organismes** (OWASP : 9 ; NIST : 2 ; Django : 5).
- Si l'on compte de façon stricte un référentiel = une source (ASVS 4 et ASVS 5 comptés séparément car versions distinctes),
  le décompte reste **16**. L'objectif de 10 sources distinctes est atteint ; l'objectif de diversité d'organismes (CIS,
  ANSSI, ISACA/IIA) **ne l'est pas** (voir § 3 et § 7).

---

## 2. Tableau des sources lues

| # | Source (URL) | Organisme | Version / date | Type | Passages réellement lus (identifiant) | Limites | Application au projet |
|---|---|---|---|---|---|---|---|
| S1 | Authorization Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html | OWASP | Version en ligne lue le 2026-12-04 (non datée) | Bonne pratique | « an application should be configured to deny access by default » ; « Permission should be validated correctly on every request » ; « just because a user has access to an object of a particular type does not mean they should have access to every object of that particular type » ; « ABAC is more effective than RBAC in addressing the principle of least privileges » | Non normatif ; pas de valeurs chiffrées | Refus par défaut, contrôle à chaque requête, contrôle objet en plus du contrôle de type |
| S2 | Session Management Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html | OWASP | En ligne, CC BY-SA 4.0 | Bonne pratique | « The session ID must be renewed or regenerated … after any privilege level change » ; « Common idle timeouts ranges are 2-5 minutes for high-value applications and 15-30 minutes for low risk applications » ; « an appropriate absolute timeout range could be between 4 and 8 hours » (exemple journée de bureau) ; invalidation côté serveur « most relevant and mandatory » | Valeurs indicatives | Délais d'inactivité / absolu, rotation de session au changement de privilège |
| S3 | Logging Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html | OWASP | En ligne | Bonne pratique | Événements : « Authorization (access control) failures », « User administration actions … changes to privileges », « Use of systems administrative privileges … including all actions by those users » ; « record "when, where, who and what" » ; à exclure : « Session identification values », « Access tokens », « Authentication passwords », « Encryption keys and other primary secrets » ; « Build in tamper detection » | Non normatif | Contenu du journal d'audit, liste d'exclusion des secrets |
| S4 | IDOR Prevention Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html | OWASP | En ligne, CC BY-SA 4.0 | Bonne pratique | « implement access control checks for each object that users try to access » ; « When looking up objects based on primary keys, use datasets that users have access to » ; « even with complex identifiers, access control checks are essential » | Exemple en Rails, transposable | Querysets restreints dans les vues WORKSHOP ; UUID ≠ contrôle d'accès |
| S5 | Multifactor Authentication Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html | OWASP | En ligne | Bonne pratique | « Require MFA for administrative or other high privileged users » ; TOTP : appareils mobiles « vulnerable to compromise » ; codes de récupération à usage unique ; « Require reauthentication with an existing enrolled factor before allowing changes » ; « Notify the user through out-of-band channels … whenever an MFA factor is changed » | Non normatif | MFA obligatoire pour tous les comptes WORKSHOP ; réinitialisation MFA encadrée |
| S6 | Authentication Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html | OWASP | En ligne | Bonne pratique | « require the current credentials for an account before updating sensitive account information » ; « The counter of failed logins should be associated with the account itself, rather than the source IP address » ; message d'erreur générique (compte verrouillé/désactivé compris) ; « Enable logging and monitoring of authentication functions » | Ne traite pas l'invalidation des sessions au changement de mot de passe (constaté) | Ré-authentification, verrouillage par compte, messages génériques |
| S7 | ASVS 5.0 — chapitres V6, V7, V8, V16 — https://github.com/OWASP/ASVS/tree/master/5.0/en (fichiers `0x15-V6-Authentication.md`, `0x16-V7-Session-Management.md`, `0x17-V8-Authorization.md`, `0x25-V16-Security-Logging-and-Error-Handling.md`) | OWASP | ASVS 5.0 (branche `master`) | **Norme de vérification** | **V8.2.1** (L1) accès fonctionnel « restricted to consumers with explicit permissions » ; **V8.2.2** (L1) accès aux données idem ; **V8.3.1** (L1) contrôle « at a trusted service layer » ; **V8.3.2** (L3) changements des attributs d'autorisation « applied immediately » ; **V8.4.2** (L3) interfaces d'administration « multiple layers of security » ; **V7.3.1/V7.3.2** (L2) délai d'inactivité et durée maximale absolue ; **V7.4.2** (L1) « terminates all active sessions when a user account is disabled or deleted » ; **V7.4.5** (L2) l'administrateur peut terminer les sessions d'un utilisateur ou de tous ; **V7.5.1** (L2) ré-authentification avant modification d'attributs sensibles ; **V6.3.2** (L1) comptes par défaut absents ou désactivés ; **V6.5.1** (L2) TOTP « only successfully usable once » ; **V6.5.5** (L2) TOTP durée max 30 s ; **V6.6.3** (L2) limitation de débit ; **V16.2.1** (L2) métadonnées when/where/who/what ; **V16.2.5** (L2) pas d'identifiants / jetons de session seulement hachés ou masqués ; **V16.3.1/16.3.2** (L2) journaliser authentifications et refus d'autorisation ; **V16.4.2** (L2) journaux non modifiables ; **V16.4.3** (L2) transmis vers un système logiquement séparé | Textes parfois tronqués à la lecture ; ASVS ne fixe pas de durées chiffrées en V7 (renvoie à la documentation) | Socle de vérification L2 recommandé pour WORKSHOP |
| S8 | ASVS 4.0.3 — V3 et V4 — https://github.com/OWASP/ASVS/blob/v4.0.3/4.0/en/0x12-V4-Access-Control.md et `…/0x12-V3-Session-management.md` | OWASP | 4.0.3 (étiquette `v4.0.3`) | Norme de vérification (version précédente) | **4.1.3** moindre privilège ; **4.1.5** « access controls fail securely including when an exception occurs » ; **4.2.1** protection IDOR en CRUD ; **4.3.1** « administrative interfaces use appropriate multi-factor authentication » ; **4.3.3** autorisation supplémentaire ; pour applications à forte valeur, **séparation des tâches** contre la fraude ; **3.3.1** déconnexion/expiration invalident le jeton ; **3.3.2** tableau : L2 « 12 hours or 30 minutes of inactivity », L3 « 12 hours or 15 minutes of inactivity, with 2FA » ; **3.3.4** voir et fermer ses sessions actives ; **3.7.1** session complète ou ré-authentification avant transaction sensible | Version remplacée par la 5.0, mais seule à chiffrer les délais | Valeurs de délai de référence ; ancrage normatif de la séparation des tâches |
| S9 | OWASP Top 10 2021 — A01 Broken Access Control — https://github.com/OWASP/Top10/blob/master/2021/docs/en/A01_2021-Broken_Access_Control.md | OWASP | 2021 | Référentiel de risques | « Violation of the principle of least privilege or deny by default » ; IDOR via « unique identifier » ; prévention : refus par défaut sauf ressources publiques, modèles qui « enforce record ownership », journaliser les échecs avec alerte sur « repeated failures », invalider les sessions serveur à la déconnexion | Passages partiellement reformulés par l'outil ; édition 2021 (une édition plus récente peut exister, non lue) | Justification « risque n° 1 » du contrôle d'accès |
| S10 | NIST SP 800-53 Rev. 5 — catalogue OSCAL JSON officiel — https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json | NIST | Métadonnées du fichier : « SP 800-53 Rev 5.2.0 », version 5.2.0, last-modified 2026-10-22 | **Norme (catalogue de contrôles)** | **AC-5** : « Identify and document [duties of individuals requiring separation] ; Define system access authorizations to support separation of duties » ; guidance : « ensuring that security personnel who administer access control functions do not also administer audit functions » ; **AC-6** : « allowing only authorized accesses … necessary to accomplish assigned organizational tasks » ; **AC-6(5)** restreindre les comptes privilégiés ; **AC-6(7)** revue périodique des privilèges ; **AC-6(9)** « Log the execution of privileged functions » ; **AC-6(10)** interdire aux non-privilégiés les fonctions privilégiées ; **AC-2** (types de comptes, approbations, création/désactivation, notification départ/mutation, changement d'authentifiant des comptes partagés au départ d'un membre) ; **AC-2(3)** désactiver comptes expirés/inactifs ; **AC-2(7)** surveiller et révoquer les rôles privilégiés ; **AC-2(9)** comptes partagés : « consider the increased risk due to the lack of accountability » ; **AC-2(13)** désactivation rapide des personnes à risque ; **AC-12** fin automatique de session ; **AU-3** contenu (quoi, quand, où, source, résultat, identité) ; **AU-9(4)** gestion du journal limitée à un sous-ensemble ; **IA-2(1)** MFA des comptes privilégiés | Paramètres « organization-defined » : NIST ne fixe pas les valeurs ; conçu pour systèmes fédéraux US | Cadre normatif de la séparation des tâches, de la revue d'accès, des comptes partagés |
| S11 | NIST SP 800-63B-4 (Digital Identity Guidelines, Authentication) — https://github.com/usnistgov/800-63-4/blob/nist-pages/sp800-63b.html et `…/sp800-63b/session/index.html` | NIST | Révision 4 (HTML, horodatage de page 26 août 2025 ; « supersedes SP 800-63B ») | **Norme (lignes directrices)** | § 2 AAL2 : « A definite reauthentication overall timeout SHALL be established, which SHOULD be no more than 24 hours at AAL2 » ; « The inactivity timeout SHOULD be no more than 1 hour » ; AAL3 : « SHALL be no more than 12 hours », inactivité « SHOULD be no more than 15 minutes » ; « Verifiers SHALL offer at least one phishing-resistant authentication option at AAL2 » ; § 5.2 « When either timeout expires, the session SHALL be terminated » ; « Session activity SHALL reset the inactivity timeout » ; § 5.1.1 cookies « SHALL be tagged to be accessible only on secure (i.e., HTTPS) sessions » et « SHALL NOT be relied upon to enforce session timeouts » | Version HTML (le PDF fait foi) ; lu via le dépôt officiel NIST car pages.nist.gov non résolu ; aucune exigence lue sur la fin de session lors d'une révocation | Plafonds de délai ; TOTP n'est pas résistant à l'hameçonnage |
| S12 | Django 5.2 — Using the authentication system — https://docs.djangoproject.com/en/5.2/topics/auth/default/ | Django Software Foundation | 5.2 | Documentation éditeur | Groupes : « A user in a group automatically has the permissions granted to that group » ; `permission_required` / `PermissionRequiredMixin` (« raise_exception » → 403) ; « The login_required decorator does NOT check the is_active flag … but the default AUTHENTICATION_BACKENDS reject inactive users » ; `get_session_auth_hash()` : « Django verifies that the hash in the session for each request matches … This allows a user to log out all of their sessions by changing their password » ; `update_session_auth_hash()` « rotates the session key » | Permissions natives au niveau du modèle uniquement | Groupes = rôles ; mécanisme d'invalidation de toutes les sessions |
| S13 | Django 5.2 — How to use sessions — https://docs.djangoproject.com/en/5.2/topics/http/sessions/ | Django Software Foundation | 5.2 | Documentation éditeur | `set_expiry(int)` = inactivité ; « Reading a session is not considered activity … computed from the last time the session was modified » ; `cycle_key()` appelé par `login()` contre la fixation ; `flush()` appelé par `logout()` ; « Django does not provide automatic purging of expired sessions » → `clearsessions` ; `SESSION_SAVE_EVERY_REQUEST` ; sessions cookie « not invalidated when a user logs out » | — | Délai d'inactivité glissant, purge, choix du stockage serveur |
| S14 | Django 5.2 — The Django admin site — https://docs.djangoproject.com/en/5.2/ref/contrib/admin/ | Django Software Foundation | 5.2 | Documentation éditeur | `has_view_permission(request, obj=None)` / `has_change_permission(obj)` ; `get_queryset` pour « show objects owned by the logged-in user » ; « logging in to the admin requires that the user has the is_staff attribute set to True » ; admin réservé à un « internal management tool » pour « trusted users » ; lookups de query string à assainir | Partie LogEntry non lue (page tronquée) | Si l'admin Django reste exposé : réservé aux administrateurs, contrôles objet |
| S15 | Django 5.2 — Middleware — https://docs.djangoproject.com/en/5.2/ref/middleware/ | Django Software Foundation | 5.2 (LoginRequiredMiddleware « New in Django 5.1 ») | Documentation éditeur | « Redirects all unauthenticated requests to a login page, except for views excluded with login_not_required() » | Ne couvre que l'authentification, pas l'autorisation | Refus par défaut au niveau authentification |
| S16 | Django 5.2 — Security in Django — https://docs.djangoproject.com/en/5.2/topics/security/ | Django Software Foundation | 5.2 | Documentation éditeur | `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` = True ; `SECURE_SSL_REDIRECT` ; HSTS ; « Django does not throttle requests to authenticate users » | — | Durcissement des cookies, limitation de débit à ajouter |

---

## 3. Sources non lues

| Source visée | Raison | Conséquence |
|---|---|---|
| NIST CSRC (csrc.nist.gov) — pages SP 800-53 AC-5/AC-6 | **Non lu** : domaine non résolu (restriction réseau de la session) | Compensé par le catalogue OSCAL officiel NIST (S10) |
| pages.nist.gov/800-63-4 | **Non lu** : domaine non résolu | Compensé par le dépôt GitHub officiel NIST (S11) |
| CIS Controls v8 / v8.1 — Control 5 (Account Management), Control 6 (Access Control Management) — cisecurity.org | **Non lu** : domaine non résolu | Aucune exigence CIS citée dans ce document |
| ANSSI — Recommandations relatives à l'administration sécurisée des SI (cyber.gouv.fr) | **Non lu** : domaine non résolu | Aucune exigence ANSSI citée |
| ISACA (séparation des tâches, COBIT) ; IIA (Three Lines Model, normes d'audit interne) | **Non tenté** : la consigne réseau de la session demande d'arrêter d'essayer de nouveaux domaines après plusieurs échecs ; aucun contournement | La séparation des tâches s'appuie uniquement sur NIST AC-5 et ASVS 4.0.3 §4.3.3 ; les contrôles compensatoires « petite équipe » sont des **HYPOTHÈSES** |
| CNIL (journalisation, durée de conservation) ; loi camerounaise n° 2024/017 sur la protection des données personnelles | Non tenté (même raison) | La durée de conservation des journaux reste à valider juridiquement |
| Django — référence des réglages (`SESSION_COOKIE_AGE` défaut) ; suite de la page admin (LogEntry) | Non lu (pages non ouvertes / tronquées) | Les valeurs par défaut de Django ne sont pas citées |

Pour élargir : autoriser dans les réglages réseau de l'environnement `csrc.nist.gov`, `pages.nist.gov`, `www.cisecurity.org`,
`cyber.gouv.fr`, `www.isaca.org`, `www.theiia.org`, puis relancer une passe ciblée.

---

## 4. Exigences retenues (triangulées)

Légende de triangulation : ✅ ≥ 3 sources et ≥ 2 organismes ; ◐ 2 sources ou un seul organisme ; ✱ adaptation.

**IAM-1 — Moindre privilège par rôle (RBAC).** [NORME] Chaque compte ne reçoit que les permissions nécessaires à sa fonction ;
les rôles sont définis et documentés. — NIST AC-6, AC-2 (« Group and role membership ») (S10) ; ASVS 4.0.3 §4.1.3 (S8) ;
ASVS 5.0 V8.1.1 (documentation des règles) (S7) ; OWASP Authorization CS (S1) ; Django Groupes (S12). ✅

**IAM-2 — Refus par défaut et contrôle côté serveur à chaque requête.** [NORME] Toute fonction et toute donnée exigent une
permission explicite ; le contrôle est fait côté serveur ; une erreur fait échouer en refus. — ASVS 5.0 V8.2.1, V8.2.2, V8.3.1
(S7) ; ASVS 4.0.3 §4.1.1, §4.1.5 (S8) ; OWASP Top 10 A01 (S9) ; OWASP Authorization CS (S1) ; NIST AC-3, AC-6(10) (S10) ;
Django `LoginRequiredMiddleware` (authentification uniquement) (S15). ✅

**IAM-3 — Contrôle d'accès au niveau objet (anti-IDOR).** [NORME] Vérifier pour chaque objet (lecture, création, modification,
suppression) que l'acteur y a droit ; un identifiant non devinable n'est pas un contrôle. — ASVS 4.0.3 §4.2.1 (S8) ; ASVS 5.0
V8.2.2 (S7) ; OWASP IDOR CS (S4) ; OWASP Authorization CS (S1) ; Top 10 A01 « enforce record ownership » (S9) ; Django
`get_queryset` / `has_change_permission(obj)` (S14). ✅

**IAM-4 — Séparation des tâches documentée et appliquée par le système.** [NORME] Identifier les tâches à séparer
(demandeur ≠ approbateur ; exécution ≠ rapprochement ; administrateur des accès ≠ administrateur du journal) et définir des
autorisations qui la supportent. — NIST AC-5 et sa guidance (S10) ; NIST AU-9(4) (S10) ; ASVS 4.0.3 §4.3.3 (« segregation of
duties » contre la fraude) (S8). ◐ (2 organismes, ISACA/IIA non lus)

**IAM-5 — Comptes nominatifs ; pas de compte partagé ni de compte par défaut.** [NORME] Les comptes partagés font perdre
l'imputabilité ; s'ils existent exceptionnellement, leur authentifiant est changé au départ d'un membre. — NIST AC-2(9), AC-2 (k)
(S10) ; ASVS 5.0 V6.3.2 (S7) ; OWASP Logging CS (« User identity ») (S3). ✅

**IAM-6 — Cycle de vie : invitation approuvée, suspension, révocation, revue.** [NORME] Création sur approbation, désactivation
des comptes expirés / inactifs / sans titulaire, notification lors de départ ou mutation, revue périodique des privilèges,
révocation des rôles privilégiés devenus inappropriés. — NIST AC-2, AC-2(3), AC-2(7), AC-2(13), AC-6(7) (S10) ; ASVS 5.0 V7.4.2
(S7) ; Django `is_active` rejeté par les backends par défaut (S12). ✅ (mais 2 organismes seulement)

**IAM-7 — Invalidation des sessions selon le risque.** [NORME] Toutes les sessions sont terminées à la désactivation / suppression
du compte ; les changements d'attributs d'autorisation s'appliquent immédiatement ; la session est renouvelée après tout
changement de niveau de privilège ; l'administrateur peut fermer les sessions d'un utilisateur. — ASVS 5.0 V7.4.2 (L1),
V7.4.5 (L2), V8.3.2 (L3) (S7) ; OWASP Session CS (renouvellement après changement de privilège ; invalidation serveur) (S2) ;
ASVS 4.0.3 §3.3.1, §3.3.4 (S8) ; Django `get_session_auth_hash` (S12), `cycle_key`/`flush` (S13). ✅
NB : NIST 800-63B-4 lu ne contient pas d'exigence explicite sur ce point (constaté § 5).

**IAM-8 — Délais de session : inactivité + durée absolue, imposés côté serveur.** [NORME] Les deux délais existent, sont
documentés et imposent une ré-authentification ; le cookie ne sert pas à imposer le délai. Plafonds lus :
ASVS 4.0.3 L2 = 30 min d'inactivité / 12 h ; L3 = 15 min / 12 h (S8) ; NIST 800-63B-4 AAL2 ≤ 1 h / ≤ 24 h, AAL3 ≤ 15 min / ≤ 12 h
(S11) ; OWASP Session CS 15–30 min (faible risque), 2–5 min (forte valeur), absolu 4–8 h pour une journée de bureau (S2) ;
ASVS 5.0 V7.1.1, V7.3.1, V7.3.2 (S7) ; NIST AC-12 (S10). ✅

**IAM-9 — MFA obligatoire pour les comptes internes / interfaces d'administration.** [NORME] — NIST IA-2(1) (S10) ; ASVS 4.0.3
§4.3.1 (S8) ; ASVS 5.0 V6.3.3, V8.4.2 (S7) ; OWASP MFA CS (S5). ✅
Sous-exigences TOTP [NORME] : code à usage unique, fenêtre ≤ 30 s (ASVS 5.0 V6.5.1, V6.5.5) ; limitation de débit (V6.6.3 ;
Django ne limite pas, S16) ; codes de récupération à usage unique et notification hors bande des changements de facteur (S5).
[NORME, à anticiper] NIST 800-63B-4 : à AAL2, le vérificateur « SHALL offer » une option résistante à l'hameçonnage — le TOTP
ne l'est pas (S11, S5 sur la vulnérabilité des mobiles).

**IAM-10 — Ré-authentification avant action sensible.** [NORME] Changement de mot de passe, d'e-mail, de facteur MFA, de rôle,
ou transaction sensible → ré-authentification complète. — ASVS 5.0 V7.5.1 (S7) ; ASVS 4.0.3 §3.7.1 (S8) ; OWASP MFA CS et
Authentication CS (S5, S6). ✅ (2 organismes)

**IAM-11 — Journal d'audit complet, sans secrets.** [NORME] Chaque entrée : quand, où, qui, quoi, résultat, objet ; journaliser
authentifications (succès/échecs), refus d'autorisation, administration des comptes et changements de privilèges, toutes les
actions privilégiées ; ne jamais journaliser mots de passe, jetons, secrets ; identifiants de session seulement hachés.
— NIST AU-3, AC-6(9) (S10) ; ASVS 5.0 V16.2.1, V16.2.5, V16.3.1, V16.3.2 (S7) ; OWASP Logging CS (S3) ; Top 10 A01 (S9). ✅
[BP] « Avant/après » : non exigé mot pour mot par les sources lues ; AU-3 parle de « Outcome … such as the system security and
privacy posture after the event » — l'état avant/après est une **interprétation** cohérente, à masquer pour les champs secrets.

**IAM-12 — Intégrité et séparation du journal.** [NORME] Journaux non modifiables, détection d'altération, transmission vers
un système logiquement séparé, accès en lecture restreint ; la gestion du journal est confiée à un sous-ensemble distinct des
administrateurs d'accès. — ASVS 5.0 V16.4.2, V16.4.3 (S7) ; OWASP Logging CS (S3) ; NIST AU-9(4), AC-5 guidance (S10). ✅

**IAM-13 — Durcissement des cookies et protection contre le bourrage d'identifiants.** [NORME/BP] Cookies Secure (HTTPS),
sessions stockées côté serveur, verrouillage / limitation par compte, messages d'erreur génériques. — NIST 800-63B-4 §5.1.1
(S11) ; Django Security (S16) et Sessions (S13) ; OWASP Authentication CS (S6) ; ASVS 5.0 V6.3.1, V6.6.3 (S7). ✅

---

## 5. Adaptations pour petite équipe et contrôles compensatoires

> Les sources lues **imposent** la séparation des tâches (AC-5, ASVS 4.3.3) mais laissent les tâches à séparer
> « organization-defined ». Aucune source lue ne décrit de contrôle compensatoire pour petite équipe : tout ce paragraphe est
> **[HYPOTHÈSE]**, à valider (idéalement contre ISACA/IIA, non lus).

1. **Séparation « par transaction » plutôt que « par personne ».** Avec 3 à 6 personnes, une même personne peut cumuler des
   rôles, mais le système interdit qu'**un même compte** soit demandeur et approbateur **de la même opération**
   (ex. avoir remboursé un client et approuver ce remboursement). Règle codée dans le service métier, pas seulement dans l'UI.
2. **Seuils.** Double validation obligatoire seulement au-delà d'un montant (remboursement, avoir, ajustement de stock, carte
   cadeau manuelle, annulation de commande payée) ; en dessous, contrôle a posteriori.
3. **Revue a posteriori obligatoire** quand l'approbation à deux est impossible (absence, urgence) : action autorisée avec motif
   saisi (« bris de glace »), marquée dans le journal, et revue sous 48 h par l'administrateur général ou un associé non impliqué.
4. **Exécution ≠ rapprochement (paiement à la livraison / cash).** L'agent logistique ou le livreur enregistre l'encaissement ;
   le rôle finance rapproche les montants remis ; le rôle logistique ne peut pas modifier un rapprochement validé. Si une seule
   personne fait les deux, revue hebdomadaire par le dirigeant des écarts (cf. R1_COD_RAPPROCHEMENT).
5. **Journal hors de portée des administrateurs.** Personne (y compris l'administrateur général) ne peut modifier ou supprimer
   une entrée depuis l'application ; copie quotidienne vers un stockage séparé (autre compte / autre fournisseur) dont l'accès
   est détenu par le dirigeant — transposition minimale de AU-9(4) et V16.4.3.
6. **Revue d'accès trimestrielle** (AC-6(7) en fixe la nécessité, la fréquence est une hypothèse) : export des comptes, rôles,
   dernière connexion ; signature par le dirigeant ; suspension des comptes inactifs depuis 60 jours (AC-2(3), valeur
   hypothétique).
7. **Deux administrateurs généraux au minimum, jamais un seul** (risque de blocage), mais pas plus de deux (AC-6(5)) ; compte
   d'administration distinct du compte de travail quotidien si la personne fait aussi du commercial (AC-6(2)).
8. **Postes partagés du centre d'appels** : comptes nominatifs malgré le poste partagé, délai d'inactivité court, déconnexion
   au changement d'agent ; pas de compte « standard » commun (AC-2(9)).
9. **Contexte Cameroun** : connectivité intermittente et appareils mobiles partagés → préférer une inactivité de 30 min à
   15 min pour les rôles opérationnels afin d'éviter les contournements (mot de passe noté, session laissée ouverte) ;
   compenser par durée absolue limitée et MFA. Codes de récupération imprimés et conservés sous clé par le dirigeant.

---

## 6. Recommandations concrètes pour Django (WORKSHOP)

### 6.1 Matrice des rôles (Groupes Django + permissions personnalisées)

| Rôle | Groupe Django | `is_staff` | `is_superuser` | Périmètre principal | Interdits explicites |
|---|---|---|---|---|---|
| Administrateur général | `admin_general` | oui | **non** en usage courant (superuser réservé à un compte d'urgence scellé) | Gestion des comptes et rôles, paramètres sécurité, lecture du journal, revue d'accès | Modifier/supprimer le journal ; approuver ses propres demandes |
| Administrateur | `administrateur` | oui | non | Paramétrage métier (catalogue, promotions, contenus), lecture des commandes | Attribuer des rôles, toucher aux paramètres de sécurité, à la finance |
| Agent commercial / centre d'appels | `agent_commercial` | oui (WORKSHOP) | non | Clients (CRM), création/modification de commandes, prise d'appels, demande de remboursement / geste commercial | Approuver remboursements, modifier prix catalogue, exporter en masse les clients |
| Catalogue-stock | `catalogue_stock` | oui | non | Produits, variantes, médias, mouvements de stock, demande d'ajustement | Approuver ses propres ajustements au-delà du seuil ; commandes, finance |
| Logistique | `logistique` | oui | non | Préparation, expédition, suivi de livraison, saisie d'encaissement à la livraison | Rapprochement financier, remboursement, modification de prix |
| Finance | `finance` | oui | non | Paiements, rapprochements, approbation des remboursements / avoirs, exports comptables | Créer la demande qu'elle approuve ; saisir l'encaissement qu'elle rapproche ; gestion des comptes |
| Consultation seule | `consultation` | oui | non | Permissions `view_*` uniquement, données personnelles masquées par défaut | Toute écriture, tout export |
| Affilié (futur) | aucun groupe WORKSHOP | **non** | non | Portail affilié séparé (hors back-office) | **Tout accès WORKSHOP / admin** : refus systématique |

Permissions métier à créer (exemples, `Meta.permissions`) : `orders.request_refund`, `orders.approve_refund`,
`payments.reconcile_cod`, `inventory.request_adjustment`, `inventory.approve_adjustment`, `accounts.manage_roles`,
`accounts.suspend_user`, `audit.view_auditevent`, `customers.export_customers`. Les permissions `add/change/delete/view`
natives ne suffisent pas à exprimer approuver ≠ demander (S12 : permissions au niveau du modèle uniquement).

### 6.2 Refus par défaut (IAM-2)

- Activer `django.contrib.auth.middleware.LoginRequiredMiddleware` (Django ≥ 5.1, S15) ; seules la page de connexion, la
  vérification TOTP et la réinitialisation sont `@login_not_required`.
- Ajouter un **middleware/mixin WORKSHOP** : toute vue sous `/workshop/` doit déclarer `permission_required` (ou une règle
  explicite) ; une vue sans déclaration renvoie **403** (`raise_exception=True`). Un **test automatisé** parcourt
  `urlpatterns` et échoue si une vue WORKSHOP ne déclare pas de permission.
- Exiger `is_staff=True` **et** l'appartenance à un groupe WORKSHOP ; le compte affilié ou client ne passe jamais.
- En cas d'exception dans la vérification → refus (ASVS 4.1.5).

### 6.3 Contrôle au niveau objet (IAM-3)

- Jamais `Model.objects.get(pk=…)` dans une vue WORKSHOP : passer par un queryset restreint au périmètre du rôle
  (ex. `Commande.objects.visibles_par(user)`), puis `get_object_or_404(qs, pk=…)` → 404 hors périmètre.
- Champs sensibles (téléphone complet, adresse) masqués pour `consultation` ; contrôle au niveau champ (ASVS 5.0 V8.2.3).
- Si l'admin Django reste actif : réservé à `admin_general`, `get_queryset` et `has_*_permission(obj)` surchargés (S14) ;
  préférer WORKSHOP pour le quotidien.
- Tests : pour chaque rôle, un test qui tente d'accéder à un objet hors périmètre et attend 403/404.

### 6.4 Séparation des tâches dans le code (IAM-4)

- Modèle générique `DemandeApprobation` (type, objet, montant, demandeur, approbateur, statut, motif, horodatages).
- Règle dans le service (pas seulement le template) : `if demande.demandeur_id == user.id: raise PermissionDenied` ;
  idem `encaissement.saisi_par_id != rapprochement.valide_par_id`.
- Contrainte de base : `CheckConstraint(~Q(demandeur=F("approbateur")))`.
- Le changement de rôle d'un utilisateur ne peut pas être fait par lui-même ; l'octroi du rôle `admin_general` requiert
  l'approbation du second administrateur général.
- Exception « bris de glace » journalisée avec motif obligatoire et revue (§ 5.3).

### 6.5 Cycle de vie des comptes (IAM-5, IAM-6)

- **Invitation** : création par `admin_general` avec rôle choisi ; lien à usage unique et expirant (ex. 48 h,
  hypothèse) ; enrôlement TOTP obligatoire avant tout accès ; pas de mot de passe transmis par messagerie.
- **Suspension** : `is_active=False` + fermeture immédiate de toutes les sessions (6.6) + motif ; réversible.
- **Révocation** (départ) : suspension, retrait des groupes, suppression du secret TOTP et des codes de récupération,
  conservation du compte (imputabilité du journal) — pas de suppression physique.
- Désactivation automatique après 60 jours sans connexion (tâche planifiée) ; revue trimestrielle exportable.
- Aucun compte générique (« admin », « callcenter », « stock ») ; détection en test/CI de noms génériques.

### 6.6 Invalidation des sessions selon le risque (IAM-7)

Mécanisme recommandé, fondé sur le comportement documenté de Django (S12 : le hachage de session est vérifié à chaque requête) :

- Ajouter à l'utilisateur un champ `version_securite` (entier) et surcharger `get_session_auth_hash()` pour y inclure ce
  compteur (HMAC du mot de passe + version). Incrémenter le compteur **invalide toutes les sessions** de l'utilisateur à la
  requête suivante, sans parcourir la table des sessions.
- Incrémenter lors de : suspension, révocation, **changement de rôle / groupe** (en particulier une baisse de privilège),
  réinitialisation MFA, réinitialisation de mot de passe par un administrateur, action « fermer toutes les sessions »
  (ASVS V7.4.5). Pour l'utilisateur qui change lui-même son mot de passe : `update_session_auth_hash()` puis option de fermer
  les autres sessions (ASVS 4.0.3 §3.3.3).
- Hausse de privilège ou passage par la ré-authentification → `request.session.cycle_key()` (OWASP S2).
- Utiliser un stockage de session **serveur** (base ou cache), jamais `signed_cookies` (S13 : non invalidées à la déconnexion).
- Optionnel : table `SessionActive` (user, clé hachée, IP, agent, début, dernière activité) pour afficher / fermer les sessions
  (ASVS 4.0.3 §3.3.4) — ne stocker que le **hachage** de la clé (V16.2.5).
- Planifier `clearsessions` quotidiennement (S13).

### 6.7 Délais de session (IAM-8)

| Profil | Inactivité | Durée absolue | Justification |
|---|---|---|---|
| Rôles opérationnels (commercial, logistique, catalogue-stock, consultation) | **30 min** | **10 h** (une journée de travail) | ASVS 4.0.3 L2 (30 min / 12 h) ; 800-63B-4 AAL2 (≤ 1 h / ≤ 24 h) ; OWASP 15–30 min |
| Rôles à fort impact (admin général, administrateur, finance) | **15 min** | **8 h** | ASVS 4.0.3 L3 (15 min / 12 h) ; 800-63B-4 AAL3 (≤ 15 min / ≤ 12 h) ; OWASP 4–8 h |

Mise en œuvre : `SESSION_COOKIE_AGE = 1800` + `SESSION_SAVE_EVERY_REQUEST = True` (sinon la lecture n'est pas une activité, S13),
`request.session.set_expiry(900)` pour les rôles à fort impact ; horodatage d'authentification stocké en session et contrôlé par
un middleware pour la durée absolue (le cookie ne fait pas foi, 800-63B-4 §5.1.1) ; `SESSION_COOKIE_SECURE`,
`CSRF_COOKIE_SECURE`, `SESSION_COOKIE_HTTPONLY`, `SECURE_SSL_REDIRECT`, HSTS (S16). Bouton de déconnexion visible (S2).
Les valeurs exactes sont des **choix [HYPOTHÈSE]** dans les plafonds normatifs ; les documenter (ASVS V7.1.1).

### 6.8 MFA (IAM-9, IAM-10)

- TOTP obligatoire pour **tous** les comptes WORKSHOP, sans exemption de rôle.
- Refuser la réutilisation d'un code : mémoriser le dernier pas de temps accepté par utilisateur (ASVS V6.5.1) ; tolérance
  d'horloge de ±1 pas maximum ; secret TOTP chiffré au repos.
- Limitation de débit sur la saisie du mot de passe **et** du code TOTP, compteur par compte (S6, V6.6.3) — Django ne le fait
  pas nativement (S16).
- 10 codes de récupération à usage unique, stockés hachés ; réinitialisation MFA d'un tiers uniquement par `admin_general`,
  après vérification d'identité hors bande, journalisée, avec notification e-mail à l'intéressé (S5).
- Ré-authentification (mot de passe + TOTP) avant : changement de rôle, suspension, approbation financière au-delà du seuil,
  export de clients, changement de facteur (V7.5.1).
- Feuille de route : clé de sécurité / passkey (WebAuthn, résistante à l'hameçonnage) au moins pour `admin_general` et
  `finance` (800-63B-4 « SHALL offer » à AAL2).

### 6.9 Journal d'audit (IAM-11, IAM-12)

Modèle `EvenementAudit` en ajout seul :

- `horodatage` (UTC), `acteur` (FK, protégé contre la suppression) + `role_au_moment` (copie), `action` (code normalisé :
  `auth.login.succes`, `auth.login.echec`, `auth.mfa.echec`, `authz.refus`, `compte.role.modifie`, `compte.suspendu`,
  `remboursement.approuve`, `stock.ajustement`…), `objet_type`, `objet_id`, `resultat` (succès/échec),
  `avant` / `apres` (JSON des seuls champs modifiés), `motif`, `ip`, `user_agent` tronqué, `id_requete`, `cle_session_hachee`.
- **Liste de masquage** appliquée avant écriture : `password`, secret TOTP, codes de récupération, jetons, clés API,
  `session_key`, données de carte → remplacés par `«masqué»` (S3, V16.2.5).
- Aucune permission `change`/`delete` sur ce modèle pour aucun groupe ; `ModelAdmin` en lecture seule ; trigger ou droits SQL
  empêchant `UPDATE/DELETE` pour l'utilisateur applicatif si possible ; chaînage par hachage (hash de l'entrée précédente) pour
  détecter l'altération (S3 « tamper detection »).
- Export quotidien vers un stockage séparé (V16.4.3) ; lecture réservée à `admin_general` (et `finance` pour ses événements).
- Journaliser aussi les refus 403 de WORKSHOP (V16.3.2 ; alerte sur répétitions, Top 10 A01).
- Durée de conservation : **à fixer avec un juriste** (données personnelles, droit camerounais non lu).

---

## 7. Limites

1. **Diversité des organismes insuffisante** : seuls OWASP, NIST et Django ont pu être lus. CIS Controls, ANSSI, ISACA, IIA, CNIL
   et le droit camerounais n'ont pas été consultés (restriction réseau). La séparation des tâches et les contrôles compensatoires
   reposent donc sur NIST AC-5 / ASVS 4.0.3 §4.3.3 et sur des **hypothèses**.
2. **Indépendance** : 9 des 16 documents sont d'OWASP ; la triangulation « 3 sources » est parfois intra-OWASP. Les exigences
   marquées ✅ s'appuient néanmoins toujours sur au moins deux organismes.
3. **Qualité des citations** : les pages web ont été lues via un outil d'extraction ; quelques passages sont tronqués ou
   reformulés (signalé dans le tableau). Le texte NIST SP 800-53 provient du fichier OSCAL officiel (fidèle). NIST 800-63B-4 a été
   lu en HTML (le PDF fait foi).
4. **Versions** : ASVS 5.0 lu sur la branche `master` (peut évoluer) ; OWASP Top 10 lu dans son édition 2021 ; les cheat sheets
   ne sont pas datées.
5. **Valeurs chiffrées** (délais, seuils, 60 jours, 48 h, fréquence de revue) : choisies dans les plafonds des sources mais
   relevant de la décision de l'équipe.
6. **Pas d'audit du code existant** : les recommandations Django n'ont pas été confrontées à l'implémentation actuelle de
   WORKSHOP (modèle utilisateur, TOTP, journal) ; une revue d'écart est le prochain pas logique.
7. Les principes sont génériques ; NIST vise des systèmes fédéraux américains — leur transposition à une PME camerounaise est une
   adaptation de proportionnalité, pas une obligation légale.
