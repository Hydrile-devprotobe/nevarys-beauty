# E02 PARTIE 02 V01 — Quiet Luxury & Immersive Experience (phases D à J)

Référence de départ : commit `8a7767eaf9acf9b0d699fba3c0480eb16ec27969`, arbre `d2c141952d85e6c4b04dcb9eeadf4ce681d78691`.
Phases autorisées : D, E, F, G, H, I, J. Phase K, partie 03 et lot E03 : interdits sans validation écrite. Production : NO-GO.

| Fichier | Rôle |
|---|---|
| `CRITERES_FIGES.csv` | 181 sous-critères, poids, seuils des coefficients 1 et 0,5, preuve attendue. Figés avant tout code. |
| `MATRICE_24.csv` | 24 maquettes : empreinte, dimensions, route réelle, rôle, état, mesures de départ, statut. |
| `ECARTS_ET_ARBITRAGES.csv` | Écarts constatés et décisions demandées au propriétaire. |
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
- Trois familles de critères sont à zéro d'avance : CI GitHub (facturation bloquée), appareils réels, technologies
  d'assistance réelles. Aucun poids n'est redistribué.
- Toute note est une autoévaluation, distincte d'une revue indépendante.
