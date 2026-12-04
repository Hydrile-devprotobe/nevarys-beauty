# LOT 02 — Phase D : interfaces clientes BEAUTY (réservation)

Date : 2026-12-04. Gabarits Django réels (pas de maquette), design system Imperial Nocturne existant
(classes `colonnes-achat`, `recap`, `champ`, `avis`, `carte-statut`, `chrono`). Aucun JavaScript ajouté.

## Routes

| URL | Rôle | En-têtes |
|---|---|---|
| `/produit/<slug>/` | bouton « Réserver sans payer maintenant » si `mode_actif`, clé HMAC présente et article réservable | inchangés |
| `/reserver/<sku>/` (`?o=lien` : lien produit partagé) | formulaire : quantité, prénom, nom, téléphone, ville (liste des zones desservies proposée), quartier, e-mail facultatif ; aucun compte, panier, opérateur, PIN ni paiement | `no-cache, no-store` |
| `/reservation/confirmee/` | confirmation après POST-redirect-GET (303), référence, numéro masqué, lien privé | `no-store` |
| `/reservation/suivi/<jeton>/` | entrée par jeton : vérifie, mémorise en session serveur, redirige (303) | `no-store`, `Referrer-Policy: no-referrer` |
| `/reservation/suivi/` | suivi sans secret dans l'URL, historique client, annulation | `no-store` |
| `/reservation/suivi/annuler/` | POST ; seulement depuis l'appareil d'origine (cookie `nx_resa_appareil`, HttpOnly, SameSite=Lax, Secure en production) | 303 |

Parcours désactivé (`mode_actif = False`) ou clé HMAC absente : toutes ces routes répondent 404 et le
bouton disparaît de la fiche — retour arrière sans trace visible.

## Choix et contraintes respectées

- Pas de `no-referrer` sur la page de suivi : elle porte un formulaire, et `no-referrer` ferait envoyer
  `Origin: null` (CSRF refusé) ; le jeton n'y figure de toute façon pas dans l'URL.
- Jeton masqué dans les journaux d'accès (`core/journal_gunicorn.py`), comme le suivi de commande.
- Notes internes de l'équipe (détail des rappels, auteurs) jamais montrées : chronologie client filtrée.
- Téléphone masqué (`+237 6•• •• •1 11`) sur les pages client.
- Contacts (téléphone, WhatsApp) et horaires affichés uniquement s'ils sont saisis en base ; WhatsApp
  = lien `wa.me` de contact manuel, texte limité à la référence, aucun envoi automatique.
- Aucun délai de rappel garanti affiché : seule la durée de mise de côté (lue en base, hypothèse
  configurable) et les horaires saisis. Frais de livraison annoncés « lors de l'appel », aucun tarif inventé.
- Mentions : « Vos coordonnées servent uniquement à traiter cette demande » + lien vers la politique de
  confidentialité existante ; aucun texte juridique ni consentement inventé. Le nouveau cookie est déclaré
  sur la page « Cookies et données » (strictement nécessaire).
- Codes HTTP : 400 saisie, 409 stock/prix/plafond, 429 limiteur réseau.

## Vérifications

- Tests Django : `reservations/tests/test_vues_client.py` (16 tests : routes désactivées, bouton conditionnel,
  PRG et double envoi idempotent, erreurs accessibles, prix changé, stock, limiteur, origine lien, entrée
  par jeton, autre appareil, annulation, jeton invalide/révoqué, notes internes, masquage des journaux).
- Navigateur réel : `scripts/lot02/parcours.sh` (Chromium/Playwright 1.63.0, axe-core 4.10.3) — fiche →
  erreurs → envoi → confirmation → suivi → annulation à 320, 375, 768, 1024, 1440 et 1920 px : aucun
  débordement horizontal, 0 violation axe WCAG 2.2 A/AA sur 25 états, aucune erreur console hors 400
  attendu, invariants de stock vérifiés à la fin.
- Défaut corrigé en cours de recette : à 320 px, la barre d'action collante tronquait le bouton
  (texte du résumé trop long) ; le résumé affiche désormais le montant.
- Limite : axe ne remplace pas un test avec lecteur d'écran ni un test utilisateur humain (non réalisés).
