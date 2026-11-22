# NÉVARYS — Dossier de conception pour Fable

Le projet comprend NÉVARYS BEAUTY, boutique web et client mobile iOS et Android, et NÉVARYS WORKSHOP, portail interne pour le catalogue, le stock, les commandes, les médias et les campagnes. Le dossier reprend les choix du lancement au Cameroun et fournit la séquence pour passer de la conception à une version candidate.

## Lecture conseillée

1. [Cadrage](CADRAGE-NEVARYS.md) — périmètre, parcours, charte Prune & Or, architecture GCP et feuille de route.
2. [Logo original](identite/logo-nevarys-original.png), [planche de référence fournie](identite/reference-declinaisons-fournie.png), [charte Prune & Or](identite/planche-nevarys.png) et [déclinaisons livrées](identite/planche-declinaisons.png) — reprendre le N doré, le losange, la courbe et l’éclat. Le portail commercial s’appelle WORKSHOP.
3. [Aperçu Android](mobile/apercu-mobile.png), [contrat API mobile](mobile/README.md) et dossier `mobile/` — s’appuyer sur le client Expo fourni.
4. [Prompts Fable](PROMPTS-MVP-NEVARYS.md) — copier d’abord le contexte et le lot 0 de conception, puis les lots 1 à 6. Chaque prompt nomme les pièces qui l’accompagnent.

## Contraintes du lancement

- Cameroun en premier, avec prix en FCFA (XAF), livraison par zone et paiement MTN MoMo ou Orange Money.
- Concevoir en priorité les parcours boutique → fiche → panier → livraison → Mobile Money → suivi et Workshop → produit → publication → commande → expédition.
- Prévoir les états de paiement en attente, refusé et confirmé, ainsi que la reprise du suivi après une interruption.
- Préparer l’extension à d’autres marchés d’Afrique centrale avec des paramètres distincts par pays. Le MVP cible une seule entreprise et un seul stock.
- L’APK inclus est une démonstration Android avec des produits fictifs et un paiement simulé. Le backend marchand, les paiements réels et la publication sur les stores restent à mettre en service.
