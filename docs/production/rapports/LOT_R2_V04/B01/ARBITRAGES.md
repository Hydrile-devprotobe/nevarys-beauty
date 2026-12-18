# B01 — arbitrages demandés au propriétaire (non préapprouvés)

Aucune option ci-dessous n'est appliquée au-delà de ce qui est écrit dans « État actuel ». Réponse attendue avec la validation de B01.

| # | Sujet | État actuel (honnête) | Options | Impact |
|---|---|---|---|---|
| A1 | **Visuels décoratifs** (portrait, buste de verre, couronne : 3 découpes sans texte des PNG aplatis) | utilisés localement, jamais publiés ; droits non confirmés | (a) fournir les médias sources ; (b) confirmer les droits des découpes ; (c) les retirer | publication impossible tant que non tranché |
| A2 | **Scène du hero** (arche de verre, socles, cristaux, flacons NÉVARYS) | reconstituée en CSS sans produit ni texte ; quand une collection ou une campagne est en cours, son visuel réel la remplace | (a) fournir la scène source ; (b) accepter la scène CSS ; (c) n'afficher que le visuel réel | fidélité visuelle de la zone la plus visible |
| A3 | **« Page 1 sur 50 »** | pilule conservée, libellé « Toute la boutique », flèche suivante = lien vers /boutique/, flèche précédente inactive | (a) autoriser une pagination serveur ; (b) garder ainsi ; (c) retirer la pilule | changement fonctionnel si (a) |
| A4 | **Puces « Soins, Maquillage, Cheveux, Éditions limitées »** | le catalogue réel n'a pas ces catégories : seules les catégories réelles sont rendues (jusqu'à 5) ; deux emplacements de la maquette restent vides | (a) créer ces catégories côté métier ; (b) garder ainsi | décision métier, pas de donnée inventée |
| A5 | **Produits, noms, prix, formats de la maquette** | remplacés par les 10 produits réels de la sélection ; formats « n formats » et « Dès » conservés | confirmer | aucune photo fictive présentée comme produit vendu |
| A6 | **Cartes de collection** (« Élixirs », « Soin Prestige » et leurs textes) | deux premières catégories réelles ; description = nombre réel d'articles ; visuel = premier média réel de la catégorie | (a) fournir des textes éditoriaux validés ; (b) garder ainsi | texte de la maquette non repris |
| A7 | **Concierge** | service assistant non configuré : bandeau conservé, bouton non cliquable étiqueté « indisponible » (BLOQUÉ SERVICE) | activer le service (hors périmètre) | aucun bouton trompeur |
| A8 | **Polices** | Playfair Display (hero, titres de cartes), Cormorant Garamond (libellés), Manrope (interface) : identification ESTIMÉE par mesure et inspection | fournir la liste des polices de la maquette | écarts de largeur de texte |
| A9 | **Icônes** | pictogrammes SVG redessinés au trait (puces, loupe, cœur, sac) : approximations | fournir les icônes sources | écart perceptible à 400 % |
| A10 | **Largeurs au-delà de 1055 px** | la composition de 1055 px est centrée ; aucune maquette large n'existe | fournir une déclinaison ou accepter | 1440 et 1920 px |
| A11 | **Mobile et tablette** | adaptation fonctionnelle (hero empilé, grille 2 puis 1 colonne, navigation en seconde ligne) | fournir des maquettes ou valider | 320, 390, 768, 1024 px |
| A12 | **Interactions non visibles dans le PNG** | survol, appui, focus, chargement : voir la spécification minimale ci-dessous | valider ou corriger | durées et trajectoires non déductibles d'une image |
| A13 | **Éléments absents du PNG, conservés** | bandeau d'environnement, annonce promotionnelle, vedette de campagne, légende de campagne, pied de page complet (identité d'entreprise, liens légaux, paiements) | confirmer leur place | fonctions existantes conservées |
| A14 | **Performance** | LCP de laboratoire 7,8 s (R2 : 7,2 s ; LOT 08 : 6,2 s) : régression de 8,6 % vs R2 non résorbée | autoriser une optimisation plus large (CSS historique de 105 Ko encore chargé) | terrain non mesuré |

## Spécification minimale des états non visibles (à valider)
- Survol et focus des boutons, puces et liens : éclaircissement léger (≈ +8 % de luminosité), contour de focus 2 px / décalage 3 px, transition 160 ms ; aucune translation ni échelle.
- Appui : retour à la luminosité de base, sans rebond.
- Réduction de mouvement : transitions supprimées (déjà appliqué à toute la couche).
- Chargement des images : fond uni de la carte, sans squelette animé.
