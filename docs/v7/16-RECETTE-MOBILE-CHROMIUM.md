# Recette de l'application mobile native — environnement de développement (Chromium)

Date : 2026-11-28. **Cette recette n'est pas une validation sur appareil réel** (voir `15-RECETTE-MOBILE-APPAREILS.md`).
Elle exécute la MÊME application (React Native, navigation native, mêmes écrans) compilée en export web (`react-native-web`)
dans Chromium 390 × 844 (×2), contre un serveur BEAUTY local jetable, prestataire de paiement SIMULÉ (aucun débit).

## Ce qui a été exécuté

| Suite | Résultat |
|---|---|
| `mobile/tests/web-recette/natif.js` (interface complète) | **21/21 étapes, 0 erreur JavaScript** |
| `mobile/tests/api.recette.test.ts` (client typé contre serveur réel) | **8/8** |
| `npm test` (client HTTP/API, panier, liens profonds, erreurs, formats, hôtes de paiement, mise en page) | **28/28** |
| `npm run typecheck` (application + tests) | OK |
| Django : API mobile (compte, catalogue, commandes, Box, services, mobile) | 100 % vert dans la suite de 968 tests |

Étapes de `natif.js` : A1 présentation · A2 accueil · A3 recherche/filtres · A4 fiche produit · A5 panier + code promo invalide ·
B1 commande invité · B2 paiement Mobile Money simulé + statut confirmé · B3 panier vidé · C1 inscription · C2 code OTP (faux puis bon) ·
C3 commande invitée rattachée au compte · C4 détail + justificatif PDF · C5 favoris · C6 adresses · C7 PRIVILÈGE · C8 cartes cadeaux ·
C9 messagerie · C10 réglages et push préparé · C11 déconnexion/reconnexion · D1 coffret · D2 Box et configurateur.
Captures : `docs/v7/captures-mobile/` (20 images).

## Défauts réels trouvés par cette recette, tous corrigés avec test

| # | Défaut | Correction |
|---|---|---|
| 1 | Le panier mémorisait le prix PROMOTIONNEL : le serveur refusait la commande (409 « prix modifié ») | Le panier garde le prix catalogue ; la remise s'affiche dans le devis. Alignement sur le devis serveur après refus (`applyQuotePrices`) |
| 2 | Un code promo invalide saisi à côté d'une promotion automatique était mémorisé comme « code utilisé » sur la commande | Serveur : `code_promo` enregistré seulement s'il est réellement appliqué (2 tests). L'app n'envoie plus un code refusé par le devis |
| 3 | Réponses HTTP 204 avec un corps (`{}`) : réponse invalide pour les clients stricts (déconnexion cassée derrière un proxy) | `HttpResponse(status=204)` partout + test |
| 4 | La réponse de connexion ne contenait pas l'e-mail du client : plantage de l'app après reconnexion | Même représentation du client partout (`client_json`) + test ; cache mobile protégé |
| 5 | Les listes (adresses, favoris, commandes) ne se rafraîchissaient pas après une écriture | Relecture au retour sur l'écran + invalidation après écriture |
| 6 | Interface : doublons de marge dans les totaux, icône d'œil absente, boutons de champ mal alignés, libellés d'onglets coupés | Composants `Line`, `Field(action)`, icônes `eye/eyeoff`, hauteur d'onglets |
| 7 | La feuille modale n'est pas rendue par l'export web | Présentation « modal » sur Android/iOS, « card » sur le web uniquement |

## Limites assumées

- Pas de mesure de fluidité 60 FPS ni de profilage (Perfetto / Instruments) : appareils réels requis.
- Haptique, partage natif, magasin sécurisé (Keychain/Keystore), navigateur de paiement intégré, liens profonds système,
  TalkBack/VoiceOver, texte système à 200 % : non exerçables ici (protocole R01–R21, A01–A06, P01–P06).
- Notifications push : préparées (`src/push.ts`, `POST /api/devices`), **désactivées** ; aucune permission demandée.
