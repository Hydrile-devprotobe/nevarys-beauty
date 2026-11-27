# Recette et retour arrière

## Recette (environnement de recette, prestataire en mode test, après autorisation de déploiement)

| # | Rôle | Scénario | Attendu |
|---|---|---|---|
| R1 | Direction | Tableau de bord → module Réglages | « Disponible » ; page Réglages avec marché, zones, textes légaux, prestataire « Clés de test », MFA |
| R2 | Direction | Réglages → « Modifier » une zone | Administration de la zone ; retour : valeur mise à jour |
| R3 | Catalogue | `/reglages/` | 403 « Accès refusé » |
| R4 | Direction | Administration → Catégories → catégorie utilisée | Page d'édition (slug et famille en lecture seule), pas d'erreur |
| R5 | Catalogue | Collections → Nouvelle collection → nom → Créer | Brouillon, invisible sur BEAUTY ; double-clic : une seule collection |
| R6 | Catalogue | Fiche collection → choisir un visuel documenté → Enregistrer → Publier | Visuel en ouverture de la page collection BEAUTY |
| R7 | Catalogue | Campagne → aperçu → cliquer un produit | Ouvre BEAUTY dans un nouvel onglet (jamais une 404 WORKSHOP) |
| R8 | Logistique | Commandes, file « Toutes », plus de 50 commandes | Pagination, filtres conservés |
| R9 | Direction | Rapprochement, période large, Exporter (CSV) | Toutes les transactions de la période ; avis si plus de 300 lignes affichables |
| R10 | Tous | Parcours d'achat BEAUTY et application (V5) | Inchangés |

## Retour arrière

- Code : un commit V6 indépendant du commit V5 ; annulation par `git revert` du commit V6.
- Base de données : la migration `operations/0005` ne modifie que les choix d'un champ ; elle peut rester en place après annulation du code, ou être annulée :

```bash
uv run python manage.py migrate operations 0004
```

- Les collections créées pendant la recette restent des brouillons ; à supprimer ou archiver si besoin depuis l'administration (aucune autre donnée n'est créée par V6).
- Recette : redéployer l'image du commit précédent (`deploiement-vm.yml`, déploiement par empreinte).
