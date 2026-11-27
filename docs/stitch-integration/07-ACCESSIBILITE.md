# Accessibilité (WCAG 2.2 AA)

## Contrastes mesurés (formule WCAG, couleurs composées sur le fond réel)

| Couple | Ratio | Exigence | Statut |
|---|---|---|---|
| Texte principal `#FAF4FA` / fond `#18101E` | 17,13 | 4,5 | VALIDÉ |
| Texte secondaire `#D0C5B4` / fond | 10,89 | 4,5 | VALIDÉ |
| Mauve `#B89EB8` / fond | 7,62 | 4,5 | VALIDÉ |
| Mauve / carte produit vitrée | 7,44 | 4,5 | VALIDÉ |
| Or `#E6C477` / fond | 11,07 | 4,5 | VALIDÉ |
| Or clair `#FFE1A0` (prix, liens) / carte | 14,26 | 4,5 | VALIDÉ |
| Texte prune `#230D30` / bouton or | 10,69 | 4,5 | VALIDÉ |
| Texte prune / or au survol `#F0D38E` | 12,30 | 4,5 | VALIDÉ |
| Or / prune `#430B38` (en-têtes de tableau, bandeaux) | 9,32 | 4,5 | VALIDÉ |
| Blanc / pastille panier `#C4008C` | 5,64 | 4,5 | VALIDÉ (corrigé : 4,31 avec `#E500A4`) |
| Succès `#6FDC9C` / fond succès | 8,90 | 4,5 | VALIDÉ |
| Attente `#F2C94C` / fond attente | 8,71 | 4,5 | VALIDÉ |
| Erreur `#FF8A8A` / fond erreur | 6,77 | 4,5 | VALIDÉ |
| Vérification `#FFAFD7` / fond | 9,67 | 4,5 | VALIDÉ |
| MTN `#FFCC00` / nocturne | 12,83 | 4,5 | VALIDÉ |
| Orange `#FF7900` / nocturne | 7,38 | 4,5 | VALIDÉ |
| Orange / bandeau impérial | 6,82 | 4,5 | VALIDÉ |
| Texte sur marque MTN `#1B1300` | 12,19 | 4,5 | VALIDÉ |
| Texte sur marque Orange `#1A0A00` | 7,35 | 4,5 | VALIDÉ |
| Bouton désactivé `#B89EB8` / `#302636` | 5,92 | — (inactif) | VALIDÉ |
| Texte indicatif des champs / champ | 7,91 | 4,5 | VALIDÉ |
| Contour de champ `#999080` / fond | 5,88 | 3 (non textuel) | VALIDÉ |
| Bandeau d'environnement prune / or | 10,69 | 4,5 | VALIDÉ |
| Blanc / bouton danger `#B3261E` | 6,54 | 4,5 | VALIDÉ |

Mode « contraste renforcé » (`prefers-contrast: more`) : bordures or à 45 %, texte secondaire éclairci. Couleurs forcées (Windows) : contours système conservés.

## Autres critères

| Critère | Vérification | Statut |
|---|---|---|
| 1.4.10 Reflow à 320 px | Audit : 0 débordement horizontal sur 54 pages × 21 formats ; parcours « texte agrandi 200 % à 320 px » sur 6 pages | VALIDÉ |
| 1.4.12 Espacement du texte | Parcours « Espacement WCAG 1.4.12 à 320 px » sur 5 pages | VALIDÉ |
| 2.4.7 / 2.4.11 Focus visible et non masqué | Anneau or 2 px sur fond 3 px (`--focus`) ; en-têtes collants : `scroll-padding` conservé | VALIDÉ (automatisé + visuel) |
| 2.5.8 Taille des cibles | Audit : 0 cible < 24 px ; boutons et champs ≥ 44–48 px ; mobile ≥ 48 px | VALIDÉ |
| 2.3.3 / mouvement réduit | Entrées et révélations sous `prefers-reduced-motion: no-preference` ; règle globale `reduce` ; mobile `AccessibilityInfo` | VALIDÉ (code + captures en `reduce`) |
| 1.3.1 Structure | Titres hiérarchisés (h1 unique par page, h2 de section), listes `ul` pour cartes et tuiles, `role="search"` sur les recherches, `aria-labelledby` sur les sections | VALIDÉ (revue des gabarits) |
| 4.1.2 Nom et rôle | « Ajouter » des cartes : nom complet « Ajouter <produit> au panier » (texte masqué) ; « Choisir un format » doublon retiré de l'ordre de tabulation (`tabindex="-1"`, `aria-hidden`) ; bouton d'aperçu `aria-disabled` | VALIDÉ |
| 2.1.1 Clavier | Parcours « premier arrêt = Aller au contenu », menus Échap + retour du focus | VALIDÉ |
| 1.4.1 Couleur seule | Opérateurs : libellé texte + marque « MTN » / « OM » + couleur ; statuts : icône + texte | VALIDÉ |
| Lecteurs d'écran réels (NVDA, VoiceOver, TalkBack) | Non exécutés dans cet environnement | NON TESTÉ |
| Zoom navigateur 400 % | Couvert indirectement par l'audit à 320 px CSS ; non exécuté en zoom réel | NON TESTÉ |

Signalements résiduels de l'audit (non bloquants) : texte « coupé » détecté sur `span.w-env-detail` et sur le libellé de thème de l'administration Django : ce sont des textes **visuellement masqués pour les lecteurs d'écran** (faux positif). Cibles de 24 à 44 px : liens dans une phrase (exception WCAG) et administration Django.
