# 09 — Wireframes · NÉVARYS BEAUTY — V7 EXISTANT — RÉFÉRENTIEL D'AUDIT

> **Statut (corrigé le 2 décembre 2026, LOT 00-BIS)** : ce dossier représente la V7 existante en recette. Ce n'est PAS la conception de la future V1 ; les wireframes cibles seront conçus au LOT 01. Les variantes V02 et V03 sont des propositions non implémentées, soumises au choix du propriétaire. Les fichiers d'origine sont conservés dans `09-exports/originaux-20261202/`.

Wireframes dérivés des pages **réellement implémentées** (V7) : rendu converti en niveaux de gris, images remplacées
par des cadres barrés, zones de premier niveau numérotées (Z1, Z2…). Captures du 2 décembre 2026 (données fictives de recette).

| Dossier | Contenu |
|---|---|
| 01 — Méthodologie | Dans le PDF et la présentation (objectifs, grilles, règles, références) |
| `02-wireframes-desktop/` | 16 pages, 1440 × 900 px, pleine page (PNG) |
| `03-wireframes-tablet/` | 7 pages, 820 × 1180 px |
| `04-wireframes-mobile/` | 15 écrans, 390 × 844 px |
| `05-composants/` | Header, footer, menus, boutons, card, formulaire, modale, navigation |
| `06-variantes/` | 3 variantes de page d'accueil (V01 implémentée, V02 et V03 propositions) |
| `07-mesures-structurelles.json` | Mesures automatiques par page (titres, repères, liens, champs, débordement, zones) |
| 08 — Versions | Dans le PDF et la présentation |
| `09-exports/` | `pdf/` et `presentation/` (même contenu, 69 pages, format paysage 16:9), `jpg/` (images compressées) ; les PNG sont dans 02 à 06 |

Régénération (serveur d'audit local démarré, proxy HTTPS de recette sur 443) :

```bash
node scripts/wireframes/capture.js <sortie> <mesures.json>
python3 scripts/wireframes/assembler.py <build>
NODE_PATH=<node_modules avec pptxgenjs> PPTX_SKILL=<skill pptx> node scripts/wireframes/presentation.js <build> <fichier.pptx>
```
