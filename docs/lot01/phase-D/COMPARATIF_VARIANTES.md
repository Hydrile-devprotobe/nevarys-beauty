# LOT 01 — Phase D — Comparatif objectif des variantes (aucun choix définitif)

Mesures de laboratoire sur le prototype fictif (Chromium, 4 largeurs mobiles, machine de développement). Elles ne prouvent ni la performance de Django ni l'objectif « moins de 60 s » : aucune mesure humaine n'a eu lieu.

## 1. Accueils C1 à C4
Contenu exact de **C4** : titre « Parfums et soins » ; une liste de trois puces de réassurance (« Réservation gratuite, sans paiement » · « Sans compte » · « Nous vous rappelons pour confirmer ») ; puis directement la grille des produits. C4 = C2 (grille d'abord) + réassurance courte, sans bloc d'étapes ni héros. Intérêt : dire la règle « réserver sans payer » avant le choix, sans repousser les produits sous un bloc d'explication (C3) ni sous un héros (C1).

| Mesure (390×844) | C1 héros | C2 grille | C3 étapes | C4 grille + réassurance |
|---|---|---|---|---|
| Hauteur de page (px) | 931 | 790 | 1030 | 842 |
| Produits visibles sans défiler | 0 | 2 | 0 | 2 |
| Mots à l'écran | 66 | 65 | 96 | 71 |
| Éléments interactifs | 4 | 5 | 6 | 5 |
| Règle « sans paiement » visible sans défiler | oui (texte du héros) | non | oui | oui |
| Poids / requêtes | identiques (177 Ko, 11 requêtes) | | | |

Lecture : C2 et C4 montrent les produits d'emblée ; C4 ajoute la règle de réservation sans coût visible. C3 est la plus explicite mais la plus longue. C1 met en avant un seul produit (utile si une vedette existe). Hypothèse non testée : la réassurance (C3, C4) améliore la compréhension « réservation sans paiement ». À mesurer auprès de clients.

## 2. Formulaires A, B, C (mêmes cinq champs, variante, quantité)
| Mesure | A intégré | B barre + feuille | C écran dédié |
|---|---|---|---|
| Clics ouverture → confirmation (parcours automatisé) | 2 | 3 | 3 |
| Temps machine (ms, sans lecture humaine) | 211–236 | 220–261 | 239–283 |
| Bouton d'action visible sans défiler à 320 / 360 / 390 / 430 px | non / non / non / non | oui (barre fixe 73 px) | non / oui / oui / oui |
| Défilements nécessaires (320 → 430) | 2 → 1 | défilement interne de la feuille | 2 → 1 |
| Cible du bouton | 48 px | 48 px | 48 px |
| Risques constatés | formulaire loin du haut de page (1er champ à ~800–880 px) | piège de focus, inertie, défilement interne à gérer (testés) ; masque 73 px de la page | perte de contexte produit, bouton retour |
| Tests automatisés | verts | verts (Échap, focus restitué, inertie, saisies conservées) | verts |

Lecture : B garde l'action toujours atteignable, mais ajoute une couche modale (complexité d'accessibilité, désormais testée). A est la plus simple et la plus courte en clics mais le formulaire est sous la ligne de flottaison. C isole la tâche. Aucune de ces différences n'est prouvée sur des humains.

## 3. Recommandation motivée (non décisionnelle)
À tester en priorité avec de vrais participants : **C4 + B** et **C2 + A** comme paire de contrôle, puis C3 pour la compréhension. Motif : C4 combine visibilité produit et règle « sans paiement » ; B garantit l'accès à l'action sur petits écrans, A est la référence la plus simple. Le choix définitif revient au propriétaire après tests humains (protocole : PROTOCOLE_TESTS_HUMAINS.md).
