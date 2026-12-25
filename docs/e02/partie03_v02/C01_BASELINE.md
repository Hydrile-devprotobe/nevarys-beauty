# C01 — Baseline, arbitrages et plan de diff (E02 partie 03 V02)

Date : 2026-12-25 (UTC). Commit de départ : `a4a7df74108dc6b735ca8421fc78e468fb95e41c`, branche
`refonte/nevarys-global-transformation-v01`. Ancêtre : `06f00b39fdd8395af5f9682476aec90c9ca12fa6` (36 commits, aucune
fusion). Dépôt distant lu sans rien envoyer : la branche y est toujours à `06f00b3`.

## Vérifications faites
| Contrôle | Résultat |
|---|---|
| Manifeste SHA-256 du mandat | toutes les empreintes justes |
| Bundle partie 03 V01 | valide, historique complet |
| `git fsck --full --strict` | code retour 0 |
| Grilles gelées (8 fichiers) | identiques octet pour octet entre le mandat et le dépôt |
| Contrats sur `a4a7df7` | 197 / 290 routes, 39 applications, 151 modèles, 56 permissions, 131 migrations, 29 commandes |
| Invariants sur base PostgreSQL 17 neuve | 10 écarts attendus, voir ci-dessous |

## Ce qui est repris sans être rejoué, et pourquoi
La chaîne complète (lint, contrôles Django, migrations, 2 091 tests dont 1 ignoré, couverture 93 %, 67 tests mobiles,
image et recette HTTP de production) a été exécutée sur `a4a7df7` exactement, le 2026-12-25 à 11:09 UTC, dans ce même
conteneur, 0 étape en échec. Elle n'est pas rejouée au départ (directive de consommation) ; elle le sera sur le commit
final (C09). Les budgets et les zones sont rejoués dans C07 et C08, qui les modifient.

## Écart observé sur les invariants
`nevarys_controle_invariants` signale 10 commandes « payées sans tentative vérifiée » sur la base fictive. Elles sont
écrites directement par l'outil de test `commissions/tests/outils.py` (fonction `vente`), qui pose le statut payé sans
passer par le paiement. La détection est donc correcte ; aucun parcours applicatif n'est en cause dans ce cas. C04
vérifie qu'une base remplie par les seuls services applicatifs ne donne aucun écart.

## Différences d'environnement avec les mesures historiques
Même conteneur, PostgreSQL 17 local. La date du jour (25 décembre 2026) diffère de celle des mesures de la partie 02 :
à prendre en compte pour les écrans qui affichent des périodes (C08).

## Limites des arbitrages (rappel)
- Aucune migration nouvelle : le mandat exige une autorisation explicite, qui n'est pas donnée. Sinon, préparer et
  documenter.
- Aucune dépense, aucun déploiement, aucun envoi vers le dépôt distant, aucune activation réelle.
- La note de 90 ne peut pas être atteinte sans preuves externes (copie immuable réelle, appareils réels, CI distante,
  mesures de terrain) : le mandat le chiffre à 89 au mieux pour la partie.

## Plan de diff minimal
| Bloc | Fichiers visés |
|---|---|
| C02 | `Dockerfile`, image Caddy, `deploy/compose.prod.yml`, workflow et scripts qui citent les images, `uv.lock` (psycopg) |
| C03 | réinitialisation du second facteur affilié, commande de purge à blanc, propositions écrites |
| C04 | liste des abonnements de l'API, activation du plafond en recette |
| C05 | configuration d'archivage de recette, procédures de reprise |
| C06 | workflow, alertes, procédures d'incident |
| C07 | script de budgets, cause du double chargement de police |
| C08 | page A03, protocole de mesure des zones |

Une décision n'est marquée appliquée que si une preuve l'établit : voir `DECISIONS_21.csv`, tenu à jour jusqu'à C10.
