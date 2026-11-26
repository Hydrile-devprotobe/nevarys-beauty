# Application mobile — adaptations

Fichiers : `mobile/src/layout.ts` (nouveau), `mobile/src/App.tsx`, `mobile/app.config.js`, `mobile/tests/layout.unit.test.ts` (nouveau), `mobile/package.json` (script de test).

| Sujet | Avant | Après |
|---|---|---|
| Orientation | verrouillée en portrait | libre (`orientation: 'default'`) ; Android 16 ignore d'ailleurs le verrouillage sur les écrans ≥ 600 dp |
| Largeur | coquille de 540 pt, grille fixe à 48,3 % | coquille jusqu'à 1 100 pt, grille de 1 à 4 colonnes calculée sur la fenêtre (`useWindowDimensions`) |
| Texte système agrandi | grille inchangée | une colonne de moins à ×1,6, une seule à ×2 ; aucun blocage global de l'agrandissement (titres seulement plafonnés à ×1,5–1,6) |
| Hauteurs | ouverture 332 pt, photo 285 pt fixes | bornées par la hauteur de la fenêtre |
| Paysage | en-tête 64 pt + onglets 58 pt | en-tête 48 pt, onglets 48 pt icône et libellé côte à côte |
| Tablette | colonne étroite | fiche produit en deux colonnes, formulaires limités à 680 pt |
| Clavier | non géré sur iOS | `automaticallyAdjustKeyboardInsets`, fermeture au glissé ; onglets masqués pendant la saisie sur Android |
| Cibles | puces 42 pt, bouton d'ouverture 43 pt, lien « Tout voir » ~33 pt, logo 40 pt en paysage | 44 pt minimum partout |
| Pastille du panier | hauteur fixe | hauteur minimale (texte agrandi) |
| Zones sûres | `SafeAreaView` | inchangé, vérifié en paysage |

API, panier local, jetons de suivi, clé d'idempotence et ouverture du paiement dans le navigateur externe sont inchangés.

## Vérification

- `npm run typecheck` : OK ; `npm test` : 9 tests réussis (dont 4 sur la mise en page : 320–430, tablettes, paysage, texte agrandi).
- Rendu vérifié par export web Expo (react-native-web) en mode démonstration à 320 × 568, 390 × 844, 844 × 390, 768 × 1 024, 1 024 × 768 et 1 280 × 800 : aucun débordement, aucune erreur, cibles ≥ 44 px. Captures : `captures/mobile/*_web-expo.jpg`.
- **Limite** : il s'agit d'une émulation web. Le rendu natif Android et iOS, le clavier réel, les encoches, les pliables et le multifenêtre restent à tester sur appareils (voir 14-POINTS-OUVERTS.md). **iOS n'est pas déclaré validé.**

## Décision à prendre

`ios.supportsTablet` reste à `false` : l'activer impose des captures iPad et une revue App Store. Sur iPad, l'application s'affiche donc en mode compatibilité iPhone.
