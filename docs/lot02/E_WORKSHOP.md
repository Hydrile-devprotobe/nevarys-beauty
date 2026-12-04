# LOT 02 — Phase E : WORKSHOP, jetons, outbox, notifications

Date : 2026-12-04. Aucun envoi réel : e-mails capturés localement (backend `locmem` en test,
console en local). Aucun SMS, aucun WhatsApp automatique, aucun appel automatique.

## Droits (serveur)

| Permission | Rôles | Pages |
|---|---|---|
| `demandes_resa.traiter_demandes` | Direction, Logistique | file, fiche, actions, saisie assistée |
| `demandes_resa.regler_reservations` | Direction | réglages, plages horaires, liens produits |

Rôles synchronisés par `accounts.roles.synchroniser_roles` (post_migrate). Chaque vue est protégée par
`workshop.catalogue.permission` : 403 sans droit, y compris en POST direct (testé). Le menu n'est
qu'un confort : les sections `reservations` et `reservations_reglages` sont deux onglets de l'entrée
« Ventes › Commandes » (menu court conservé : 23 entrées). Compteur « À traiter » : demandes reçues
non encore rappelées, visible seulement avec `traiter_demandes`.

## Pages

- `/reservations/` : file triée par échéance de détention (la plus urgente d'abord), filtres
  À traiter / Rappel à faire / Rappel tenté / Confirmées / Terminées, échéance dépassée signalée.
- `/reservations/<uuid>/` : coordonnées (équipe habilitée), articles, stock retenu, chronologie interne
  (notes et auteurs), actions :
  - rappel : client joint / injoignable + note interne (jamais montrée au client, testé en phase D) ;
  - confirmation : stock retenu jusqu'au plafond absolu, jamais au-delà ;
  - annulation : motif obligatoire, stock rendu, invariants vérifiés ;
  - nouveau lien de suivi : révoque les anciens jetons, affiche le nouveau **une seule fois** dans la
    réponse au POST (ni session, ni message flash, ni base en clair : seule l'empreinte HMAC est
    stockée) ; à transmettre à la main ;
  - conversion en commande : bouton visible, désactivé, explication DEC-274 ; le POST direct est
    refusé par le service (`ConversionNonAutorisee`).
  Une demande échue consultée est expirée à la lecture (filet si la passe de tâches est en retard).
- `/reservations/nouvelle/` : saisie assistée (appel entrant), canal `assistee`, mêmes contrôles de
  stock, prix, zone et plafond par numéro que le formulaire en ligne ; idempotente (clé de formulaire).
- `/reservations/reglages/` : paramètres (`modifier_parametres` : verrou, validation, historique
  avant/après + auteur), plages horaires (ajout/retrait historisés), état (clé serveur, détentions,
  écarts de stock), liens produits `?o=lien` à partager manuellement.

Toutes ces pages répondent `Cache-Control: no-store` (coordonnées, liens de suivi).

## Jetons de suivi (rappel des phases B à D)

32 octets CSPRNG (`secrets.token_urlsafe`), empreinte HMAC-SHA256 avec séparation de domaine et clé
dédiée `NEVARYS_RESA_CLE_HMAC` (rotation : `NEVARYS_RESA_CLES_ANCIENNES`), expiration, révocation.
Jeton seulement dans l'URL d'entrée (303 vers une page sans secret, `Referrer-Policy: no-referrer`),
masqué dans les journaux d'accès. Cookie d'appareil HttpOnly/Lax/Secure (en HTTPS) pour l'annulation.

## Outbox et e-mails

- Intentions écrites dans la transaction de création (`operations.outbox.mettre_en_file`), rendues et
  envoyées après commit par `traiter_file` (processus de tâches), reprises bornées.
- `resa_nouvelle` → adresse d'équipe `NEVARYS_RESA_EMAIL_EQUIPE` si configurée (sinon aucun message) :
  référence, canal, articles, ville, échéance, chemin WORKSHOP ; **sans numéro de téléphone**.
- `resa_accuse` → e-mail du client s'il l'a donné : référence, articles, total indicatif,
  « aucun paiement », échéance ; **sans lien ni jeton** (le lien est affiché à l'écran après envoi).
- Testé : rendu réel par `traiter_file`, contenu vérifié dans `mail.outbox`, aucun jeton, déduplication.

## Tests ajoutés

`reservations/tests/test_workshop.py` (17 tests) : 403 sans droit (GET et POST), Logistique sans
réglages, anonyme redirigé, compteur et menu, fiche et conversion désactivée, rappel puis confirmation,
annulation motivée et invariants, lien affiché une fois et fonctionnel, expiration à la lecture,
filtres et tri, saisie assistée idempotente, stock insuffisant, réglages historisés, valeur invalide
refusée sans historique, plages historisées, e-mails rendus par l'outbox.

## Limites

- Pas de canal d'alerte externe pour l'équipe (e-mail seulement si une adresse est configurée).
- La conversion demande → commande reste bloquée par DEC-274.
- Pas d'export CSV de la file (non demandé).
