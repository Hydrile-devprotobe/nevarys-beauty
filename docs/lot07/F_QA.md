# LOT 07 — Validation transversale finale (une seule passe, proportionnée aux risques)

Statuts : **VÉRIFIÉ** · **HYPOTHÈSE** · **NON TESTÉ** · **NON FAIT**. Données fictives ; aucun test humain (0). Référence : `cd26023`.

## 1. Correctifs et preuves
Voir `A_TRIAGE_RISQUES.md` (matrice risque → correctif → preuve). Tests ajoutés : `commissions/tests/{test_audit_immuable,test_volumes}.py`,
`accounts/tests/test_personnes.py`, `retraits/tests/test_revue.py` (régularisation R-70, rejeu, inversion, refus de proposition),
`retraits/tests/test_concurrence.py` (deux validations simultanées : une seule écriture), `payments/tests/test_lot07.py` (chemins de refus et
d'incertitude des paiements clients), compléments `test_activation`, `test_attribution`, `test_refus`, `test_roles_sql`.

## 2. Scanners (une passe, outils du LOT 06 réutilisés)
| Outil | Résultat |
|---|---|
| pip-audit 2.10.1 (dépendances figées, production et développement) | aucune vulnérabilité connue |
| npm audit (mobile) | 8 (1 critique, 6 modérées, 1 faible) → **0** : `npm audit fix` sans `--force` + surcharges `minimatch ^11.0.13`, `css-what ^8.1.0` ; typecheck, 30 tests unitaires et export web Expo OK. Exposition : cross-spawn = outillage de build (injection sous Windows), css-what/minimatch = outillage et SVG, aucun chemin d'exécution serveur |
| bandit 1.9.4 (code applicatif) | 0 élevé ; 4 moyens inchangés (B310, B108, B703, B308), justifiés par `noqa` au LOT 06 |
| detect-secrets 1.5.0 (fichiers modifiés depuis `cd26023`) | 0 constat |
| shellcheck 0.11 (`deploy/scripts`, `scripts/lot03` à `lot07`) | 0 avertissement |
| Workflows CI | `contents: read` ; publication : tag ou déclenchement manuel ; déploiement : déclenchement manuel ; un push de branche ne déclenche que la CI |

## 3. Revue indépendante ciblée (un agent IA distinct, lecture seule ; PAS un audit humain)
0 bloquant, 4 importants, 6 mineurs ; tous traités.
| Constat | Traitement |
|---|---|
| `nevarys.E061` ne s'exécutait que par `check --deploy --database default`, et la documentation parlait de démarrage | documentation corrigée ; commande à exécuter par le déploiement (LOT 08) ; privilèges de colonne détectés |
| Arrêt sûr impossible à lever au-delà de 1 500 commissions (rapprochement borné) | `lever_arret` et l'écran « consigner » utilisent le rapprochement COMPLET par lots ; les retraits ne sont plus bornés en mode lots |
| Régularisation : rejeu d'un « success » = nouvel incident bloquant ; rejeu de `_regulariser` = 500 | succès concordant sur un échec régularisé accepté sans incident ; refus propre `deja` |
| Appel prestataire sous verrous (régularisation) | preuve relue AVANT la transaction (proposition et validation) |
| Proposition de résolution irrétractable | `refuser_resolution` (motif, audit) + écran |
| Rapprochement : régularisé dont le relevé a été inversé non signalé | critique `regularisation_non_confirmee` |
| Plafond d'attributions manuelles par compte | par PERSONNE (comptes liés) et verrou de l'acteur |
| Diagnostic « personnes distinctes » (livraisons) par comptes | par personnes |
| `has_table_privilege` ignore les droits de colonne | contrôle de colonne, exception unique `operations_auditevent.acteur_id` |
| Doublon de personne contournant les quatre yeux | libellé unique + création explicite (`--nouvelle-personne`) |

## 4. Couverture, CI
Commit exact, CI (5 jobs) et couverture (lignes en CI, branches par module en local, deux métriques distinctes) : voir le rapport final `RAPPORT_FINAL_LOT07_NEVARYS.txt`.

## 5. Parcours, accessibilité, performance, charge (VÉRIFIÉ en laboratoire ; terrain NON FAIT)
- Parcours Chromium (`scripts/lot06/parcours.sh`) : 70 contrôles (10 largeurs de 320 à 1 920 px, axe-core 4.10.3 WCAG 2.2 A/AA automatique, cibles ≥ 44 px,
  débordement, console, aucun script en ligne, bandeau SIMULATION, numéro jamais en clair, 7 rubriques) : 0 échec.
- Clavier, focus visible, zoom (`scripts/lot07/clavier_zoom.js`, nouveau) sur BEAUTY (accueil), espace affilié, WORKSHOP (retraits, paramètres) : parcours
  Tab sans piège (7 à 37 éléments atteignables selon la page), indicateur de focus visible, aucun débordement à 100 %, 200 % et 400 % émulés (fenêtres de 1 280, 640 et
  320 px) : 0 échec. Contrôle automatique seulement ; lecteur d'écran réel, appareils réels, tests humains : NON FAIT.
- LCP à froid (`scripts/lot06/perf_affilie.sh` : 390 × 844, 50 Ko/s, 400 ms, CPU × 4, statiques compressés WhiteNoise, 5 répétitions) : `/affilies/retraits/` LCP
  médiane 2 312 ms, **p75 2 312 ms** (cible ≤ 2,5 s), CLS 0,0001 (cible ≤ 0,1), 116 Ko ; `/affilies/commissions/` p75 2 284 ms (LOT 06 : 2 328 et 2 284 ms). Sans compression :
  non atteint (≈ 4,2 s, connu). Mesure de terrain : NON FAIT.
- Charge locale (`scripts/lot07/charge_locale.sh` : gunicorn 3 travailleurs, 127.0.0.1, 20 utilisateurs virtuels, 45 s, pauses 1–3 s) : 406 requêtes, 100 % HTTP 200,
  0 % de 5xx, p95 catalogue 92 ms, p95 par route de 17 ms (images) à 119 ms (fiche) ; mémoire des processus : NON MESURÉ de façon fiable. Limite : charge modeste (≈ 9 req/s),
  mono-machine, non représentative de la production ; dernier article en concurrence : tests PostgreSQL à connexions distinctes de la suite (aucune survente).
- Rapprochement (`commissions/tests/test_volumes.py`, sous charge concurrente de la machine) : 250 commissions 5,4 s ; 1 000 : 21,5 s ; 2 500 : 55,3 s (linéaire ≈ 22 ms par commission) ;
  pic mémoire 2,9 / 11,1 / 23,6 Mo. D'où le lot de 1 500 commissions par défaut, le constat critique `rapprochement_incomplet` au-delà et le mode `--par-lots`.
- Requêtes : les écrans de retraits restent à nombre de requêtes constant quel que soit le volume (tests `test_requetes_bornees_*`). Index : aucun manque constaté sur les chemins mesurés.

## 6. Ce qui n'a pas été fait
Tests humains (0), lecteur d'écran, appareils réels, mesure de terrain ; lectures MTN/Orange (hôtes bloqués B-18, non relancées) ; R6 ; adaptateur ou sandbox de prestataire réel
(interdits) ; avis juridique, comptable, de sécurité ; planification des tâches, supervision, rôles et mots de passe SQL réels, HTTPS, restauration en production (LOT 08).
Le produit n'est **pas** prêt pour l'exploitation commerciale réelle.
