# Synthèse — intégration Imperial Nocturne

## En bref

La charte Stitch « Imperial Nocturne » (nuit prune, or champagne, magenta, Playfair Display + Manrope, cartes vitrées à liseré or) est appliquée à **BEAUTY**, **WORKSHOP**, aux **pages statiques** (maintenance, indisponibilité, téléchargement de l'APK) et à l'**application mobile**. Le code métier reste la source de vérité : aucune vue de paiement, de stock, de réservation, de webhook, de MFA ou de permission n'a changé de comportement.

Le HTML exporté par Stitch **n'a pas été injecté**. Les styles ont été réécrits dans la feuille existante, sans CDN Tailwind, sans Material Symbols, sans Google Fonts distants, sans images `lh3.googleusercontent.com` (droits inconnus), sans données fictives ni liens `#`. Les polices sont auto-hébergées (OFL), compatibles avec la CSP `'self'` qui reste inchangée.

## Ce qui est livré

| Domaine | Réalisation | Statut |
|---|---|---|
| Fondations | Jetons `--nx-*` (couleurs, surfaces, bordures or, MTN/Orange), polices Manrope et Playfair Display locales, rayons 4→24 px, ombres ambiantes, focus or, jetons de motion (100 → 600 ms) et courbes d'entrée/sortie/mise en page | VALIDÉ (audit, captures) |
| BEAUTY | Bandeau d'annonce, en-tête vitré (recherche, devise), ouverture deux colonnes avec vignette produit réelle, cartes produit Stitch (format, prix or, ajout rapide pour une variante unique), tuiles « Nos univers » par catégorie réelle, bandeau paiement, réassurance, pied 4 colonnes, fiche produit (prix dans le bouton, « Complétez votre rituel » de la même catégorie), panier et récapitulatif vitrés, cartes opérateur MTN/Orange, suivi | PARTIEL : charte VALIDÉE, blocs Stitch sans fonction métier non créés (voir 05) |
| WORKSHOP | Barre latérale nocturne, en-tête vitré, KPI en Playfair or, panneaux, tableaux à en-tête prune et lignes alternées, onglets or, connexion et MFA vitrés (QR sur fond blanc), administration Django aux couleurs | PARTIEL : charte VALIDÉE, écrans Stitch sans données (analytics, VIP, passerelles…) non créés |
| Mobile | Thème sombre, Manrope/Playfair (expo-font, TTF OFL), cartes vitrées, accents MTN/Orange, mention « jamais de code secret », entrées animées respectant « Réduire les animations », logo clair | PARTIEL : rendu web (react-native-web) VALIDÉ ; Android/iOS NON TESTÉ (APK non reconstruit sans accord) |
| Motion | Entrées ease-out, menus 220 ms, modales 260 ms, révélation au défilement sans JS (CSS `animation-timeline`), tout conditionné à `prefers-reduced-motion: no-preference` ; aucun délai bloquant, aucun faux succès | VALIDÉ |
| Accessibilité | Contrastes ≥ 4,5:1 sur tous les couples texte/fond mesurés (pastille panier corrigée), focus visible or, cibles ≥ 44 px, reflow 320 px, texte 200 % | VALIDÉ (automatisé) ; lecteurs d'écran réels NON TESTÉ |
| Performance | LCP accueil 1440 px : 3,26 s → 2,18 s ; boutique −16 % de poids à 1440 px ; correctifs du préchargement de Playfair et des fondus sur les éléments LCP ; tous les LCP mesurés ≤ 2,2 s en 3G rapide | PARTIEL (boutique : +0,14 à +0,16 s FCP, voir 06) |
| Non-régression | 211 tests Django OK (couverture 88 %), ruff, 43/43 parcours, audit 1 134 mesures sans débordement, mobile 9/9 + typage | VALIDÉ |

## Décisions à prendre (métier)

Les fonctions suivantes apparaissent dans Stitch mais n'existent pas dans le code. Elles **ne sont pas simulées** et attendent un arbitrage (détail, coût et prérequis dans [05-ECARTS-ET-ARBITRAGES.md](05-ECARTS-ET-ARBITRAGES.md)) :

comptes clients (connexion, profil, historique, adresses, favoris), fidélité et VIP, Box et abonnements, ventes flash et codes promo, avis clients, diagnostic beauté, conciergerie WhatsApp, newsletter, carte bancaire et paiement à la livraison, statistiques et graphiques, écran des passerelles de paiement, filtres catalogue avancés (prix, marque, famille olfactive), pyramide olfactive structurée.

## Ce qui n'a pas été fait (volontairement)

- **Aucun push, déploiement ni publication** : les modifications sont commitées localement sur `claude/nevarys-cameroun-b2c-fnskkl` et attendent votre accord.
- **Aucun paiement réel** : prestataire simulé uniquement.
- APK non reconstruit (dépend du push et du workflow Android).
- Captures Stitch (`screen.png`) non versionnées : elles contiennent des visuels de droits inconnus. La comparaison a été faite localement (voir 04).
