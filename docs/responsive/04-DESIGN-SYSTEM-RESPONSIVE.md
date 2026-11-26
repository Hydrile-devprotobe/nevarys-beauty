# Design system responsive

L'identité **Prune & Or** est inchangée : couleurs, logos, typographies (Instrument Serif, Inter), rayons, ombres. Seuls l'adaptation et les jetons de mise en page ont été consolidés.

## Jetons ajoutés (`:root`)

| Jeton | Valeur | Rôle |
|---|---|---|
| `--marge-g`, `--marge-d` | `max(var(--gouttiere), env(safe-area-inset-left/right))` | marges latérales respectant l'encoche et les bords arrondis |
| `--largeur-max` | 1 240 → 1 440 → 1 680 px | largeur utile BEAUTY selon l'écran |
| `--largeur-max-w` | 1 360 → 1 600 → 1 840 px | largeur utile WORKSHOP |
| `--cible` | 44 px (existant) | cible tactile minimale, appliquée systématiquement |

## Règles transverses

- **Typographie** : toutes les tailles en `rem` (90 conversions, base 16 px, rendu identique par défaut) ; titres en `clamp()` avec bornes en `rem`. La préférence de taille du navigateur est respectée.
- **Mots longs** : `overflow-wrap: break-word` sur le corps, `anywhere` + `hyphens: auto` sur les noms de produits, titres et surtitres.
- **Hauteurs** : `100svh` / `100dvh` avec repli `100vh` (barres dynamiques des navigateurs mobiles).
- **Grilles** : `auto-fill` + `minmax(min(100%, …rem), 1fr)` ; aucune largeur fixe en px pour les cartes.
- **Tableaux** : classe `empilable` + attribut `data-libelle` sur chaque cellule ; *container query* sur `.tableau-cadre` et `.panneau > .corps` ; libellé visible généré en CSS et masqué aux lecteurs d'écran (`content: attr(data-libelle) / ""`) ; rôles ARIA explicites posés par `workshop.js`.
- **Menus repliables** : `[data-menu-bascule]` + `aria-controls` + `data-replie` ; script partagé `static/js/menu.js` (Échap, retour du focus, libellé mis à jour) ; sans JavaScript, `static/css/sans-js.css` (chargée dans `<noscript>`) affiche les menus. État replié rendu côté serveur : aucun décalage de mise en page.
- **Zones défilantes** : aucune utilisation de `overflow-x: hidden` pour masquer un défaut.
- **CSP** inchangée (`style-src 'self'`, `script-src 'self'`) : aucun style ni script en ligne ajouté.

## Fichiers

- `static/css/nevarys.css` — feuille partagée, section « Responsive transverse » en fin de fichier.
- `static/css/sans-js.css` — repli sans JavaScript.
- `static/css/admin-nevarys.css` — adaptation de l'administration Django.
- `static/js/menu.js` — menus repliables BEAUTY et WORKSHOP.
- `mobile/src/layout.ts` — mise en page de l'application.
