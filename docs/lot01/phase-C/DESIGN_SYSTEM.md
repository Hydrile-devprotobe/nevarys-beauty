# NÉVARYS BEAUTY — LOT 01 — PHASE C — Design system « Imperial Nocturne » (fichier de travail interne)

Statut : **proposition de conception**. Aucun code applicatif, aucune migration, aucun déploiement. Les valeurs de couleur et de police sont celles du dépôt (`static/css/nevarys.css`, `static/fonts/`) : **aucune nouvelle identité**.
Fichiers : `design-system/tokens.css` (jetons), `design-system/composants.css` (composants des maquettes), `maquettes/*.html` (63 écrans, données fictives).
Règle CSP du dépôt appliquée aux fichiers HTML internes : aucun `style=`, aucun gestionnaire `on…=`, aucun `<script>` en ligne (test `core/tests/test_csp_gabarits.py`).

## 1. Principes
1. Une identité sombre et précieuse, une action principale par écran (or), tout le reste en retrait.
2. L'élévation se fait par la **luminosité des surfaces** (pas par des ombres lourdes) : léger sur mobile et en faible débit.
3. Simplicité commerciale : peu de composants, réutilisés dans les quatre expériences ; la complexité reste dans le moteur.
4. Accessibilité : texte à fort contraste (marge), cibles de 44 à 48 px, focus visible, états jamais portés par la seule couleur, reflow à 320 px.
5. Performance : deux familles de polices locales (Manrope, Playfair Display), une feuille de composants, aucune image obligatoire.

## 2. Couleurs (jetons de `tokens.css`) et contrastes calculés
Marque : `--nx-nocturne #120A18` (fond), `--nx-imperial #230D30` (fond de marque, texte sur or), `--nx-or #E6C477` (accent d'action unique), `--nx-or-clair #FFE1A0` (liens, focus), `--nx-soyeux #FAF4FA` (texte), `--nx-magenta #E500A4` (**décor et grands textes seulement**), `--nx-magenta-sombre #C4008C` (fond de bouton d'accent sous texte blanc).
Surfaces : `--nx-s0 #130B19`, `s1 #1E1027` (cartes), `s2 #251C2B`, `s3 #302636`, `s4 #3B3141`. Textes secondaires : `--nx-texte-2 #D0C5B4`, `--nx-mauve #B89EB8`. Contour de composants : `--nx-contour #999080`. États : ok `#6FDC9C`, attente `#F2C94C`, erreur `#FF8A8A`, info `#FFAFD7`.

Contrastes calculés (formule WCAG, script Python ; **valeurs calculées sur les couleurs déclarées**, non sur un rendu avec dégradé) :
| Paire | Ratio | Lecture |
|---|---|---|
| Texte soyeux / nocturne | 17,91:1 | marge très large |
| Texte soyeux / carte `#1E1027` | 16,73:1 | idem |
| Texte soyeux / surface-3 | 13,31:1 | idem |
| Texte secondaire `#D0C5B4` / nocturne, carte, surface-3, surface-4 | 11,39 ; 10,64 ; 8,47 ; 7,24:1 | ≥ 7:1 partout |
| Mauve `#B89EB8` / nocturne, carte, surface-3 | 7,97 ; 7,44 ; 5,92:1 | **réserver le mauve aux fonds nocturne et carte** (5,92 sur surface-3 = marge faible) |
| Or clair `#FFE1A0` / nocturne, carte, impérial | 15,27 ; 14,27 ; 14,11:1 | liens et focus |
| Texte `#230D30` sur bouton or `#E6C477` ; sur survol `#F0D38E` | 10,69 ; 12,30:1 | bouton principal |
| Blanc sur magenta sombre `#C4008C` | 5,64:1 | bouton d'accent (rare) |
| **Magenta `#E500A4` en texte** / nocturne, carte, impérial | **4,50 ; 4,20 ; 4,15:1** | **interdit en texte normal** (marge nulle ou insuffisante) ; autorisé en décor |
| Contour `#999080` / nocturne, carte, surface-3 | 6,15 ; 5,74 ; 4,57:1 | ≥ 3:1 : contours de champs et d'options |
| Or `#E6C477` (bordure option, badge) / nocturne, carte | 11,57 ; 10,81:1 | |
| Erreur `#FF8A8A` / nocturne ; sur fond d'alerte ≈ `#2A1620` | 8,55 ; 7,50:1 | + symbole + mot « Erreur » |
| OK `#6FDC9C`, attente `#F2C94C` / nocturne | 11,45 ; 12,23:1 | |
| Filet or à 25 % sur nocturne | ≈ 1,5 à 1,7:1 | **décoratif uniquement** (jamais un contour porteur de sens) |
Politique de marge : texte courant ≥ 7:1 ; composants et contours ≥ 3:1 (visé 4,5:1) ; le filet décoratif ne porte aucune information.

## 3. Typographie
Titres : Playfair Display (graisse 600) ; texte : Manrope. Échelle : 14 px (plancher : aides, états) · 16 px (texte, champs) · 18 · 22 · 28 · 36 px ; interligne 1,45 (texte) et 1,2 (titres). Tailles en `rem` (le texte suit les préférences de l'utilisateur). Polices locales WOFF2 (≈ 102 Ko pour les trois fichiers actuellement chargés par le site) ; **Inter** (orpheline) n'est pas reprise.

## 4. Espacements, rayons, élévation, couches
Espacement (base 4 px) : 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64. Rayons : 6 (puces, petits blocs) · 10 (champs, boutons, cartes) · 16 (écrans, feuilles) · pilule. Bordures : 2 px (champs, options), 1 px (filets). Élévation : par surfaces `s0` à `s4` ; ombre unique réservée à la feuille du bas. Couches : colle 10 · tiroir 20 · feuille 30 · toast 40. Mouvement : 0,18 s, supprimé si `prefers-reduced-motion`.
Dette actuelle à résorber (A1) : 17 tailles de police, 14 z-index, ~16 seuils de largeur, 9 rayons littéraux, `--esp-6` non définie.

## 5. Points de rupture (proposition) et justification
Mobile d'abord. Seuils proposés : **768 px** (deux colonnes : fiche, formulaires, tableaux) et **1024 px** (navigation latérale WORKSHOP, grille de 4 produits) ; conteneur maximal **1 240 px** (valeur déjà mesurée dans le dépôt). Justification : les maquettes sont contrôlées aux 10 largeurs 320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920 px et ne nécessitent aucun autre seuil ; le site actuel en compte ~16 (A1). Limite : ce choix n'est justifié que par ces maquettes, non par des données d'audience camerounaises supplémentaires (StatCounter : 74,94 % mobile).

## 6. Cibles, focus, états
Cibles : plancher 44 px (visé), champs et boutons 48 px, écart ≥ 8 px entre cibles adjacentes. Focus : anneau 3 px `#FFE1A0`, écart 2 px, jamais supprimé ; la barre persistante ne doit pas masquer l'élément focalisé (marge de défilement à prévoir). États : repos, survol, focus, actif, désactivé (`aria-disabled`, lisible), erreur (bordure 3 px + « Erreur : » + message), chargement (squelette, `aria-busy`), vide, consultation seule, accès refusé. Les six axes d'état du moteur (réservation, commande, livraison, encaissement, commission, retrait d'argent) sont **affichés séparément** ; chaque statut = couleur + mot (+ symbole).

## 7. Catalogue des composants et correspondance Django (propositions : aucun gabarit n'est créé ici)
| Composant (classe) | États | Existant à réutiliser | À créer/adapter en phase E |
|---|---|---|---|
| Bouton (`.btn`, `.sec`, `.tert`, `.off`, `.accent`) : `<button>` pour agir, `<a>` pour naviguer ou contacter | repos, survol, focus, désactivé | classes `.btn` du site | harmoniser les variantes |
| Champ (`.champ`) + option (`.option`) + stepper | repos, focus, erreur | `storefront/achat/_champ.html` | ajouter `aria-describedby`/`aria-invalid` uniformes ; stepper natif (boutons + sortie) |
| Photo provisoire (`.img`) | — | `_carte.html` (visuel provisoire) | libellé « Visuel provisoire » obligatoire tant que pas de photo |
| Carte produit | repos, survol | `.carte-produit` | un seul composant (doublons relevés en A1) |
| Badge d'état (`.badge`) | 6 axes × états | — | partiel `_badge_etat` avec mapping états internes → libellés publics |
| Alerte (`.alerte`, `role=alert/status`) | critique, ok, info | `.toast`, messages | un seul message assertif à la fois |
| Frise d'avancement (`ol.frise`, `aria-current=step`) | étape courante | `.carte-statut` | liste ordonnée |
| Formulaire de réservation (variantes A, B, C) | erreurs, envoi, ville hors liste, stock, plafond, hors horaires | `_fiche.html` (point d'ancrage, l.24-27) | partiel `reservations/_formulaire.html` (application dédiée, phase E) |
| Feuille du bas (`.feuille`, `role=dialog`, `aria-modal`) | ouverte, fermée | — | gestion du focus, Échap, retour du focus |
| Barre persistante (`.barre-persistante`) | visible | `.barre-achat` | marge de défilement (WCAG 2.4.11) |
| Navigation basse par rôle (`.menu-bas`), tiroir des 7 rubriques (`.tiroir`) | courant, alerte | `workshop/menu.py` | navigation pilotée par permissions |
| Tableau accessible (`table.t`) / cartes | défilement | tableaux existants | `caption`, `scope`, région défilante focalisable |
| Squelette, état vide, erreur, pied de page | — | `.squelette` (doublon) | pied de page rattachant FAQ, À propos, textes légaux |
Aucun composant applicatif n'est modifié ; les noms de partiels sont **indicatifs**.

## 8. Logo : vérification et référence canonique proposée
Constat : le jeu `identite/` (or `#E8B74E`, ivoire `#FFF8EC`, sombre `#24072E`) et le jeu `static/img/` (or `#E6C477`, ivoire `#FAF4FA`, sombre `#24072E`) diffèrent pour 3 des 6 SVG (A1). **Proposition** (décision à valider, aucun fichier de logo modifié) : référence = `static/img/` (couleurs = jetons) ; aligner la version sombre `#24072E` sur le violet impérial `#230D30` (écart minime) ; retirer ou marquer « archive » les SVG divergents de `identite/`. Aucune nouvelle identité.

## 9. Photographies provisoires
Chaque visuel porte l'étiquette « Visuel provisoire — … » avec le monogramme en filigrane, `role=img` et un nom accessible ; **aucun produit, prix ou avis réel n'est représenté** (noms et prix d'exemple). Les vraies photographies sont à fournir ; une direction photographique reste à définir.

## 10. Passage des 49 écrans de la phase B aux 63 écrans de la phase C
Mutualisation : 7 pages + index. B01 → trois formes F-A, F-B1/F-B2, F-C1/F-C2 (comparaison, sans choix) ; B02-B08 conservés ; B09-B15 conservés (B12 refait, B12b ajouté) ; accueils C1-C3 (+ C4) mobile et bureau ; W01-W09, F01-F03, W06 conservés ; nouveaux W10 (attribution manuelle) et W11 (commandes et clients, états séparés) ; E01-E07 ; A00-A08 ; nouveaux : S01-S05 (couleurs/logo, boutons/champs/focus, états, consultation seule/accès refusé, pied de page).

## 11. Limites
Wireframes et maquettes **statiques** : ni performance (LCP, poids) ni conformité globale ne sont affirmées. Les contrastes sont calculés sur les couleurs déclarées. Aucun lecteur d'écran réel, aucun appareil réel, aucun test avec des utilisateurs à ce stade. Les décisions de composants (partiels, application dédiée) relèvent de la phase E.
