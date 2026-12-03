# Phase E — Spécification : sécurité, suivi privé, vie privée

Garanties à implémenter côté serveur (DP-3). Le prototype JS n'en prouve aucune.

## 1. Suivi privé : lecture séparée des actions sensibles
- Jeton de suivi : 32 octets de `secrets.token_urlsafe`, jamais stocké en clair ; stocké = `SHA-256(sel ‖ jeton)` (patron existant `orders.services.empreinte_jeton`) ; comparaison à temps constant (`hmac.compare_digest`) ; unicité d'empreinte.
- Portée : le jeton ne donne QUE la lecture de l'état public (états en langage simple, produit, quantité, total, échéance, prénom). Aucun nom de famille, téléphone, adresse ni détail interne.
- Expiration et révocation vérifiées à CHAQUE requête (lecture ou action), côté base ; renouvellement ⇒ ancien jeton invalidé atomiquement.
- Actions sensibles (annulation, modification) : exigent un second élément : (a) preuve de l'appareil d'origine = cookie opaque signé, HttpOnly, Secure, SameSite=Lax, stocké en base avec empreinte ; OU (b) défi de vérification : rappel du centre d'appels vers le numéro enregistré, ou code à usage unique envoyé par un canal enregistré SI le canal existe (aucun SMS/WhatsApp automatique n'est autorisé aujourd'hui). Les quatre derniers chiffres du téléphone ne suffisent JAMAIS (DEC-249).
- Le cookie appareil n'est qu'une COMMODITÉ pour annuler : jamais une condition pour consulter le suivi sur un autre appareil.
- Journaux et fuites : URL contenant un jeton ⇒ `Referrer-Policy: same-origin` (existant) renforcé en `no-referrer` sur ces pages ; `Cache-Control: no-store, private` ; `X-Robots-Tag: noindex` ; masquage des jetons dans les journaux d'accès/serveur (filtre Caddy/gunicorn), Sentry-like : scrubbing ; pas de liens sortants ; pas d'analytics tiers sur ces pages.
- Réponses uniformes : jeton inconnu/expiré/révoqué ⇒ même message générique ; délai constant approximatif ; limiteur par IP et global sur les essais de jeton.

## 2. Récupération du suivi (PP9)
Formulaire « Retrouver ma réservation » : réponse TOUJOURS neutre (existe ou non) ; création d'une `RecuperationDemande` traitée par le centre d'appels qui rappelle le numéro enregistré après vérification d'identité PROPORTIONNÉE (questions sur éléments connus de la réservation, sans les divulguer) ; aucune donnée affichée en ligne ; limiteurs persistants par numéro (HMAC), réseau, global ; numéros fixes (8 chiffres) cohérents entre réservation et récupération (constat D1). Aucun nouveau lien n'est transmis par SMS/WhatsApp automatiquement ; envoi manuel assisté seulement, après arbitrage LOT 02.

## 3. Sessions, CSRF, identité, rôles
Identité TOUJOURS issue de la session serveur (`request.user`), jamais d'un champ de formulaire ni d'un en-tête fourni par le client ; contrôle objet (propriétaire/affilié/rôle) et contrôle de permission dans chaque vue et chaque service (`has_perm`, vérification d'appartenance) ; moindre privilège ; MFA interne (existant `accounts/mfa.py`, `NEVARYS_MFA_OBLIGATOIRE`) ; Axes (existant) ; cookies `__Host-` HttpOnly/Secure/SameSite=Lax en production (existants) ; CSRF sur tout POST ; pages publiques sans état sensible dans les cookies. Affilié : compte restreint, aucune permission `voir_coordonnees_clients`, aucune requête retournant des données clients ; les agrégats exposés à l'affilié sont limités à ses propres ventes (référence de vente, produit, montants, états) sans identité client.

## 4. CSP et front
CSP existante conservée (`POLITIQUE_CONTENU` : default/script/style 'self', aucun inline). Les gabarits n'utilisent ni `style=`, ni attributs `on…=`, ni `<script>` inline ; test de garde `core/tests/test_csp_gabarits.py` couvre tout nouveau gabarit. JS externe dans `static/js/` ; dégradation sans JS : tous les formulaires fonctionnent en POST classique (le JS n'est qu'un enrichissement : feuille, focus, compteur).

## 5. Modèle de menaces (résumé STRIDE)
| Menace | Vecteur | Contrôle |
|---|---|---|
| Usurpation du suivi | jeton deviné/volé | CSPRNG 256 bits, hachage, expiration, révocation, no-referrer |
| Annulation par un tiers | lien partagé | action sensible = appareil d'origine ou défi ; jamais 4 chiffres |
| Accaparement de stock | réservations en masse | plafonds partagés, détention courte, plafond absolu, disjoncteur, validation par rappel |
| Énumération de numéros | formulaire de récupération | réponse neutre et uniforme, limiteurs |
| Fraude affilié | auto-attribution, comptes multiples, faux clients, changement de numéro de retrait | règles d'attribution, 04 §6, revue indépendante |
| Falsification interne | modification de commission/retrait | grand livre append-only, séparation des tâches, journal d'audit |
| Rejeu webhook | requête répétée | signature, horodatage, `cle_dedup` unique |
| Injection / XSS | champs libres (nom, quartier) | échappement par défaut Django, longueurs bornées, CSP |
| Fuite de données | journaux, exports, sauvegardes | pas de PII en clé de limiteur, masquage, chiffrement des sauvegardes, accès par rôle |
| Déni de service | pics de réservations | limiteurs, file, `nevarys_taches` à SKIP LOCKED |

## 6. Vie privée, conservation, sauvegardes (QUESTIONS À FAIRE VALIDER, aucune conformité conclue)
Données collectées : prénom, nom, téléphone, ville, quartier (+ e-mail facultatif). Finalité : traiter la demande de réservation. Principes à documenter : minimisation, information claire à la collecte, durée de conservation par type (demande non confirmée, commande, journal), suppression/anonymisation (modèle existant : `customers.services.supprimer_compte`, `exporter_donnees`, `nevarys_purge_clients`), droits d'accès/rectification/suppression, sous-traitants (hébergeur, prestataire de paiement), transferts. Sauvegardes : chiffrées, restauration testée (existant LOT 00 : procédure de sauvegarde/restauration), purge des suppressions légales après rotation. Questions juridiques camerounaises à soumettre à un avocat local (non engagées) : base légale et obligations de déclaration auprès de l'autorité compétente en protection des données personnelles ; durée minimale/maximale de conservation des données de commande et comptables ; consentement pour contacts commerciaux ; hébergement hors du pays ; mentions obligatoires ; cadre applicable aux paiements mobiles et aux commissions d'intermédiaires (statut de l'affilié, fiscalité, déclarations). Aucun texte de loi n'est cité ici comme établi.

## 7. Audit
Chaque action sensible écrit un `AuditEvent` (existant : acteur, action, cible, détails JSON) : création/annulation/confirmation, attribution manuelle, validation de commission, demande/approbation/exécution de retrait, ajustement, suspension d'affilié, lecture de données personnelles par un agent. Les entrées d'audit ne sont ni modifiables ni supprimables depuis l'application (droits applicatifs : ajout seul ; revue périodique indépendante du journal par une personne distincte des opérateurs).
