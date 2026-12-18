# LOT R2 V03 — écarts résiduels et arbitrages demandés au propriétaire

Aucune de ces différences n'est validée. Elles sont soumises à la validation comparative interface par interface du
propriétaire (prompt V03 §08, §12). Mesures brutes : `docs/production/rapports/LOT_R2_V03/FIDELITE_V03.csv`.

## 1. État de composition (honnête)

| Catégorie | Interfaces | Constat |
|---|---|---|
| Recomposées d'après la maquette | B01, B02, W01, W02 | Structure, composants, typographies (Cormorant Garamond / Manrope locales), fonds et découpes décoratives reconstruits. Écart résiduel élevé (voir §2). |
| Superpositions réelles reconstruites | B07, B08, B09, B10 | Vraies fonctions (recherche, filtres serveur, aperçu, panier avec CSRF) ouvertes en `<dialog>` ; habillage partiel. |
| Coque V03 + contenu historique | B03–B06, A01–A06, W03–W08 | La coque (en-tête, navigation, fonds, pied, barre basse) est neuve ; le contenu de la page est le gabarit fonctionnel historique, non recomposé d'après la maquette. **La composition de ces maquettes n'est pas reproduite.** |

La suppression de l'ancien design est partielle : `nevarys-r2.css`, `r2.js` et le paramètre `couche_r2` sont supprimés ;
les coques Beauty, Affiliation, Workshop et Connexion sont réécrites. `static/css/nevarys.css` (primitives de contenu :
boutons, champs, tableaux, avis, panneaux) est **conservé** car les gabarits non recomposés en dépendent ; il est re-teinté
par les jetons des nouvelles coques. Sa suppression exige la recomposition des pages concernées.

## 2. Mesures (laboratoire, comparaison native à la taille de la maquette, bandeaux d'environnement masqués)

SSIM moyen 0,30 à 0,53 ; ΔE76 moyen 19 à 36 sur les 24 interfaces. Les seuils de travail du prompt (±2 px sur ancres,
ΔE00 ≤ 3 sur aplats) ne sont **pas atteints** : le ΔE implémenté est ΔE76 (et non ΔE00), les photos de produits réels
diffèrent des produits fictifs de la maquette, et les pages « coque + contenu historique » diffèrent par composition.

## 3. Écarts de contenu à arbitrer (aucune donnée fabriquée)

1. **Sept rubriques WORKSHOP** : la navigation conserve les sept rubriques réelles (Accueil, Produits et stocks,
   Commandes et clients, Finance, Affiliés, Équipe, Paramètres) ; la maquette W02 en nomme sept autres (Command Center,
   Catalogue Produits, Stocks & Inventaire, Commandes & SAV, Studio Créatif, Finances, Administration). Renommer ou
   regrouper change le métier : décision requise.
2. **Composants de maquette sans service réel** : graphiques de performance, répartition des ventes, niveau d'affilié,
   points d'étapes, notes et nombre d'avis, badges (« Best-seller »…), compteurs de favoris/notifications : non
   affichés ou affichés « Indisponible » ; aucun chiffre, avis, score ni commission inventés.
3. **Pagination de la boutique** : le catalogue réel est servi en une page (42 articles au lieu de « 10 sur 124 ») ;
   ajouter une pagination serveur est un changement fonctionnel non fait.
4. **Navigation du haut Beauty** : la maquette B01 montre une barre pilule ; les liens secondaires (suivi, coffrets, Box,
   aide, légal, cookies, affiliation, application) sont dans le pied de page complet.
5. **Barre basse** : flottante (sticky) sur Boutique, Collection et Assistant ; dans le flux sur les pages à formulaire
   (un contrôle navigateur a montré qu'elle masquait des boutons d'envoi).
6. **Imagerie décorative** : 11 découpes sans texte extraites des PNG aplatis (aucun média source fourni) ; droits à
   confirmer (`REGISTRE_ASSETS.csv`). Aucune photo de produit de la maquette n'est utilisée.
7. **Chrome de fenêtre de W01** (boutons réduire/agrandir/fermer) et barre d'état (« Système nominal », « Dernière
   activité ») : non reproduits (états inventés / contrôles non fonctionnels).
8. **« Mon espace Prestige » (A05)** : aucune page réelle correspondante.
9. **Mobile / tablette** : aucune maquette fournie ; adaptation fonctionnelle à 320, 390, 768, 1024 px à valider.
10. **Prévisualisation de campagne WORKSHOP** (`storefront/_ouverture_campagne.html`) : gabarit conservé car utilisé par
    `workshop/campagnes.py` ; son habillage historique n'est pas dans la nouvelle coque.

## 4. Performance et accessibilité (V03 contre R2 contre LOT 08, profil laboratoire sévère, 5 répétitions)

| Page | LOT 08 LCP méd (ms) | R2 | V03 | V03 Ko |
|---|---|---|---|---|
| B01 | 6220 | 7168 | **9580** | 613 |
| B02 | 8496 | 9456 | 7124 | 354 |
| B03 | 4848 | 5780 | 5776 | 460 |
| A01 | 4248 | 5224 | 5232 | 284 |
| W01 | 5180 | 5836 | 5400 | 211 |
| W02 | 5600 | 5164 | 4452 | 276 |

CLS max 0,0005 (B01) et 0 ailleurs. **B01 régresse** (+34 % vs R2) : poids des découpes décoratives et des polices
Cormorant non préchargées ; non optimisé. INP proxy : superpositions 313–385 ms (inclut l'attente réseau du panier).
Terrain NON mesuré. Budget CSS + JS ajouté : 16 Kio gzip (plafond 35 Kio).

axe-core (WCAG 2.0 à 2.2 A/AA) : 48 analyses (24 interfaces × 2 largeurs, superpositions comprises) ; **3 violations
`target-size`** (B02 et B07 à 1440 px : bouton panier recouvert par la barre flottante au moment de la mesure ; B06 à
390 px : un lien d'action). Superpositions : focus initial, Échap, restitution du focus, arrière-plan inerte : conformes.
Parcours navigateur de la CI (réservation, 6 largeurs, WORKSHOP) : 0 violation, 0 débordement.
Contrastes mesurés : 4652 zones, 4 sous le seuil, toutes attribuées à des artefacts de mesure (titre en dégradé non
mesurable ; liens de groupes de menu repliés). Débordement horizontal : 0 px sur 144 captures (24 × 6 largeurs).
Cibles < 44 px (objectif projet) : nombreuses sur B02/B03/W02/W03 (liste dans les mesures brutes).
**NON RÉALISÉ** : lecteur d'écran, iOS, Android, Firefox, Safari (non disponibles).

## 5. Décisions demandées
- Valider ou refuser chaque interface (24 comparatifs) ; autoriser la recomposition des 16 interfaces « coque + contenu
  historique » (lot suivant) ou accepter cet état.
- Arbitrer les 10 écarts du §3, dont le nom des sept rubriques WORKSHOP.
- Confirmer les droits des 11 découpes décoratives ou fournir les médias sources.
