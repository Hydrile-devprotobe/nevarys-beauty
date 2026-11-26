# Rapport final

## A. Résumé exécutif

**État initial.** Les pages web ne débordaient pas, mais plusieurs défauts gênaient l'usage sur mobile, tablette et en paysage :
- un total de panier tronqué ;
- un en-tête WORKSHOP occupant un tiers de l'écran ;
- une navigation cachée en défilement ;
- des tableaux à défiler horizontalement ;
- environ 1 700 petites cibles tactiles ;
- l'encoche ignorée ;
- des polices insensibles à la préférence de taille ;
- une application bloquée en portrait sur une colonne de 540 pt.

**Corrections.** Design system consolidé (jetons, `rem`, zones sûres, *container queries*), menus mobiles accessibles sur BEAUTY et WORKSHOP, tableaux en cartes, paysage et très grands écrans, administration Django, application adaptative.

**État final vérifié.**
- **Audit** : 1 134 mesures sans débordement, sans cible < 24 px, sans chevauchement.
- **Parcours** : 43 sur 43.
- **Tests** : 202 Django et 9 mobiles réussis.
- **Fonctionnalités et sécurité** : aucune supprimée ni modifiée.

## B. Indicateurs

| Indicateur | Valeur |
|---|---|
| Interfaces auditées | 54 pages web (BEAUTY 22 dont 3 statiques, WORKSHOP 32 dont 3 d'administration) + 6 écrans d'application |
| Interfaces corrigées | les 54 pages reçoivent le socle (menus, zones sûres, `rem`, paysage, grands écrans, cibles tactiles) ; corrections ciblées sur 14 d'entre elles (panier et commande, boutique et ses filtres, 8 écrans WORKSHOP à tableaux, 3 d'administration) ; 6 écrans d'application |
| Composants adaptés | en-têtes et menus (2), barre d'achat, filtres, grille produits, 11 tableaux, onglets, puces, cases, administration, coquille, grille, fiche, clavier et onglets de l'application |
| Fichiers modifiés / créés | 15 modifiés, 12 créés (hors documentation et captures) |
| Viewports testés | 21 (web) ; 6 (application, émulation web) |
| Tests | réussis : 1 134 mesures, 43 parcours, 202 Django, 9 mobiles ; échoués : 0 ; non exécutés : appareils physiques, WebKit, Gecko, lecteurs d'écran, CI distante |
| Problèmes résiduels | voir D et 14-POINTS-OUVERTS.md |

## C. Matrice par interface

Statuts : VALIDÉ (mesuré), PARTIEL (émulation seulement ou réserve), NON TESTÉ, N/A.

| Interface | Smartphone | Tablette | Bureau | Grand écran | Portrait | Paysage | Accessibilité | Non-régression |
|---|---|---|---|---|---|---|---|---|
| BEAUTY accueil, collection | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| BEAUTY boutique, filtres | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| BEAUTY fiche produit | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| BEAUTY panier, commande, paiement simulé, retour | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| BEAUTY suivi, SAV, aide, 404 | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| Page APK, maintenance, indisponibilité | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | PARTIEL | VALIDÉ |
| WORKSHOP connexion, MFA | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| WORKSHOP tableau de bord, menu | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| WORKSHOP catalogue, collections, médias, campagnes | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| WORKSHOP stock, commandes, rapprochement, SAV | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ |
| Administration Django | PARTIEL | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | VALIDÉ | PARTIEL | VALIDÉ |
| Application (tous écrans) | PARTIEL | PARTIEL | PARTIEL | N/A | PARTIEL | PARTIEL | PARTIEL | VALIDÉ |

« VALIDÉ » signifie : vérifié automatiquement dans Chromium avec émulation du viewport et du tactile. La validation sur appareils et navigateurs réels reste à faire (colonne implicite « appareils réels » : NON TESTÉ partout).

## D. Risques résiduels

| Risque | Conséquence | Criticité | Action |
|---|---|---|---|
| Comportement différent sur Safari/WebKit (barres dynamiques, clavier, encoche) | gêne d'affichage sur iPhone | Moyenne | recette manuelle iPhone avant production |
| Navigateurs intégrés aux réseaux sociaux | lien partagé mal rendu | Moyenne | test depuis WhatsApp |
| Application native non revérifiée | écart entre rendu web et natif | Moyenne | relancer le build Android et tester l'APK |
| Performance réelle inconnue sur réseau lent | lenteur ressentie | Moyenne | Lighthouse puis mesures réelles |
| Administration Django sur téléphone | tableaux à faire défiler | Faible | usage sur ordinateur |

## E. Préparation à la recette

La version est **prête à être déployée en recette** : tests réussis, aucune migration, aucune dépendance, aucune modification de configuration de déploiement. **Rien n'a été déployé.** Le déploiement sur la VM GCP de recette, puis la recette manuelle sur appareils (14-POINTS-OUVERTS.md), restent soumis à votre autorisation. Retour arrière : le script de déploiement conserve l'image précédente (`retour-arriere.sh`).
