# Phase E — Traçabilité des revues indépendantes (revues d'agents, PAS des audits humains)
Rapports sources hors dépôt (scratchpad/lot01/phaseE/) : E1_revue_architecture.txt, E2_revue_securite_finance.txt, E3_revue_ux_qa_exploitation.txt. Dépôt non modifié par les relecteurs.
| Revue | Bloquants | Importants | Mineurs | Corrections |
|---|---|---|---|---|
| E1 architecture Django/PostgreSQL | 6 (interblocage, coffrets/Box, détention sans table, `creer_commande` non réutilisable, plafond TOCTOU, migrations accounts/operations) | 14 | 5 + manques | 01 §7, 02 §9 |
| E2 sécurité/finance | 4 (jeton de suivi existant ≠ patron, append-only non réalisable tel qu'écrit, double versement à l'exécution, dette vs solde ≥ 0) | 13 | 7 | 03 §8, 04 §9 |
| E3 UX/QA/exploitation | 3 (expiration sans exploitation, tests non exécutables en CI, retour arrière incohérent) | 10 | 7 | 05 §7, 06 compléments, 07 |
Limites des relectures : aucun lecteur d'écran ni exécution de code Django ; vérification par lecture du code et des documents ; la totalité des symboles cités a été confrontée au dépôt (écarts corrigés : nom de contrainte, `workshop/clients.py`, patron de jeton, `cle_dedup`, `creer_commande`).
Points reportés avec motif : choix du prestataire (LOT 06), valeurs commerciales (lots 02/04/05), avis juridiques, budgets de performance chiffrés (LOT 02), job Playwright en CI (LOT 02/07).
