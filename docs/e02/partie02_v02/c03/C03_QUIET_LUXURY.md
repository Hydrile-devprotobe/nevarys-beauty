# C03 — Quiet Luxury par plateforme (E02 partie 02 V02, 2026-12-24)

Mesures de laboratoire en local, base et comptes fictifs, Chromium sous Linux. Rien n'a été déployé ni activé.

## Résultat

- Quatre thèmes cibles intégrés : BEAUTY « Imperial Nocturne adouci » (prune conservée), AFFILIER « Private Banking »
  (anthracite, taupe, sauge, champagne), WORKSHOP « Executive Command » (noir, anthracite, argent, champagne), mobile
  « Imperial Nocturne » natif adouci.
- **Imperial Nocturne reste le thème par défaut partout.** La validation esthétique et l'activation restent à la
  décision du propriétaire.
- 24/24 écrans dans tous les budgets, en Imperial (`poids_imperial.txt`) et en thème cible (`poids_quiet.txt`).
- Contrastes : 0 violation « color-contrast » d'axe sur les 24 écrans dans les deux thèmes, 0 erreur de page ; les paires
  de jetons (textes, états, focus, bordures, boutons) passent les seuils 4,5:1 et 3:1 sur les quatre plateformes.
- Mobile : recette web 39/39 dans les deux thèmes, 34 écrans audités, 0 violation ; typage et 60 tests unitaires verts.
- Suite Django complète en local, PostgreSQL réel, sur le code de `f31239a` : 1 979 tests, 0 échec, 1 ignoré, couverture
  93 %. La CI GitHub ne s'exécute pas (facturation, B-39) : elle n'est pas comptée comme verte.

## Activation et retour arrière

| Cible | Activer (local ou recette seulement) | Revenir |
|---|---|---|
| BEAUTY, AFFILIER, WORKSHOP | `NEVARYS_THEMES_CIBLE=beauty,affilier,workshop` (au choix) | vider la variable |
| Mobile | construire avec `EXPO_PUBLIC_THEME_CIBLE=1` | reconstruire sans la variable |

En production (`NEVARYS_ENV=production`), la variable est sans effet. Le choix fait par la personne avec le bouton
d'étude prime sur la configuration.

## Fonctionnement

- Source unique inchangée : `jetons/themes.json` (palettes) et `jetons/quiet.css` (règles). `scripts/jetons/generer.py`
  produit `nv-jetons.css` (Imperial seul), `nv-quiet.css` et `mobile/src/jetons.ts` ; génération vérifiée identique.
- `nv-quiet.css` est autonome et limitée aux jetons réellement lus : en thème cible elle **remplace** la feuille de base,
  ce qui tient le budget CSS. Un test échoue si une variable lue par une page manque dans cette feuille.
- Décors sans produit désaturés (AFFILIER, WORKSHOP), trophée WORKSHOP voilé, lotus et pétales atténués à 45 %. Aucun
  filtre ne vise une photo de produit ni un état.

## Saturation moyenne de la page entière (`saturation.csv`)

B01 −14 % (portrait conservé), B02 à B10 −51 à −64 %, A01 à A06 −74 à −83 %, W01 à W08 −74 à −87 %. Mesure indicative
(chroma CIELAB), pas un jugement esthétique.

## Bascules (`bascule.txt`, `scripts/e02/visuel/quiet.js`)

Sans rechargement ; saisie, focus, défilement et panier rempli (2 lignes) conservés ; réponses serveur inversées : le
dernier choix gagne ; repli opaque en transparence réduite ou sans flou ; contrastes forcés ; aucune animation ajoutée.

## Défauts trouvés pendant la recette et corrigés

1. Thème cible actif : budget CSS dépassé sur 14 écrans sur 24. Corrigé par la feuille autonome.
2. Une règle d'étude effaçait l'image de la barre latérale WORKSHOP. Elle reste, sous un voile.
3. Décors violets restés vifs sur AFFILIER et WORKSHOP. Désaturés.

## Changement d'un test existant

`test_meme_page_a_l_attribut_pres` : en thème cible, la feuille de base porte désormais `media="not all"` (remplacement
au lieu d'une superposition). Le test compare toujours la même page dans les deux thèmes.

## Non vérifié

- Contrastes sur dégradés et images : axe ne les juge pas.
- Survol, erreur, vide, chargement et succès : vérifiés par les jetons, pas capturés écran par écran (à capturer en C04).
- Anneau W02 : les segments champagne, crème et rose sont proches ; les valeurs sont écrites à côté (à revoir en C04).
- Ni appareil réel, ni APK ou application iOS construits avec le thème ; aucun autre navigateur ; aucune revue humaine.

## Captures

48 captures web (24 écrans, deux thèmes), 24 planches côte à côte et les captures mobiles des deux thèmes sont hors
dépôt, à joindre au livrable de C08 ; empreintes dans `captures_empreintes.sha256`. Reproduction :
`scripts/e02/visuel/themes.js`.
