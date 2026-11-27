# Référentiel de design

Le référentiel commun web / mobile est celui de la V5, documenté dans [docs/stitch-integration/03-JETONS.md](../stitch-integration/03-JETONS.md) : jetons `--nx-*` (web) et `colors` / `fonts` / `motion` (mobile, `mobile/src/theme.tsx`), Playfair Display et Manrope locales (OFL), rayons 4 → 24 px, ombres ambiantes, focus or, motion 100 → 600 ms avec `prefers-reduced-motion`.

Variantes sémantiques : **BEAUTY** éditorial (ouverture, cartes vitrées 3:4, titres Playfair, CTA or) ; **WORKSHOP** dense et orienté action (barre latérale nocturne, panneaux, tableaux à en-tête prune et lignes alternées, KPI Playfair or) ; **mobile** identique à BEAUTY, adapté au tactile (cibles 48 px).

## Composants ajoutés ou factorisés en V6 (aucune nouvelle charte)

| Composant | Où | Règle |
|---|---|---|
| Liste de définitions `.liste-definitions` | Réglages (lecture du marché, du paiement, du MFA) | Libellé mauve 13 px gras, valeur blanc soyeux, séparateurs or 15 % ; une colonne sous 360 px (container query) |
| Pagination `workshop/_pagination.html` | Commandes, SAV (même rendu que la médiathèque) | Boutons discrets, « Page n sur N · total », filtres conservés |
| Envoi unique (`menu.js`) + `[aria-busy="true"]` | Tous les formulaires POST | Second envoi ignoré, bouton signalé occupé (curseur « progress », opacité 0,8), état rétabli au retour arrière |
| Vignette de collection `.visuel-collection` | Fiche collection | 4:5, rayon 16 px, liseré or |
| Avis de troncature (`.avis--info`) | Rapprochement | Réutilise le composant d'alerte existant |

Couleurs, typographie, rayons et animations : aucune valeur nouvelle. Contrastes des composants ajoutés : couples déjà mesurés en V5 (mauve sur carte 7,4:1, or sur prune 9,3:1).
