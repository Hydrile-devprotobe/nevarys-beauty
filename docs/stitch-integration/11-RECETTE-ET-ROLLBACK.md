# Recette et retour arrière

## Avant mise en recette (à autoriser)

1. Pousser la branche `claude/nevarys-cameroun-b2c-fnskkl` (la CI rejoue lint, tests, image et recette HTTP).
2. Lancer le déploiement de recette (`deploiement-vm.yml`) puis, si souhaité, le workflow Android (APK).

Rien de cela n'a été fait sans votre accord.

## Scénarios de recette (prestataire en mode test, aucun paiement réel)

| # | Scénario | Attendu |
|---|---|---|
| R1 | Accueil sur téléphone (390 px) et ordinateur (1440 px) | Bandeau d'annonce, en-tête sombre, ouverture avec visuel ; sur ordinateur, vignette du premier article avec prix et « En stock » réels |
| R2 | « Nos univers » | Une tuile par catégorie en vente, nombre d'articles exact, lien vers la boutique filtrée |
| R3 | Carte d'un article à format unique → « Ajouter » | Panier avec l'article, message de confirmation |
| R4 | Carte d'un article à plusieurs formats | « Choisir un format » ouvre la fiche, aucun ajout implicite |
| R5 | Article en rupture | Badge « Rupture », pas de bouton d'ajout |
| R6 | Fiche produit | Bouton « Ajouter au panier · prix » (ordinateur), « Complétez votre rituel » limité à la catégorie |
| R7 | Commande | Cartes MTN / Orange ; mention « NÉVARYS ne demande jamais votre code secret » ; redirection vers la page du prestataire ; retour et suivi |
| R8 | Recherche depuis l'en-tête (≥ 1360 px) et depuis le menu mobile | Résultats `/boutique/?q=` |
| R9 | WORKSHOP : connexion, MFA (si activé), tableau de bord, catalogue, commande, médias, campagne (aperçu sans bouton d'achat actif) | Thème sombre, toutes les actions inchangées |
| R10 | Réglage système « Réduire les animations » (web et Android) | Aucune animation d'entrée |
| R11 | Pages maintenance / indisponible / application | Thème sombre lisible |
| R12 | APK : lancement, polices, écran de lancement masqué, parcours d'achat simulé | Polices de la charte ; aucun blocage au démarrage |

## Retour arrière

Les modifications V5 tiennent dans **un commit** (code, styles, polices, mobile, tests, documentation), sans migration de base de données ni changement de configuration serveur.

- Avant déploiement : annuler le commit par un commit inverse (historique conservé) :

```bash
git revert --no-edit <commit V5>
```

- Après déploiement en recette : relancer `deploiement-vm.yml` sur le commit précédent (`7798ab4`) ; l'image précédente reste dans GHCR (déploiement par empreinte). Aucune donnée n'est à restaurer.
- Application Android : réinstaller l'APK précédent (build 4) depuis `/application/` s'il a été conservé, ou reconstruire depuis `7798ab4`.

## Statut

Recette fonctionnelle en environnement réel : **NON TESTÉ** (en attente d'autorisation de push et de déploiement). Recette locale automatisée : **VALIDÉ** (voir [08](08-NON-REGRESSION.md)).
