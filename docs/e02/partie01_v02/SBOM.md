# Inventaire logiciel (SBOM) de la V02

`scripts/e02/sbom.sh` génère les deux fichiers CycloneDX 1.5 à partir des fichiers de verrouillage du commit, les
valide contre le schéma et compare deux passes. Python : 18 composants. Mobile (sans les dépendances de
développement) : 553 composants.

## Licences

- Mobile : une licence déclarée pour chacun des 553 composants, dans le fichier CycloneDX.
- Python : le fichier CycloneDX n'en porte aucune. Elles sont relevées dans l'image construite (16 paquets installés ;
  les 2 autres composants du verrouillage ne s'installent pas sous Linux). `psycopg` et `psycopg-binary` sont sous
  LGPL-3.0.
- Relevé seul : **aucun avis juridique**.

## Limites

- L'image de conteneur n'a pas de SBOM propre : ses 97 paquets Debian sont listés à part.
- Les bibliothèques embarquées dans les roues binaires (psycopg, Pillow) ne sont pas détaillées.
- La génération n'est pas intégrée à la CI.
