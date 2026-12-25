# E02 PARTIE 02 V01 — Quiet Luxury & Immersive Experience (phases D à J)

Référence de départ : commit `8a7767eaf9acf9b0d699fba3c0480eb16ec27969`, arbre `d2c141952d85e6c4b04dcb9eeadf4ce681d78691`.
Phases autorisées : D, E, F, G, H, I, J. Phase K, partie 03 et lot E03 : interdits sans validation écrite. Production : NO-GO.

| Fichier | Rôle |
|---|---|
| `CRITERES_FIGES.csv` | 181 sous-critères, poids, seuils des coefficients 1 et 0,5, preuve attendue. Figés avant tout code. |
| `MATRICE_24.csv` | 24 maquettes : empreinte, dimensions, route réelle, rôle, état, mesures avant et après, zones en place, écarts, statut. |
| `ECARTS_ET_ARBITRAGES.csv` | Écarts constatés et décisions demandées au propriétaire. |
| `COMPOSANTS.csv` | 33 composants : usage, clavier, équivalent mobile. Généré par `scripts/jetons/fiches.py`. |
| `INVENTAIRE_MOTION.csv` | Chaque animation web, sa durée, sa courbe et son repli. Généré par `scripts/jetons/mouvement.py`. |
| `MATRICE_DROITS_AVANT_APRES.csv` | Réponse de chaque route du WORKSHOP par rôle, avant et après la partie 02. |
| `MATRICE_DROITS_BEAUTY_AVANT_APRES.csv` | Idem pour BEAUTY (séparé en E02-N : un tableau par fichier). |
| `scripts/e02/visuel/` | Données fictives, captures natives, mesures. |

## Méthode de comparaison (figée)

1. Même base fictive et même commande avant et après (`donnees.py`, puis `captures.js`). Un écart vient donc du code.
2. Capture au format exact du PNG, coin supérieur gauche, sans mise à l'échelle ni défilement.
3. Seul élément neutralisé : le bandeau « LOCAL » de l'environnement de recette, absent des maquettes et de la production.
   Un masque supplémentaire doit figurer dans `scripts/e02/visuel/masques.json` avec sa raison (horodatage par exemple).
4. Quatre mesures : SSIM et ΔE00 natifs ; SSIM et ΔE00 de composition (blocs de 16 px) ; recouvrement des zones (IoU).
   Le ΔE00 est vérifié sur les vecteurs publiés de Sharma. La mesure native retrouve les valeurs V04 de B01 et B02.
5. Les zones sont relevées sur le PNG et enregistrées avant le code de chaque phase d'écrans (G, H, I).
6. Ancre des seuils de composition : B01, seul écran validé par le propriétaire (SSIM 0,47 ; ΔE00 13,3).

## Limites connues au moment du gel

- Les photographies, noms, prix et chiffres des maquettes ne sont pas des données réelles. Les pages montrent le catalogue,
  les commandes et le ledger réels de la base : un écart natif est attendu et n'est pas masqué.
- La fidélité au pixel n'est pas promise. Seul le propriétaire valide un écran.
- La mesure retenue est la composition : elle progresse sur les 24 écrans. La mesure native, au pixel, baisse sur B02, B08,
  B09, B10, W03, W06, W07 et W08, dont le contenu réel est plus dense que l'ancien ; ces valeurs restent dans la matrice.
- Trois familles de critères sont à zéro d'avance : CI GitHub (facturation bloquée), appareils réels, technologies
  d'assistance réelles. Aucun poids n'est redistribué.
- Toute note est une autoévaluation, distincte d'une revue indépendante.

## Refaire les contrôles

| Contrôle | Commande |
|---|---|
| Captures au format des PNG, puis mesures | `node scripts/e02/visuel/captures.js <dossier>` puis `python3 scripts/e02/visuel/mesurer.py <maquettes> <dossier> <sortie>` |
| Accessibilité, débordements, cibles, focus | `node scripts/e02/visuel/controle_page.js` |
| Zoom et texte agrandi à 200 % | `node scripts/e02/visuel/zoom.js` |
| Mots coupés en pleine syllabe | `node scripts/e02/visuel/mots.js 390,1280,1440,1536` |
| Textes cachés, superposés ou hors de l’écran | `node scripts/e02/visuel/recouvre.js 320,390,768,1280` |
| Montants et compteurs d’exploitation (128 589 100 FCFA, 1 284 commandes) | `node scripts/e02/visuel/grands_nombres.js` |
| Parcours complet : affilié, invité, client, équipe, attribution | `manage.py shell -c "exec(open('scripts/e02/visuel/reassort.py').read())"`, puis `node scripts/e02/visuel/parcours.js` |
| Poids, TBT, réseau lent, seconde visite | `MODE=severe PORT_AUDIT=8003 node scripts/e02/visuel/budgets.js <sortie.json>` (`poids`, `tbt`, `severe`, `chaud` ; sortie 1 hors budget, sauf seuil nommé dans `TOLERE`), profil `nevarys.settings.perf` |
| Mouvement et mouvement réduit | `node scripts/e02/visuel/mouvement.js` |
| Bascule Quiet Luxury | `node scripts/e02/visuel/quiet.js` |
| Aucun changement d'affichage après un déplacement de règles CSS | `node scripts/e02/visuel/styles.js <sortie.json>`, avant puis après |
| Contrats d'API web et mobile | `python3 scripts/e02/contrats.py`, `python3 scripts/e02/contrats_mobile.py` |
| Application mobile | `npm run typecheck` et `npm test` dans `mobile/` ; recette : `mobile/tests/web-recette/natif.js` |

## Application mobile (phase J)

Cinq onglets : Accueil, Boutique, Univers, Sac, Mon espace. Le concierge s'ouvre depuis chaque écran et connaît la page de
départ. PRIVILÈGE se trouve dans Mon espace. Réglages > Mouvement propose les trois niveaux du web : essentiel, standard,
immersif. Ces écrans sont dérivés de l'étude E01-C : ce ne sont pas des maquettes contractuelles. Ils ont été vérifiés dans
Chromium sur l'export web et par assemblage du bundle Android, sans appareil réel.

## Retour arrière

Chaque phase tient dans des commits distincts, sans migration ni dépendance : `git revert` du commit suffit, dans l'ordre
inverse. Version mobile précédente : APK de la V02. Le thème d'étude se coupe seul (`NEVARYS_THEMES_ETUDE`, faux par défaut).
