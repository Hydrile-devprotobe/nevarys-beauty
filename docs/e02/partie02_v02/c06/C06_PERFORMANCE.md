# E02 PARTIE 02 V02 — C06 : budgets, performance et garde-fou

Code mesuré : `c866cdf`. Laboratoire local (profil `nevarys.settings.perf`, Chromium, données fictives). Aucune mesure
sur appareil réel ni de terrain : LCP p75 et INP réels sont **NON TESTÉS**.

## 1. Résultat

**MESURÉ : 24/24 écrans dans tous les budgets, sans aucune tolérance**, sur les deux thèmes (Imperial Nocturne et thème
cible) et dans les cinq modes, soit dix séries sorties à 0. Plafonds inchangés : CSS 35 Ko, JS 40 Ko, polices 60 Ko,
premier rendu 300 Ko ; laboratoire : LCP ≤ 4 s, CLS ≤ 0,1, TBT ≤ 200 ms. Définition du poids inchangée (V01) : les
images différées ne comptent pas dans le premier rendu. V01 : 14/24.

| Mode | Conditions | Passages | Pire médiane | Pire passage |
|---|---|---|---|---|
| poids | à froid, taille de la maquette | 1 | CSS 34,5 (W08) · JS 18,7 (B10) · polices 59,9 (B01) · premier rendu 153,1 Ko (B01) | — |
| réseau lent | 390×844, 400 ms, 50 Ko/s, processeur ×4 | 3 | LCP 3 584 ms (A01) · CLS 0,031 (A05) | LCP 3 604 ms |
| processeur ×4 | taille de la maquette | 3 | TBT 55 ms (W08) · CLS 0,019 (B03) | TBT 113 ms (A06) |
| cache chaud | 2e visite, réseau lent, ×4 | 3 | LCP 852 ms (B03) · CLS 0,020 (A06) | LCP 1 120 ms (W05) |
| sans cache | idem, cache désactivé | 3 | LCP 3 580 ms (A01) · CLS 0,031 (A05) | LCP 3 992 ms (B09), voir §5 |

V01 sous processeur ×4 : TBT 0. V02 reste sous le plafond mais n'est plus à zéro (pire médiane 55 ms).

## 2. Les 24 écrans (thème Imperial Nocturne, Ko)

Le détail des deux thèmes (médianes et pires valeurs) est dans `budgets_24.csv`, les passages bruts dans `brut/`.

| Écran | CSS V01 → V02 | JS | Polices V01 → V02 | Premier rendu V01 → V02 | Images | Requêtes | Tout transféré | LCP réseau lent |
|---|---|---|---|---|---|---|---|---|
| B01 | 33,4 → 33,3 | 18,7 | 170,8 → 59,9 | 263,5 → 153,1 | 31,8 | 32 | 459,3 | 2624 ms |
| B02 | 33,4 → 33,3 | 18,7 | 63,2 → 25,7 | 148,9 → 111,9 | 24,1 | 30 | 402,2 | 2644 ms |
| B03 | 33,4 → 33,3 | 18,7 | 63,2 → 25,7 | 153,6 → 116,7 | 29,3 | 30 | 369,9 | 3052 ms |
| B04 | 32,8 → 32,7 | 18,7 | 63,2 → 25,8 | 145,9 → 109 | 22,8 | 21 | 146,9 | 2244 ms |
| B05 | 32,8 → 32,7 | 18,7 | 63,2 → 29 | 144,1 → 110,2 | 21,1 | 24 | 172,4 | 2280 ms |
| B06 | 32,8 → 32,7 | 18,7 | 63,2 → 25,7 | 141,1 → 104 | 19,3 | 19 | 113,7 | 2192 ms |
| B07 | 33,4 → 33,3 | 18,7 | 63,2 → 25,7 | 149,1 → 112 | 24,1 | 28 | 500,9 | 2636 ms |
| B08 | 33,4 → 33,3 | 18,7 | 63,2 → 25,8 | 148,9 → 112 | 24,1 | 30 | 402,3 | 2644 ms |
| B09 | 33,4 → 33,3 | 18,7 | 63,2 → 25,8 | 148,9 → 112 | 24,1 | 30 | 641,5 | 2644 ms |
| B10 | 33,4 → 33,3 | 18,7 | 63,2 → 25,8 | 149,1 → 112,2 | 24,1 | 30 | 433,1 | 2636 ms |
| A01 | 28,4 → 28 | 8 | 48,1 → 48,2 | 141,6 → 140,8 | 49,7 | 20 | 145,1 | 3524 ms |
| A02 | 29,3 → 29 | 8 | 48,1 → 48,1 | 121,8 → 120,9 | 28,2 | 17 | 125,1 | 1916 ms |
| A03 | 29,3 → 29 | 9,3 | 48,1 → 48,2 | 147,4 → 147,4 | 47,1 | 26 | 223,9 | 1912 ms |
| A04 | 29,3 → 29 | 8 | 48,1 → 48,1 | 126,3 → 126 | 33,4 | 19 | 129,5 | 1936 ms |
| A05 | 29,3 → 29 | 8 | 48,1 → 48,1 | 129,9 → 132,5 | 39,8 | 19 | 136,7 | 1976 ms |
| A06 | 34,2 → 33,8 | 10,2 | 48,2 → 48,1 | 140,3 → 140 | 36,9 | 21 | 143,6 | 2188 ms |
| W01 | 23,2 → 22,7 | 8 | 48,2 → 48,1 | 127,5 → 127 | 41,5 | 14 | 130,4 | 3352 ms |
| W02 | 33,7 → 33,3 | 10,2 | 48,1 → 48,2 | 139,4 → 139 | 34,7 | 21 | 163,2 | 2800 ms |
| W03 | 34,7 → 34,3 | 10,2 | 48,2 → 48,2 | 137,3 → 137 | 31,5 | 25 | 590,8 | 2812 ms |
| W04 | 33,4 → 33 | 10,2 | 48,1 → 48,2 | 134,6 → 134,3 | 30,2 | 22 | 297,8 | 2652 ms |
| W05 | 34,7 → 34,4 | 10,2 | 48,1 → 48,2 | 132,6 → 132,2 | 28,9 | 20 | 156,4 | 2588 ms |
| W06 | 34,4 → 34 | 10,2 | 48,1 → 48,1 | 133 → 132,8 | 29,2 | 26 | 371,1 | 3232 ms |
| W07 | 34,5 → 34,1 | 10,2 | 48,1 → 48,2 | 140,2 → 140 | 36,1 | 20 | 143,4 | 2596 ms |
| W08 | 34,9 → 34,5 | 10,2 | 48,1 → 48,2 | 131,7 → 131,4 | 26 | 19 | 135 | 2416 ms |

**Surcouches B07–B10** (après l'action) : 112 à 156 Ko en Imperial, 123 à 168 Ko en thème cible.

**Limite de la définition du poids, à connaître** : en comptant les images différées chargées en faisant défiler, neuf
écrans dépassent 300 Ko au total (B01 459, B02 402, B03 370, B07 501, B08 402, B09 641, B10 433, W03 591, W06 360 à 371 Ko).

## 3. Régression trouvée et corrigée

**VÉRIFIÉ, puis CORRIGÉ** (`c866cdf`). Les budgets étaient tenus, mais la comparaison avec V01 sous processeur ×4 a montré
une mise en page plus lente depuis C02 sur WORKSHOP : la face réduite des signes, demandée en cours de rendu par toute
page affichant une adresse électronique, faisait recalculer tout le texte. Les faces réduites de Manrope sont désormais
déclarées par la boutique seule. Test : `core/tests/test_polices.py`. Script du relevé : `scripts/e02/visuel/mise_en_page.js`.

| Mise en page au chargement (ms, médiane de 9, deux séries) | V01 | C02 à C05 | Corrigé |
|---|---|---|---|
| W03 | 107 – 119 | 155 – 181 | 110 – 115 |
| W04 | 83 – 104 | 148 – 181 | 75 – 89 |
| W08 | 111 – 153 | 218 – 251 | 123 – 129 |
| B01 (boutique, non corrigé) | 102 – 111 | — | 117 – 130 |
| B02 | 67 – 82 | — | 115 – 116 |
| B03 | 70 – 77 | — | 110 – 113 |

Reste un coût de 15 à 45 ms sur la boutique : c'est le prix des polices réduites, sans lesquelles elle dépasse 60 Ko
(V01 : jusqu'à 171 Ko). Après correctif : 24 écrans comparés à l'image (écarts ≤ 0,05 % des pixels, données vivantes),
polices WORKSHOP et AFFILIER 48,2 Ko.

**Contrepartie** : la page publique d'affiliation (A01) charge de nouveau le Manrope d'origine. En réseau lent, son LCP
revient à la valeur V01 (3,52 s) alors qu'il était descendu à environ 2,9 – 3,1 s. Son image principale est déjà
préchargée ; retrouver le gain demanderait une feuille de polices propre à cette seule page. Non fait.

## 4. Interactions représentatives (processeur ×4, 3 passages)

Latence recherche 112 – 168 ms, filtres 112 – 160, aperçu rapide 16 – 24, sac 88 – 96, galerie 40, ajout au sac 40 – 72,
menus 40 – 80 ms ; aucun décalage de mise en page. Après 20 ouvertures et fermetures : écouteurs et nœuds constants,
mémoire +60 à 75 Ko. Une tâche longue de 84 à 120 ms subsiste à l'ouverture de l'aperçu rapide et à l'ajout au sac (R-140).
Ces latences de laboratoire **ne sont pas un INP réel**. Données : `interactions.txt`, `interactions.json`.

## 5. Passages lents isolés

Sur les séries en réseau lent, quatre passages (tous au 3e rang) sont bien au-dessus de leur médiane : W06 5 356 ms et W03
2 776 ms avant le correctif ; la page de B02/B08/B09 à 3 992 puis 3 952 ms après (une même page, recopiée sur trois
écrans). Le premier rendu entier est retardé, pas seulement l'image. 54 rejeux (`rejeux.txt`) n'en ont reproduit aucun et
le journal serveur ne montre rien d'anormal : **cause non établie**. Aucun passage n'a été écarté des données.

## 6. Garde-fou permanent

- `core/tests/test_budgets.py` : CSS, JS et HTML compressés des 24 écrans dans les deux thèmes, dans la suite Django (donc
  en CI). Les polices sont gardées par `core/tests/test_polices.py`.
- `scripts/e02/visuel/budgets.js` : mesure navigateur, sortie 1 en cas de dépassement.

**VÉRIFIÉ** : CSS et JS gonflés volontairement dans une copie jetable, les deux contrôles échouent (48 échecs Django ;
`HORS BUDGET : B01 css,js ; W08 css,js`), puis copie supprimée (`garde_fou_rouge.txt`).

## 7. Marges étroites et non fait

- Polices de B01 : 59,9 Ko pour 60 (41 octets de marge au pire, en-têtes du serveur de laboratoire compris). Tout ajout de
  graisse ou de signes sur cet écran dépassera (R-141).
- W08 : CSS 34,5 Ko pour 35.
- Compression et en-têtes de production non mesurés (aucun déploiement) ; le serveur de laboratoire est HTTP/1.1.
- **NON TESTÉ** : appareils réels, navigateurs autres que Chromium, données de terrain.
