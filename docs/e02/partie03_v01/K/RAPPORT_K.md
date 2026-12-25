# E02-K — API et intégrations sécurisées : constats, corrections, preuves

Environnement de mesure : local, PostgreSQL 17.12, Python 3.13, données fictives. CI distante : **bloquée** (facturation),
aucun résultat distant revendiqué. Aucune instance réelle, aucun paiement réel, aucun test intrusif externe.

## 1. Défauts trouvés et corrigés

Chaque défaut a été reproduit par un test en échec avant correction.

| # | Défaut constaté | Correction | Preuve |
|---|---|---|---|
| 1 | Corps JSON qui n'est pas un objet sur `POST /api/checkouts` : erreur 500 | 422 | `core/tests/test_e02_k_api.py` |
| 2 | R-124 : contrôle puis comptage des mots de passe non atomiques | essai compté avant vérification, sous verrou | `core/tests/test_e02_k_essais.py` |
| 3 | Routes vérifiant un mot de passe sans borne (changement, suppression, profil WORKSHOP) | bornées, compteur partagé web/API | idem |
| 4 | Panne du limiteur : erreur 500 sur certaines routes | 503 + `Retry-After`, secret non vérifié | idem |
| 5 | Connexion équipe : borne django-axes contournable en parallèle | verrou par identité et adresse | idem |
| 6 | Second facteur équipe : rejeu et appareils de secours en double sous concurrence | ligne verrouillée, un seul appareil | tests TOTP |
| 7 | 6 envois simultanés = 6 commandes (API et web) | verrou consultatif par clé, clé web à usage unique | `storefront/tests/test_e02_k_concurrence.py` |
| 8 | 6 abonnements / 6 commandes d'échéance simultanés | verrou puis relecture | idem |
| 9 | 6 demandes de retour ou remboursement simultanées | commande verrouillée | idem |
| 10 | 6 achats simultanés de carte cadeau = 6 commandes payables (API, web) | `Idempotency-Key` facultatif (API, mobile), clé web | idem |
| 11 | Devis : total de ligne non nul pour une quantité invalide | total 0 | `storefront/tests/test_e02_k_falsification.py` |
| 12 | Courriel et adresse IP en clair dans les journaux de blocage | pseudonymes HMAC ; refus tracés ; `X-Request-ID` | `core/tests/test_e02_k_journaux.py` |
| 13 | Listes d'API : requêtes SQL proportionnelles au nombre d'objets | chargements groupés | `storefront/tests/test_e02_k_requetes.py`, `REQUETES_SQL_AVANT_APRES.csv` |

Contrats publics : aucun champ retiré ni renommé. Ajouts : en-tête `X-Request-ID` (réponses de l'application ; pas sur les fichiers statiques), `Idempotency-Key` facultatif sur
l'achat de carte, codes `503 request_in_progress` / `limit_unavailable`. L'application mobile traite déjà les 503
(tentative conservée, même clé). Aucune migration, aucune dépendance, aucun changement de règle commerciale.

## 2. Inventaire, matrice des droits, contrats

- `INVENTAIRE_ROUTES.csv` (`scripts/e02/inventaire_api.py`) : 487 routes (197 BEAUTY, 290 WORKSHOP), dont 63 routes
  d'API et 73 couples méthode + chemin ; 36 routes d'API à jeton, 27 ouvertes (liste explicite et testée).
  La colonne « limite » est une lecture statique du code : indication, pas une preuve.
- `MATRICE_DROITS_ROLES.csv` (`scripts/e02/matrice_permissions.py`, outil existant) : contrôle et permissions par
  route et par rôle ; exécutée requête par requête par `accounts/tests/test_matrice_routes.py`.
- `COMPARAISON_DROITS.txt` (`scripts/e02/matrice_droits.py`, outil existant) : 5 125 appels réels, aucun code
  différent de la référence `06f00b3`.
- `CONTRATS_MOBILE.csv` (`scripts/e02/contrats_mobile.py`, outil existant) : 74 appels de `mobile/src/client.ts`,
  73 couples ; `core/tests/test_contrats_mobile.py` les exécute tous. Tests mobiles : 67 réussis (lanceur
  `node --test`, pas jest), `tsc` sans erreur.

Droits de l'API BEAUTY :

| Accès | Portée | Contrôle |
|---|---|---|
| Anonyme | catalogue, contenus publics, devis, commande invitée, ouverture de compte et de session | prix et stock recalculés par le serveur |
| Jeton de commande | suivi d'une seule commande invitée | jeton propre à la commande |
| Jeton client | ses commandes, adresses, favoris, messages, cartes, abonnements | filtrage par client ; deux identités testées sur toute route à identifiant |
| WORKSHOP (hôte distinct) | équipe avec second facteur | permission par route ; l'API n'existe pas sur cet hôte |

## 3. Flux et frontières de confiance

```mermaid
flowchart LR
  subgraph I[Internet : non fiable]
    N[Navigateur]:::x
    M[Application mobile]:::x
    P[Prestataire de paiement]:::x
  end
  subgraph B[Réseau bordure]
    C[Caddy : TLS, en-têtes, adresse client]
  end
  subgraph A[Application]
    W[Django web : hôtes BEAUTY et WORKSHOP]
    T[Tâches planifiées]
  end
  subgraph D[Réseau données, interne]
    PG[(PostgreSQL)]
  end
  N --> C
  M --> C
  P -- webhook signé --> C
  C --> W
  W --> PG
  T --> PG
  W -- sortie --> P
  classDef x stroke-dasharray: 4 3
```

| Frontière | Ce qui n'est jamais cru | Contrôle |
|---|---|---|
| Client → serveur | montant, devise, rôle, identifiant d'objet, adresse annoncée | recalcul serveur, filtrage par propriétaire, `NEVARYS_PROXIES_APPROUVES` |
| Prestataire → serveur | retour navigateur, message sans signature | signature, puis vérification auprès du prestataire (détail : phase L) |
| Application → base | rôle SQL d'exécution à moindre privilège | `deploy/` (LOT 06), réseau `donnees` interne |
| Équipe → WORKSHOP | session client, session affilié | hôte et cookies distincts, second facteur, permissions |

État réel : l'adaptateur de paiement par défaut est le simulateur ; il est refusé en production. Courriel et
notifications : préparés, non activés. Schéma fondé sur `deploy/compose.prod.yml`, non vérifié sur instance réelle.

## 4. Points laissés au propriétaire

**R-117 — nom d'hôte et passkeys.** Les passkeys sont liées à `NEVARYS_WORKSHOP_HOST`. Décision attendue avant tout
enrôlement réel : le nom d'hôte définitif. Aucun code à changer. Recommandation : le fixer au LOT 08, avant la
première inscription d'une clé.

**R-123 — second facteur affilié.** État vérifié : clé TOTP lisible par le serveur en base ; premier enrôlement
protégé par le seul mot de passe ; réinitialisation par une seule personne habilitée (motif obligatoire, conflit
d'intérêts refusé, sessions révoquées, audit, affilié prévenu). Rien n'a été modifié.

| Option | Effet | Coût / risque | Retour arrière |
|---|---|---|---|
| A. Code envoyé au courriel vérifié avant le premier enrôlement | un mot de passe volé ne suffit plus | change le parcours ; dépend du courriel, non activé | drapeau de configuration |
| B. Chiffrement de la clé au repos, clé hors base | une copie de la base ne livre plus les clés | migration de données, clé à sauvegarder | déchiffrement par migration inverse |
| C. Réinitialisation à deux personnes | supprime l'action d'une personne seule | nouvelle règle métier ; deux personnes requises | drapeau |

Recommandation : C avant toute ouverture à des affiliés réels, A quand le courriel sera activé, B avec l'hébergement
(LOT 08). Arbitrage requis : aucune de ces options n'est appliquée.

## 5. Limites et risques restants

- `GET /api/subscriptions` synchronise chaque abonnement sous verrou : le nombre de requêtes croît avec le nombre
  d'abonnements du client (11 pour 1, 56 pour 6). Règle monétaire non modifiée ; pagination ou synchronisation
  différée à arbitrer si le volume le justifie.
- Sans `Idempotency-Key`, deux achats de carte identiques restent deux commandes (contrat conservé) ; les anciennes
  versions de l'application sont dans ce cas. Aucune n'est payée sans confirmation de l'acheteur.
- Les tables django-axes conservent identifiant et adresse IP (nécessaires au blocage) ; durée de conservation à fixer.
- Seuils de limitation non calibrés sur trafic réel (R-98).
- Comportement de Caddy sur instance réelle non testé (B-31).
- Budgets de performance (K-15) : deux gabarits reçoivent un champ caché ; **non rejoués à ce stade**, à mesurer sur
  le commit final (phase O).

## 6. Critères de sortie

| Sous-critère | Statut |
|---|---|
| K-01, K-02, K-03, K-09, K-10, K-11, K-12, K-14, K-16, K-17, K-18 | VÉRIFIÉ en local (voir §1 à §3) |
| K-04, K-05, K-06, K-07, K-13 | CORRIGÉ et vérifié en local |
| K-08 | VÉRIFIÉ sur les entrées hostiles des tests de contrat ; rejeu FORTRESS complet en phase O |
| K-15 | NON TESTÉ à ce stade |

Aucune note n'est attribuée ici : la notation se fait en phase O sur le commit final.
