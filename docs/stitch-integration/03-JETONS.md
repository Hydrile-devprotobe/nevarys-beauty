# Jetons de design — DESIGN.md → web → mobile

Une seule palette, déclarée dans `static/css/nevarys.css` (`:root`, préfixe `--nx-`) et recopiée à l'identique dans `mobile/src/theme.tsx` (`colors`). Les anciens noms de rôles (`--prune-nuit`, `--or`, `--ivoire`, `--encre`, `--papier`…) sont conservés et **réaffectés** aux nouvelles valeurs : aucune règle ni aucun gabarit qui les utilisait n'a été cassé.

## Couleurs

| Rôle DESIGN.md | Valeur | Variable web | Mobile | Usage |
|---|---|---|---|---|
| surface-nocturne | `#120A18` | `--nx-nocturne` (= `--papier`) | `nocturne` | fond de page, pied, en-tête mobile |
| surface / background | `#18101E` | `--nx-surface` | `surface` | fond WORKSHOP, coquille mobile |
| surface-container-lowest | `#130B19` | `--nx-surface-basse` | `surfaceLow` | barre latérale, champs, compteurs |
| surface-container-low → highest | `#211827` `#251C2B` `#302636` `#3B3141` | `--nx-surface-1` … `-4` | `surface2`, `surface3` | photos, puces, désactivé |
| surface-imperial | `#230D30` | `--nx-imperial` (= `--prune-nuit`) | `imperial`, `onGold` | cartes, texte sur or |
| surface-plum | `#430B38` | `--nx-prune` | `plum` | en-têtes de tableau, bandeaux, sélection |
| surface-card | `rgba(35,13,48,.72)` | littéral dans les cartes | `card` | cartes produit, encarts |
| primary-container (or champagne) | `#E6C477` | `--nx-or` (= `--or`, `--pourpre`) | `gold` | CTA, surtitres, focus |
| primary | `#FFE1A0` | `--nx-or-clair` | `goldLight` | prix, liens |
| survol or | `#F0D38E` | `--nx-or-vif` | — | survol des CTA |
| secondary-container (magenta) | `#E500A4` | `--nx-magenta` | `magenta` | points d'accent |
| magenta sous texte blanc | `#C4008C` | `--nx-magenta-sombre` | badge | pastille panier (5,6:1) |
| text-silky-white | `#FAF4FA` | `--nx-blanc-soyeux` (= `--encre`, `--ivoire`) | `text` | texte principal |
| on-surface-variant | `#D0C5B4` | `--nx-sur-variante` (= `--texte-2`) | `muted` | texte secondaire |
| text-muted-mauve | `#B89EB8` | `--nx-mauve` (= `--sourdine`) | `mauve` | aides, libellés discrets |
| outline | `#999080` | `--nx-contour` (= `--bordure-forte`) | — | contour des champs (≥ 3:1) |
| border-gold-subtle | `rgba(230,196,119,.25)` | `--nx-bord-or` (+ `-faible` .15, `-fort` .35) | `border`, `borderStrong` | liserés |
| accent-mtn-yellow | `#FFCC00` | `--nx-mtn` | `mtn` | marque MTN |
| accent-orange-money | `#FF7900` | `--nx-orange` | `orange` | marque Orange |
| états | ok `#6FDC9C`, attente `#F2C94C`, erreur `#FF8A8A`, vérif `#FFAFD7` | `--ok`, `--attente`, `--erreur`, `--verif` (+ `-fond` translucides) | `ok`, `error` | statuts, alertes |

## Typographie

| Niveau DESIGN.md | Police | Taille | Web |
|---|---|---|---|
| display-hero | Playfair Display 700 | 32 → 48 px | `.t-xxl` = `clamp(2rem, 4.2vw, 3rem)` |
| headline-lg | Playfair Display 600 | 26 → 36 px | `.t-xl` = `clamp(1.625rem, 3vw, 2.25rem)` |
| headline-md | Playfair Display 600 | 24 px | `.t-l` (≤ 30 px), titres de panneaux WORKSHOP |
| title-lg / title-md | Manrope 700 / 600 | 18 / 16 px | noms de produits, libellés |
| body-md / body-lg | Manrope 400 | 14 / 16 px | texte courant (16 px par défaut) |
| label-tag | Manrope 700, capitales, +0,08 à 0,14 em | 11 px | `.surtitre`, libellés de KPI |
| label-numeric-currency | Manrope 800, chiffres tabulaires | 16 px | `.prix`, `.num` (`tnum`, `lnum`) |

Fichiers : `static/fonts/manrope-latin-wght.woff2` (25 Ko, variable 200–800), `playfair-display-latin-wght.woff2` (38 Ko, 400–900), `playfair-display-latin-wght-italic.woff2` (38 Ko, chargé seulement pour les mots en italique de l'ouverture). Licences OFL : `LICENCE-manrope.txt`, `LICENCE-playfair-display.txt`. Mobile : TTF par graisse via `@expo-google-fonts/manrope` 0.4.3 et `@expo-google-fonts/playfair-display` 0.4.2 (MIT + OFL), chargés par `expo-font` avant de masquer l'écran de lancement ; repli sur la police système en cas d'échec.

## Rayons, ombres, focus

| Jeton | Valeur | Usage |
|---|---|---|
| `--r-s` / `--r` / `--r-m` / `--r-l` / `--r-xl` | 4 / 8 / 12 / 16 / 24 px | pastilles / boutons-icônes / boutons et champs / cartes / ouverture, récapitulatif |
| `--ombre` | `0 12px 32px -4px rgba(18,10,24,.7)` | en-têtes vitrés, cartes au survol |
| `--ombre-3` | `0 24px 64px -8px rgba(0,0,0,.85)` | modales, connexion |
| `--halo-or` | `0 0 20px rgba(230,196,119,.4)` | survol du CTA or |
| `--focus` | anneau 3 px fond + 2 px or clair | tout élément focalisable |

Effet vitré : `backdrop-filter: blur(16–20px)` uniquement sous `@supports`, avec un fond plus opaque par défaut (lisible sans flou).

## Motion

| Jeton | Durée | Brief V5 | Usage |
|---|---|---|---|
| `--d-retour` | 100 ms | retour 80–120 | appui bouton (échelle 0,98), survol de ligne |
| `--d-micro` | 160 ms | micro 120–180 | couleurs, bordures, survols |
| `--d-menu` | 220 ms | menus 180–250 | menu mobile, accordéons |
| `--d-modale` | 260 ms | modales 200–300 | `dialog`, messages, connexion |
| `--d-tiroir` | 300 ms | navigation 250–350 | menu WORKSHOP, changement d'écran mobile |
| `--d-graphique` | 550 ms | graphiques 400–700 | entrée des KPI |
| `--d-edito` | 600 ms | éditorial 400–800 | ouverture, zoom des visuels |
| `--e-entree` | `cubic-bezier(.16,1,.3,1)` | entrées ease-out | |
| `--e-sortie` | `cubic-bezier(.7,0,.84,0)` | sorties ease-in | |
| `--e-layout` | `cubic-bezier(.65,0,.35,1)` | mise en page ease-in-out | |

Règles : toute animation d'entrée est sous `@media (prefers-reduced-motion: no-preference)` ; la règle globale existante neutralise animations et transitions sous `reduce`. Les éléments candidats LCP (titre et visuel de l'ouverture) ne partent jamais d'une opacité nulle (glissement seul). Les élévations au survol sont désactivées sur pointeur tactile (`hover: none`). Mobile : `Appear` (Animated, pilote natif) consulte `AccessibilityInfo.isReduceMotionEnabled()` et suit le réglage en direct.
