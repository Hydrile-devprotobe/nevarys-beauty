# Audit des cookies et traceurs (B117) — 27 novembre 2026

Statut de B117 : **exclusion non validée** (votre décision). L'audit ci-dessous fournit les faits ; il ne constitue pas un avis juridique.

## Méthode

1. Parcours réels dans Chromium sur la base locale jetable (`node scripts/interface-audit/cookies.js`) : BEAUTY en visiteur (accueil, boutique, fiche, aide, ajout au panier, commande, suivi par lien privé) et WORKSHOP (connexion). Relevé des cookies après chaque étape (nom, HttpOnly, SameSite, durée), du stockage navigateur (`localStorage`, `sessionStorage`, `document.cookie`) et de toute requête vers un hôte autre que BEAUTY/WORKSHOP.
2. Lecture du code : réglages de session et CSRF, scripts `static/js`, gabarits web et e-mails, dépendances de l'application mobile, en-têtes de sécurité.
3. Garde-fou permanent : `storefront/tests/test_cookies_traceurs.py` (10 tests) échoue si un cookie, un stockage navigateur, une ressource tierce ou une dépendance de mesure d'audience apparaît.

## Résultats

### Cookies émis par NÉVARYS (web)

| Cookie (nom local → nom en production) | Surface | Quand | Durée | Finalité | Drapeaux |
|---|---|---|---|---|---|
| `csrftoken` → `__Host-nevarys-csrf` | BEAUTY et WORKSHOP | dès la première page contenant un formulaire POST (accueil comprise : formulaire d'ajout au panier) | **1 an** (valeur par défaut de Django) | protection CSRF des formulaires | HttpOnly, SameSite Lax, Secure et préfixe `__Host-` en production |
| `sessionid` → `__Host-nevarys-session` | BEAUTY | au premier ajout au panier (jamais pour une simple consultation) | 10 h | panier invité, reprise de commande | HttpOnly, SameSite Lax, Secure en production |
| `sessionid` → `__Host-nevarys-session` | WORKSHOP | à la connexion de l'équipe | 10 h | session authentifiée (MFA) | idem |
| `messages` | BEAUTY et WORKSHOP | uniquement sur une redirection, pour afficher un message (ex. « ajouté au panier ») | supprimé dès l'affichage de la page suivante | message flash Django | — |

Cookies de suivi publicitaire, de mesure d'audience, de personnalisation ou de réseaux sociaux : **aucun**.

### Stockage navigateur et ressources tierces

- `localStorage`, `sessionStorage`, `document.cookie`, `indexedDB`, `sendBeacon` : **aucun usage** dans `static/js`.
- Requêtes vers un hôte tiers pendant les parcours : **aucune**. Polices, icônes, styles et scripts sont hébergés par NÉVARYS ; la politique de sécurité du contenu (`default-src 'self'`, sans origine externe) l'empêche d'ailleurs.
- Gabarits web : aucune ressource `http(s)://` externe. E-mails transactionnels : texte seul, aucun pixel ni lien de suivi.
- `Referrer-Policy: same-origin` : l'adresse des pages n'est pas transmise aux autres sites.
- Paramètres UTM des campagnes : générés dans WORKSHOP pour des liens sortants (Instagram, etc.) ; **aucune mesure n'est collectée** à l'arrivée, rien n'est stocké.

### Application mobile

- Stockage sur l'appareil : `AsyncStorage` (panier, tentative de paiement à vérifier) et `SecureStore` (jeton de suivi de la commande). Effacé à la désinstallation. Aucun partage avec d'autres applications.
- Dépendances : aucun SDK d'analyse, de plantage, de publicité ou d'attribution (vérifié dans `mobile/package.json`).

### Hors de notre contrôle

- **Page de paiement hébergée Notch Pay** : l'acheteur y est redirigé (navigation complète, pas d'intégration dans la page). Notch Pay peut déposer ses propres cookies sur son domaine ; ils relèvent de sa politique. À mentionner dans la politique de confidentialité.
- **Journaux d'exploitation** (Caddy, Gunicorn) et table de verrouillage des connexions WORKSHOP (`django-axes`) : conservent adresse IP et agent utilisateur pour la sécurité. Ce sont des données personnelles, pas des cookies ; leur durée de conservation n'est pas documentée à ce jour.

## Lecture

Le site n'utilise que des cookies techniques indispensables au fonctionnement demandé (panier, sécurité des formulaires, connexion de l'équipe) et ne dépose aucun traceur. Dans le cadre usuel de la directive européenne ePrivacy (dont s'inspirent de nombreuses législations), ces cookies sont dispensés de consentement ; **un bandeau de consentement ne se justifie donc pas à ce stade**. La loi camerounaise applicable à la protection des données personnelles et sa position sur les cookies doivent être confirmées par un juriste avant de conclure.

## Recommandations (aucune appliquée : elles touchent la configuration de production)

| # | Recommandation | Effet | Risque |
|---|---|---|---|
| R1 | Remplacer l'exclusion de B117 par une **page d'information « Cookies et données »** (liste ci-dessus, durée, finalité, aucun traceur, mention de Notch Pay), liée au pied de page et à la politique de confidentialité | B117 passe de « non applicable proposé » à livré, sans bandeau | nul ; texte à faire valider (D19) |
| R2 | Réduire la durée du cookie CSRF : `CSRF_COOKIE_AGE = None` (cookie de session) | de 1 an à la durée du navigateur ouvert ; moins de données conservées chez le visiteur | un visiteur qui garde un formulaire ouvert très longtemps devra recharger la page ; tester |
| R3 | Documenter la durée de conservation des journaux (IP, agent) et des tentatives de connexion | transparence, conformité | à décider avec D13/D14 |
| R4 | Si une mesure d'audience est un jour décidée (D12) : mesure **côté serveur**, agrégée et sans cookie, ou consentement explicite avant tout traceur ; jamais de script tiers (la politique de sécurité l'interdit) | évite le bandeau et les transferts de données | — |
| R5 | Si les comptes clients (D01) arrivent : un cookie de session supplémentaire pour les connectés (déjà couvert par la même catégorie) ; « se souvenir de moi » = consentement spécifique | — | — |

## Conséquence sur le registre

B117 reste « non applicable proposé » **tant que vous n'avez pas tranché** ; l'audit est joint comme preuve. Option recommandée : R1 (remplacer l'exclusion par la page d'information), ce qui rend l'élément livrable sans décision commerciale.
