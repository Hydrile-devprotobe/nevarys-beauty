# Bilan initial V7 (phase 0) — état réel au commit 5893d91

Source : `inventaire-344.csv` (une ligne par ID du référentiel maître), construit sur l'état du code et des 98 lignes V6. Chaque statut « complet testé » porte sa preuve et ses tests (hérités de V6, à ré-auditer en L9).

## Bilan par espace et par statut

| Espace | Cible | complet testé | partiel | absent | bloqué | non testé | non applicable proposé | Livré (complet testé) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BEAUTY | 122 | 33 | 15 | 70 | 1 | 2 | 1 | 33 (27 %) |
| WORKSHOP | 180 | 66 | 25 | 86 | 1 | 2 | 0 | 66 (37 %) |
| MOBILE | 12 | 0 | 3 | 5 | 2 | 2 | 0 | 0 (0 %) |
| TRANSVERSAL | 30 | 13 | 7 | 9 | 0 | 1 | 0 | 13 (43 %) |
| TOTAL | 344 | 112 | 50 | 170 | 4 | 7 | 1 | 112 (33 %) |


**Livré et testé : 112 / 344 (33 %).** Le reste n'est pas gonflé : partiel, absent, bloqué, non testé et exclusion proposée restent visibles séparément.

## Lecture

- **58 éléments indépendants** (aucune règle métier nouvelle) restent à réaliser ou à vérifier : ils sont lancés sans attendre de validation (lots L1, L6, L7, L8).
- **173 éléments** dépendent d'une décision groupée (fiche `01-FICHE-DECISIONS.md`, domaines D01 à D19) : ils ne seront pas implémentés avant validation.
- 4 éléments sont **bloqués** par un service externe non défini (assistant IA, push mobile, e-mails de production).
- 1 exclusion est **proposée** (B117 cookies) : elle exige une validation explicite et ne compte pas comme livrée.
- Les 344 IDs sont tous présents, une seule fois, avec leur correspondance V6 (plusieurs-à-plusieurs).

## Éléments restants par lot

| Lot | Restants (hors complet testé) |
|---|---:|
| L1 | 18 |
| L2 | 30 |
| L3 | 32 |
| L4 | 30 |
| L5 | 46 |
| L6 | 23 |
| L7 | 35 |
| L8 | 18 |

## Écarts avec l'inventaire V6

- V6 comptait 98 lignes ; 97 d'entre elles recouvrent des IDs V7 (plusieurs-à-plusieurs) et 1 n'ont pas d'ID V7 (`inventaire-hors-referentiel.csv`). Les écrans de l'application (boutique, fiche, panier, paiement, suivi) sont rattachés aux IDs BEAUTY correspondants.
- Les 15 « absentes » de V6 correspondent à de nombreux IDs V7 : une ligne V6 « comptes clients » couvre ici une vingtaine d'IDs. Les deux inventaires ne sont donc pas directement comparables.
- **Errata V6** (statuts corrigés à la baisse, voir `04-ERRATA-V6.md`) : B-028 (bandeau réseau, squelette), T-002 (confirmations par dialog), T-004 (squelettes) étaient classés « complète » ; ces éléments n'existent que dans le prototype `design/` et sont désormais « absent ». Aucune autre ligne V6 n'a été reclassée.
