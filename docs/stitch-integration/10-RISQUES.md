# Risques

| Risque | Probabilité | Impact | Mesure en place | Reste à faire |
|---|---|---|---|---|
| Lisibilité du thème sombre en plein soleil (usage mobile au Cameroun) | Moyenne | Moyen | Contrastes ≥ 5,6:1 sur tout le texte, texte principal 17:1, tailles ≥ 16 px | Test terrain sur téléphones d'entrée de gamme |
| Navigateurs anciens (Android Go, Opera Mini) sans container queries, `:has`, `backdrop-filter` | Moyenne | Faible | Replis : ouverture en disposition mobile, fond opaque sans flou, mise en page lisible | Vérifier sur un appareil réel |
| Poids des polices sur réseau lent | Moyenne | Faible | 63 Ko (contre 68 avant), `font-display: swap`, préchargement réduit | Sous-ensemble de l'italique |
| Images des tuiles univers et des articles associés sur forfait limité | Moyenne | Faible | Chargement différé, `srcset` | `fetchpriority="low"` |
| Confusion entre maquette Stitch et fonctions réelles (attentes clients ou équipe) | Moyenne | Moyen | Aucun bloc simulé ; liste d'arbitrages (05) | Décisions métier |
| Droits des visuels Stitch | Faible si non réutilisés | Élevé | Aucun visuel Stitch dans le dépôt ni en production | Ne pas réutiliser les `screen.png` hors comparaison interne |
| APK : nouvelles dépendances de polices | Faible | Moyen | Versions figées, `expo-font` déjà présent dans Expo 57, export web réussi | Build `android.yml` puis test sur appareil |
| Écran de lancement mobile qui ne se masque pas | Faible | Élevé | Masquage dès que les polices sont chargées **ou** en erreur | Vérifier sur l'APK |
| Ajout rapide depuis la carte mal compris (format implicite) | Faible | Faible | Seulement pour une variante unique ; nom complet du produit dans le bouton | — |
| Régression d'un gabarit non audité | Faible | Moyen | 54 pages × 21 formats audités, 211 tests | Recette manuelle (11) |
