# C02 — Typographie (E02 partie 02 V02, 2026-12-24)

Mesures de laboratoire en local, base et comptes fictifs, Chromium sous Linux. Rien n'a été déployé.

## Résultat

| Écrans | Polices avant (Ko) | Après (Ko) | Budget 60 Ko |
|---|---|---|---|
| B01 | 170,8 | 59,9 | respecté, marge d'environ 0,1 Ko |
| B02 à B10 | 63,1 à 63,3 | 25,6 à 29,0 | respecté |
| A01 à A06 | 48,0 à 48,2 | 36,7 à 40,0 | respecté |
| W01 à W08 | 48,0 à 48,2 | 36,7 à 40,0 | respecté |

- 24/24 écrans dans tous les budgets (`poids.txt`) ; référence C01 : 14/24.
- Réseau sévère (`severe.txt`) : LCP médian le plus long 3 524 → 3 268 ms ; CLS maximal 0,031, inchangé.
- Seconde visite (`chaud.txt`) et blocage principal (`tbt.txt`) : 24/24.
- Fidélité (`fidelite.csv`) : 322 zones sur 323, comme avant ; B01 à B10 : 120/120. La zone W01 « aides » relève de C04.
- Mise en texte (`avant_apres.txt`) : aucune coupure de ligne ni page modifiée. Un seul écart, voulu : le titre réservé aux
  lecteurs d'écran de B01, invisible, passe en police système.
- **Correction (C07, 2026-12-25)** : « aucune page modifiée » est inexact pour la première visite de B01. La face droite de
  Playfair, en `optional` en V01, n'y arrivait pas à temps (repli Cormorant) ; depuis C02 elle s'affiche dès la première
  visite. Rendu à valider par le propriétaire : voir `../c07/C07_RECETTE_FORTRESS.md`.

## Ce qui a été fait

- Outil de construction isolé : `scripts/e02/polices/` (fontTools 4.69.1, brotli 1.2.1, versions et empreintes épinglées,
  Python 3.13). Aucune dépendance d'exécution ; `pyproject.toml` et `uv.lock` inchangés ; aucune police téléchargée.
- Dix sous-ensembles WOFF2 `nv-*` ; les originaux sont intacts et restent déclarés comme repli complet.
- Playfair Display porte un nom réservé (OFL) : ses sous-ensembles sont renommés (« NVA », « NVT » ; familles CSS
  « NV Affiche », « NV Titres »). Copyright et adresse de licence conservés dans chaque fichier.
- Manrope et Playfair ne sont pas remplacées ; Inter n'est pas introduite dans l'interface ; l'italique de B01 reste.
- `core/stockage.py` : la feuille servie écrit les couleurs en minuscules et « 0.5 » sous la forme « .5 » (valeurs
  seulement), pour tenir le budget CSS de W08.
- Inventaire des 22 fichiers (taille, empreinte, origine, licence, faces) : `inventaire_polices.csv`. Détail des sorties :
  `static/fonts/EMPREINTES_POLICES.csv`. Fichiers demandés par écran : `polices_par_ecran.txt`.

## Défauts trouvés pendant la recette et corrigés

1. Les sous-ensembles avaient des métriques globales recalculées : les champs de saisie perdaient 8 px et le tableau de
   A06 se décalait. Les métriques de la source sont recopiées ; un test le vérifie.
2. Les tables de lissage `gasp` et `prep`, lues par Windows, étaient retirées. Elles sont conservées.

## Autres preuves

- Reconstruction depuis un environnement vierge : fichiers, manifeste et CSS identiques à l'octet près (avant les deux
  corrections ; `generer.py --verifier` répond « identique » sur les fichiers livrés).
- Retour arrière essayé en clone isolé : après `git revert`, arbre identique au commit C01.
- W02 sans cache, 600 chargements : voir la ligne C02 de `docs/production/PROGRESS.txt`.
- Lettres camerounaises (Ɛ ɛ Ɔ ɔ Ŋ ŋ Ɓ ɓ Ɗ ɗ) : affichées par la police système, sans carré vide.

## Limites

- Rendu non vérifié sous Windows, macOS, iOS, Android ni sur appareil réel.
- Un nom ou un texte saisi contenant un caractère rare absent du sous-ensemble fait charger l'original complet : le rendu
  reste correct, mais le budget de polices est dépassé pour cette page-là.
- Un caractère absent de Manrope (ɛ, par exemple) fait demander l'original sans succès, puis passe à la police système.
- Les graisses et styles non réduits (Cormorant 600, entre autres) gardent leurs fichiers d'origine.
- Marges étroites : B01 polices (environ 0,1 Ko) et W08 CSS (quelques octets). Toute modification de ces écrans impose de
  rejouer les budgets.
- Relecture par le coordinateur seul : elle n'est pas indépendante.

## Reproduire

```bash
python3.13 -m venv /tmp/venv-polices
/tmp/venv-polices/bin/pip install --require-hashes -r scripts/e02/polices/requirements.txt
/tmp/venv-polices/bin/python scripts/e02/polices/generer.py --verifier
```
