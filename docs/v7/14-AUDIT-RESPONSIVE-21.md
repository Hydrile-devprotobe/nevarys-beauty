# Audit responsive complet — 21 dimensions (bilan n° 3, § 4)

Outils : `scripts/responsive/audit.js` (mesures : débordement horizontal, cibles tactiles < 24 et < 44 px, éléments masqués, texte coupé, erreurs JavaScript et CSP, présence d'un `h1`), `scripts/responsive/pages_v7.js` (pages des lots V7), `scripts/responsive/donnees_v7.py` (données d'audit jetables), `scripts/responsive/agrandissement.js` (texte 200 %, reflow 400 %), scripts Chromium de chaque lot (16 largeurs).

**Dimensions (21)** : smartphones 320×568, 360×640, 375×667, 390×844, 393×852, 412×915, 430×932 ; tablettes 600×960, 768×1024, 820×1180 ; portables 1024×768, 1280×720, 1366×768 ; bureau 1440×900, 1920×1080 ; grands écrans 2560×1440, **3440×1440 (ultra-large)**, **3840×2160 (4K)** ; paysage smartphone 568×320, 844×390, 915×412.

## Résultats

| Périmètre | Mesures | Résultat |
|---|---|---|
| Pages V7 (83 pages × 21 dimensions) | 1 743 | 0 débordement, 0 cible < 24 px, 0 masquage, 0 erreur JavaScript ou CSP, `h1` présent partout |
| Pages antérieures (141 pages × 21 dimensions, dont les 58 déjà présentes avant V7) | 2 961 | voir « Constats résiduels » |
| Texte à 200 % et reflow 400 % (20 pages × 4 conditions) | 80 | 0 défilement horizontal |
| Contrôles Chromium des lots (16 largeurs) | 7 scripts V7 + lot 3 | tous verts |

## Défauts réels détectés et corrigés pendant cet audit

1. **Styles et gestionnaires en ligne bloqués par la CSP** (`style-src 'self'`, `script-src 'self'`) : barre de progression PRIVILÈGE, barres du graphique d'analyses, note interne de la messagerie, sélection du lien de parrainage. En production, ces éléments auraient été invisibles ou inertes sans que les vérifications structurelles précédentes ne le voient. Corrigé : `<progress>` natif, graphique SVG par attributs, classes CSS, écouteurs dans `static/js`. **Garde-fou permanent** : `core/tests/test_csp_gabarits.py` interdit tout `style=`, tout `on…=` et tout script en ligne dans tous les gabarits.
2. **Graphique à barres de 3 px de haut** (cibles tactiles < 24 px) : remplacé par un graphique à un seul arrêt de tabulation (flèches, Début/Fin, survol, toucher) avec tableau équivalent.
3. **Champs de formulaire non stylés** (carte cadeau) : classe `saisie` appliquée à tous les champs ; case CGV rendue comme les autres cases.
4. **Champ fichier** dépassant à 320 px, **texte technique long** (`code`) : règles CSS globales.
5. **Liens « Se connecter » / « Créer un compte »** qui se chevauchaient à 320 px sur /commande/ : boutons séparés.
6. **Lien de famille** de 21 px de haut sous les surtitres : hauteur minimale de 24 px.
7. **En-tête BEAUTY** : à 200 % de taille de texte sur ordinateur, les icônes dépassaient de 135 px ; l'en-tête passe désormais à la ligne.
8. **Rangées de formulaires** (filtres) : retour à la ligne (`.ligne`), champs fluides.

## Constats résiduels (connus, non bloquants)

- `span.w-env-detail` « coupé » sur WORKSHOP mobile : **faux positif** — texte volontairement masqué (technique `sr-only`) sous 1024 px ; l'information reste lue par les lecteurs d'écran.
- Administration Django (`/admin/`) : libellé de thème, pagination et filtre latéral signalés ; composants du framework, usage Direction recommandé sur ordinateur (point ouvert n° 7 de `docs/responsive/14-POINTS-OUVERTS.md`).
- Pages statiques `file://` (application, maintenance) : ressources absentes hors Caddy (`ERR_FILE_NOT_FOUND`), servies correctement par le serveur.
- L'audit ignore désormais le contenu des accordéons fermés (non affiché, donc ni cible ni masquage) : faux positifs précédents sur la fiche produit à 2560 px et plus.

## Ce que cet audit ne couvre pas

Aucun test sur appareil réel (Android, iOS, tablettes, écrans 4K physiques) : la couverture est celle de Chromium émulé. L'interface mobile native n'est pas auditée ici (elle n'est pas développée pour les nouvelles fonctions).
