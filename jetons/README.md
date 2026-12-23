# Jetons NÉVARYS

Une seule source pour le web et le mobile.

| Fichier | Contenu |
|---|---|
| `design.json` | 172 jetons de design repris de E01-D : 87 primitifs, 43 sémantiques, 26 de composant, 16 de thème |
| `motion.json` | 61 jetons de mouvement repris de E01-E, tenus à part (`--nvm-*`) |
| `themes.json` | Imperial Nocturne (défaut) par plateforme, variante d'étude Quiet Luxury, couleurs du mobile |

Après une modification :

    python scripts/jetons/generer.py            # écrit static/css/nv-jetons.css et mobile/src/jetons.ts
    python scripts/jetons/generer.py --verifier # sort en erreur si un fichier généré ne correspond plus à la source

Ne jamais modifier les deux fichiers générés à la main : `core/tests/test_jetons.py` le détecte.

- **Plateforme** : `data-nv-plateforme="beauty|affilier|workshop"` sur `<body>`.
- **Thème** : aucun attribut = Imperial Nocturne. `data-nv-theme="quiet"` active l'étude Quiet Luxury.
- **Coexistence** : les anciennes feuilles (`--nx-`, `--nv3-`, `--nv4-`, `--b2-`, `--nw-`) restent actives. Un écran passe aux
  composants `nv-` lorsqu'il est repris. Les couches `@layer` ne sont pas employées : une ancienne feuille hors couche
  gagnerait toujours.
- **Repli** : sans dégradé, flou ou `color-mix`, une couleur opaque est posée d'abord.
- **Catalogue** : `/composants/` en local seulement ; introuvable en recette et en production.
