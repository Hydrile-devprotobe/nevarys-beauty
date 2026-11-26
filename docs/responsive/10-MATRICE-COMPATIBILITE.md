# Matrice de compatibilité

## Navigateurs

| Navigateur | Statut | Commentaire |
|---|---|---|
| Chromium / Chrome bureau (moteur Blink actuel) | **VALIDÉ** (automatisé) | 1 134 mesures, 43 parcours |
| Chrome Android (émulation tactile Chromium) | **PARTIEL** | émulation de viewport et du tactile ; pas d'appareil réel |
| Edge | NON TESTÉ | même moteur que Chrome : comportement attendu identique |
| Samsung Internet | NON TESTÉ | moteur Chromium, à vérifier sur appareil Galaxy |
| Safari macOS / iOS (WebKit) | NON TESTÉ | WebKit non disponible dans cet environnement |
| Firefox bureau / Android | NON TESTÉ | Gecko non disponible dans cet environnement |
| Navigateurs intégrés (WhatsApp, Facebook, Instagram, TikTok) | NON TESTÉ | à vérifier sur appareil (lien partagé depuis WhatsApp en priorité) |

## Fonctionnalités CSS récentes et replis

| Technique | Support minimal | Repli prévu |
|---|---|---|
| Container queries | Chrome 105, Safari 16, Firefox 110 | media query ≤ 719 px |
| `svh` / `dvh` | Chrome 108, Safari 15.4, Firefox 101 | `100vh` déclaré avant |
| `content: attr() / ""` (texte alternatif) | Chrome 77, Safari 17.4, Firefox 128 | déclaration `attr()` simple avant (libellé alors relu deux fois) |
| `:has()` (existant) | Chrome 105, Safari 15.4, Firefox 121 | marge de la barre d'achat un peu plus courte sans `:has()` |
| `env(safe-area-inset-*)` | tous navigateurs modernes | valeur de repli `0px` |
| `min()` dans `minmax()` | Chrome 79, Safari 11.1, Firefox 75 | — |

## Application

| Plateforme | Statut |
|---|---|
| Android (APK de recette) | NON TESTÉ sur appareil après ces changements ; compilation à relancer via le workflow Android |
| Rendu web Expo (react-native-web) | VALIDÉ (6 formats, Chromium) |
| iOS / iPadOS | NON TESTÉ — non déclaré validé |
