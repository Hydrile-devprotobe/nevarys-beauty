# WORKSHOP — adaptations

| Zone | Avant | Après | Captures |
|---|---|---|---|
| Navigation < 900 px | bande sombre de ~120 px collante + barre défilante horizontale (10 entrées sur 12 hors champ) | barre compacte de 60 px (logo, environnement, bouton Menu) ; menu vertical avec toutes les sections autorisées ; se referme à chaque page | `captures/workshop/ws-tableau_360x640_avant/apres.jpg`, `menu-mobile_360x740_apres.jpg` |
| Navigation ≥ 900 px | barre latérale | inchangée (`100dvh`, défilement interne si l'écran est bas) | `ws-tableau_1440x900_apres.jpg` |
| Tableaux | cartes seulement sous 720 px ; 5 tableaux jamais empilés ; défilement horizontal jusqu'à 1 440 px | tous les tableaux en cartes selon la place **réelle** (container query ≤ 820 px), libellés de colonnes visibles, rôles ARIA conservés ; noms et listes de SKU qui passent à la ligne | `ws-catalogue_768x1024_avant/apres.jpg`, `ws-commande_360x640_avant/apres.jpg`, `ws-catalogue_1024x768_apres.jpg` |
| Formulaires de saisie en tableau (variantes, collection, inspection SAV) | défilement horizontal | cartes avec libellé par champ ; champs pleine largeur | |
| Onglets (statuts) | défilement horizontal | passage à la ligne | |
| Cibles tactiles | liens de tableau de 17 px, champs de 40 px, cases de 42 px | 44 px sur pointeur grossier, sans changer l'affichage à la souris | |
| Administration Django | filtres chevauchant la liste entre 768 et 1 024 px ; 45 cibles < 24 px | filtres sous la liste sur tablette ; icônes de tri ≥ 24 px ; liens ≥ 44 px au doigt (`templates/admin/base_site.html`, copie conforme + feuille dédiée) | |

## Données et sécurité préservées

Aucune colonne ni donnée n'a été retirée. Les permissions, le second facteur, les sessions et le CSRF ne sont pas modifiés. Le menu mobile n'affiche que les sections déjà autorisées par le serveur.
