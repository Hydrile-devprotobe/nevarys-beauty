# C08 — Contre-audit (E02 partie 02 V02, 2026-12-25)

Relecture critique de mon propre travail, en cherchant à le prendre en défaut. Elle n'est **pas indépendante** : aucun
relecteur humain ni second agent. La revue indépendante et le test d'intrusion restent dus en E03.

## Trouvé et corrigé

| Constat | Comment | Suite |
|---|---|---|
| Panier : après un envoi échoué sans rechargement de page, le lien cliqué pendant un envoi ultérieur était ignoré (drapeau jamais remis à zéro, code ajouté en C07) | relecture du code ; reproduit (`gestes_rouge_echec.txt`) | corrigé dans `nb.js`, `gestes_vert_echec.txt` |
| La chaîne C07 n'avait rejoué ni les budgets de temps (TBT, LCP sévère), ni le contrôle du catalogue et des écrans Quiet, ni la comparaison avec et sans animations, alors que la note s'appuie dessus | relecture des preuves citées par les grilles | ajoutés à la chaîne finale ; le contrôle du catalogue entre au dépôt (`scripts/e02/visuel/socle.js`) |

| Mobile : la recette finissait « réussie » avec 2 violations axe (`role-img-alt`, accueil et hors ligne). Cause : le visuel de remplacement d’un produit sans photo était annoncé comme image sans nom (ligne présente depuis la V01 ; les données de la recette V01 et de C05 avaient des photos). La recette n’affichait l’audit que pour information | relecture du format des journaux C07 | visuel sans libellé rendu décoratif (`kit.tsx`) ; tout audit en défaut fait échouer la recette (`natif.js`, rouge : `mobile_axe_rouge.txt`, vert : `mobile_axe_vert.txt`) ; garde-fou dans les tests unitaires, lancés par la CI |

## Trouvé, non corrigé, compté dans la note

- **Surcoût du thème Quiet (critère E-PE1).** En BEAUTY, le thème affiche les titres en Cormorant Garamond et transfère
  environ 11,6 Ko de polices de plus (seuil 3 Ko). La V01 n'avait mesuré que la feuille de style : sa note sur ce critère
  était surévaluée. Coefficient 0. Les budgets par écran restent tenus. Revenir à Playfair en BEAUTY Quiet supprimerait le
  surcoût, mais changerait la direction artistique soumise au propriétaire : non fait sans sa décision.
- **Animations hors transform et opacity (F-MO2).** 28 sur 30 : palier « au moins 90 % », pas 100 %.
- **Une seule action principale par vue (E-UX1).** A03 et W03 en montrent plusieurs, comme leurs maquettes.

## Vérifié et écarté

- Mots coupés : 13 en C07 contre 12 en C04. C04 mesurait quatre largeurs ; la liste de C07 est identique à celle de la V01
  ligne par ligne sur les mêmes dix largeurs. Pas de régression.
- Logo BEAUTY : il n'utilise pas la police des titres ; il ne change pas en thème Quiet.

## Affirmations antérieures rectifiées

- C02 « aucune page modifiée » : faux pour la première visite de B01 (rectifié en C07, à valider par le propriétaire).
- C07 « 13, comme V01 (C04 en comptait 12) » : précisé ci-dessus.
- C07 « mobile : recette 39/39 » : vraie pour les étapes, mais l’audit d’accessibilité joint était en défaut (voir ci-dessus).

## Limites qui demeurent

CI GitHub non exécutée (facturation) ; aucun appareil réel, lecteur d'écran, Firefox ni Safari ; aucune validation
humaine ; performance mesurée en laboratoire seulement ; `gestes.js`, `barres.js`, `tables.js` et `socle.js` sont hors CI.
