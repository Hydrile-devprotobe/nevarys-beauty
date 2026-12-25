# P03 V02 — C08 Fidélité graphique et ergonomie

Environnement : conteneur local, PostgreSQL 17, Chromium sans affichage, données **fictives**, base neuve par mesure.
Aucun appareil réel, aucun lecteur d'écran, aucun essai humain.

## 1. Zones contractuelles : les sept écarts de la V01 venaient du protocole

La V01 relevait 316/323 (W02 8/14, W08 18/19). Mêmes données, même outil de capture, même algorithme, trois codes :

| Code | Préparation de la V01 | Préparation complète | SSIM moyen | ΔE00 moyen |
|------|-----------------------|----------------------|------------|------------|
| 06f00b3 (partie 02) | 316/323 | **323/323** | 0,4486 | 15,08 |
| a4a7df7 (partie 03 V01) | 316/323 | **323/323** | 0,4487 | 15,08 |
| candidat V02 | 316/323 | **323/323** | 0,4487 | 15,08 |

**Cause** : la préparation de la V01 n'exécutait pas `scripts/e02/visuel/donnees_workshop.py`. Sans lui, le compte
Direction n'a aucun code de secours : un bandeau « Il vous reste 0 codes de secours » apparaît en tête du tableau de bord
et pousse W02 vers le bas ; la liste de W08 est différente. Le code n'était pas en cause (les trois codes donnent le même
résultat), et les références, le seuil (IoU ≥ 0,5), l'algorithme et la capture sont inchangés, sans aucun masque.

**Correction** : `scripts/e02/visuel/zones.sh` enchaîne base neuve, données dans l'ordre complet, captures, mesure, et
sort en erreur sous 323/323.

**Errata (C09)** : en C08, la mesure avait été lancée à la main ; la première exécution de bout en bout de `zones.sh` a
échoué (NumPy absent de l'environnement du projet). Le script désigne désormais l'interpréteur d'images (`PY_IMAGES`) et
refuse de démarrer sans NumPy ni Pillow.

**Ce que 323/323 ne veut pas dire** : chaque zone est à sa place (recouvrement ≥ 0,5), pas identique au pixel. SSIM et
ΔE00 sont des mesures distinctes, basses en partie parce que les données et les visuels diffèrent des maquettes.

24 planches maquette / V01 / V02, sans recadrage ni retouche : dans l'archive de livraison (`captures/maquettes/`), avec leurs
empreintes. Mesures par zone : `preuves/c08_zones_mesures.csv`.

## 2. AFFILIER A03 à 200 %

Le signalement de la V01 (« deux boutons de partage rognés ») est un **faux positif du détecteur** : les libellés sont
placés par conception sous les boutons ronds, ils dépassent leur cadre tout en restant entièrement visibles.

Un **défaut réel** se trouvait au même endroit : à texte 200 %, l'image décorative (dimensionnée sur la hauteur du
panneau) passait sous les libellés. Contraste jusqu'à 1,02:1 ; 10 libellés sur 36 sous 4,5:1.

Correction (`static/css/na.css`) : l'image cède la place au texte agrandi, intacte à la taille normale ; halo discret
sous les libellés. Après : **36/36 libellés ≥ 4,5:1** (plus faible 4,67:1), cibles 44 × 44 px, clic sur le libellé, ordre
de focus Copier → WhatsApp → Code QR, à 320, 390, 640, 1280 et 1672 px. Preuves : `preuves/c08_a03_*`.

## 3. Contrôles rejoués sur le candidat

| Contrôle | Portée | Résultat |
|----------|--------|----------|
| `controle_page.js` (axe-core 4.10.3, débordement, espacement, cibles 24 px, focus) | 24 écrans × 6 largeurs | **144/144** |
| `zoom.js` | 24 écrans, texte 200 % (390, 1280) et zoom 200 % | 72 mesures, 3 signalées : les libellés A03 (faux positif, § 2) |
| `grands_nombres.js` | montants longs et compteurs, 320 à 1672 px | 231 indicateurs, 0 débordement |
| `etats.js` | vides, erreurs, chargement, confirmation, 2 thèmes | 48 relevés, 0 à revoir |
| `cibles.js` | actions principales au toucher | 243 sondées, 0 sous 44 px |
| `gestes.js` | gestes rapides, dernier état, thèmes | 0 perte |
| `barres.js` / `tables.js` | barres fixes ; tableaux empilés | 0 recouvrement ; 158 pages, 0 constat |

Preuves : `preuves/c08_controle_page_144.txt`, `preuves/c08_controles.txt`, `preuves/c08_zones_trois_codes.txt`.
Les deux toasts mobiles relèvent de la recette mobile, rejouée sur le commit final (C09).

## 4. Limites

Contrôles automatiques seulement : ni lecteur d'écran, ni appareil physique, ni utilisateur. Aucun point lié à un essai
humain n'est revendiqué. Gestes, mouvement, mouvement réduit et thèmes sont rejoués sur le commit final (C09).
